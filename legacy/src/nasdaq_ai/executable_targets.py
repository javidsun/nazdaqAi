"""Execution-aligned, fully matured labels for daily after-close research.

Signal features at close(t), entry on raw OPEN(t+1), exit raw OPEN(t+1+h).
Fees, slippage and inferred ex-date dividends are modeled on both legs. This targets tradable gross/net
outcomes instead of incorrectly scoring close(t) to close(t+h).
Neither future executable open is a model feature; they are labels only.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from nasdaq_ai.features import build_features, load_catalog
from nasdaq_ai.real_research import FEE_BPS, SLIP_BPS


def make_execution_aligned_datasets(
    observed_adjusted: pd.DataFrame,
    executable_raw: pd.DataFrame,
    *, fee_bps: float = FEE_BPS,
    slippage_bps: float = SLIP_BPS,
) -> dict[int, pd.DataFrame]:
    if not (np.isfinite(fee_bps) and np.isfinite(slippage_bps)
            and 0 <= fee_bps < 10000 and 0 <= slippage_bps < 10000):
        raise ValueError('Invalid per-side transaction cost')
    if (observed_adjusted.empty or observed_adjusted.index.has_duplicates
            or not observed_adjusted.index.is_monotonic_increasing):
        raise ValueError('Invalid as-of adjusted sessions')
    if (executable_raw.index.has_duplicates or
            not executable_raw.index.equals(observed_adjusted.index)):
        raise ValueError('Adjusted and executable trading sessions must match')
    required = {'open', 'dividend_estimated_at_ex_date'}
    if not required.issubset(executable_raw):
        raise ValueError('Executable raw price and dividend proxy columns required')
    divs = executable_raw['dividend_estimated_at_ex_date'].astype(float)
    if not np.isfinite(divs).all() or (divs < 0).any():
        raise ValueError('Invalid dividend proxy')
    raw_open = executable_raw['open'].astype(float)
    if not np.isfinite(raw_open).all() or (raw_open <= 0).any():
        raise ValueError('Invalid raw opens')
    features = build_features(observed_adjusted, load_catalog())
    result: dict[int, pd.DataFrame] = {}
    # Use finite session offsets; do not expose t+1 or t+h+1 to features.
    for h in (1, 3, 5):
        entry = raw_open.shift(-1)
        exit_ = raw_open.shift(-(h+1))
        entry_filled = entry * (1.0 + slippage_bps/10000) * (1.0 + fee_bps/10000)
        exit_filled = exit_ * (1.0 - slippage_bps/10000) * (1.0 - fee_bps/10000)
        # Ex-date entitlement: entry at t+1 OPEN is ineligible for any
        # distribution on t+1, but gets those on t+2..t+h+1, including
        # the exit morning because shares were held overnight.
        entitled_dividends = sum((divs.shift(-offset) for offset in range(2, h+2)),
                                 start=pd.Series(0., index=divs.index))
        after_costs = (exit_filled + entitled_dividends) / entry_filled - 1.0
        maturity = pd.Series(observed_adjusted.index, index=observed_adjusted.index).shift(-(h+1))
        frame = features.copy()
        frame[f'target_up_{h}d'] = (after_costs > 0).astype('Int64').where(maturity.notna(), pd.NA)
        frame[f'future_return_{h}d'] = after_costs
        frame[f'target_end_session_{h}d'] = maturity
        frame = frame.dropna()
        if not frame[f'target_end_session_{h}d'].gt(frame.index).all():
            raise AssertionError('Target maturity is not strictly after signal')
        result[h] = frame
    return result
