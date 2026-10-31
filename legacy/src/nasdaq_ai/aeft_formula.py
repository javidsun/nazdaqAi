"""AEF-T hypothesis implementation. Research only; no fitted live model or trading.

Each scored event requires independently verifiable, timezone-aware availability,
not merely a period end, filing date, or a download timestamp. Missing events are
NOT zero-scored events. Only analyst/validated scored events are accepted here.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from bisect import bisect_left
from math import exp, isfinite, hypot
from typing import Mapping, Sequence

HORIZONS = (1, 3, 5)
FAMILIES = ('market', 'news', 'contracts', 'assets', 'macro', 'flows', 'network')


def utc(value: str | datetime) -> datetime:
    value = datetime.fromisoformat(value.replace('Z', '+00:00')) if isinstance(value, str) else value
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('timezone-aware event timestamp is required')
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class ScoredEvent:
    source_id: str
    published_at: datetime
    available_at: datetime
    credibility: float
    novelty: float
    relevance: float
    polarity: float
    category_probability: float = 1.0
    family: str = 'news'

    def __post_init__(self):
        if not self.source_id or not self.source_id.strip():
            raise ValueError('source id is required')
        if self.family not in ('news', 'contracts'):
            raise ValueError('event family must be news or contracts')
        if utc(self.available_at) < utc(self.published_at):
            raise ValueError('available_at cannot precede published_at')
        values = (self.credibility, self.novelty, self.relevance, self.category_probability)
        if not all(isfinite(x) and 0 <= x <= 1 for x in values):
            raise ValueError('C, N, R, category probability must be finite within [0,1]')
        if not isfinite(self.polarity) or abs(self.polarity) > 1:
            raise ValueError('signed textual polarity must be within [-1,1]')

    @property
    def score(self) -> float:
        return self.credibility * self.novelty * self.relevance * self.polarity * self.category_probability


@dataclass(frozen=True)
class Kernel:
    immediate: float = 1.0
    delayed: float = 0.0
    decay: float = 0.7
    tau: float = 2.0

    def __post_init__(self):
        if not all(isfinite(v) for v in (self.immediate, self.delayed, self.decay, self.tau)):
            raise ValueError('finite kernel parameters required')
        if self.decay <= 0 or self.tau <= 0 or hypot(self.immediate, self.delayed) == 0:
            raise ValueError('positive decay/tau and nonzero kernel required')

    def weight(self, lag: int, mode: str = 'immediate_delayed') -> float:
        if not isinstance(lag, int) or not 0 <= lag < 5:
            raise ValueError('lag must be one of 0,1,2,3,4 trading sessions')
        if mode == 'flat':
            return 1.0
        if mode == 'immediate':
            return exp(-self.decay * lag)
        if mode != 'immediate_delayed':
            raise ValueError('unknown temporal ablation mode')
        # Unit-normalize kernel SHAPE; learned magnitude belongs in theta.
        scale = hypot(self.immediate, self.delayed)
        return (self.immediate * exp(-self.decay * lag)
                + self.delayed * (lag / self.tau) * exp(1 - lag / self.tau)) / scale


def event_memory_strict(events: Sequence[ScoredEvent], six_closes_utc: Sequence[datetime],
                        horizon: int, family: str = 'news', kernel: Kernel | None = None,
                        mode: str = 'immediate_delayed') -> float:
    """Preferred API: six consecutive session closes define the exact 5-session window."""
    if horizon not in HORIZONS:
        raise ValueError('only horizons 1,3,5 are authorized')
    closes = [utc(t) for t in six_closes_utc]
    if len(closes) != 6 or closes != sorted(set(closes)):
        raise ValueError('six strictly increasing verified session closes required')
    kernel = kernel or Kernel()
    seen = set()
    total = 0.0
    for event in events:
        if event.family != family:
            continue
        if event.source_id in seen:
            raise ValueError('duplicate event source_id; deduplicate before scoring')
        seen.add(event.source_id)
        available = utc(event.available_at)
        if not (closes[0] < available <= closes[-1]):
            continue
        idx = bisect_left(closes[1:], available)
        lag = 4 - idx
        total += event.score * kernel.weight(lag, mode)
    return total


def stable_sigmoid(z: float) -> float:
    if not isfinite(z):
        raise ValueError('finite logit required')
    return 1 / (1 + exp(-z)) if z >= 0 else exp(z) / (1 + exp(z))


def dynamic_fusion(features: Mapping[str, float], reliabilities: Mapping[str, float],
                   logits_by_family: Mapping[str, float], interactions: Mapping[tuple[str,str], float],
                   bias: float = 0.0) -> dict:
    """Hypothesis only: P=σ(b+Σα_i θ_i V_i +Σγ_ik V_i V_k).

    `logits_by_family` holds hypothesis u_i^T z, and the theta family coefficients
    intentionally remain fixed at 1.0 for this first auditable primitive.
    Missing feature families are NOT silently replaced with zero.
    """
    names = tuple(features)
    if not names or any(n not in FAMILIES for n in names):
        raise ValueError('recognized nonempty feature families required')
    if any(n not in reliabilities or n not in logits_by_family for n in names):
        raise ValueError('reliability and gate logit required for each feature')
    if not all(isfinite(features[n]) and isfinite(reliabilities[n]) and reliabilities[n]>=0
               and isfinite(logits_by_family[n]) for n in names):
        raise ValueError('all features/gates finite, reliabilities >= 0')
    if any(n not in features or k not in features for n,k in interactions):
        raise ValueError('interaction references absent feature')
    if any(not isfinite(v) for v in interactions.values()):
        raise ValueError('interaction coefficients must be finite')
    active = [n for n in names if reliabilities[n] > 0]
    if not active:
        raise ValueError('at least one positive evidence reliability required')
    anchor = max(logits_by_family[n] for n in active)
    raw = {n: reliabilities[n] * exp(logits_by_family[n] - anchor) for n in active}
    den = sum(raw.values())
    alpha = {n: raw.get(n, 0.0) / den for n in names}
    z = bias + sum(alpha[n] * features[n] for n in names)
    z += sum(gamma * features[a] * features[b] for (a,b),gamma in interactions.items())
    return {'p_up': stable_sigmoid(z), 'logit': z, 'alpha': alpha,
            'status': 'HYPOTHESIS_UNCALIBRATED_DO_NOT_TRADE'}
