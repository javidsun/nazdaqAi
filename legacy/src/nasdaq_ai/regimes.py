"""F7R: causal regime-state detector and independent no-new-entry research policy.

No optimization to validation/holdout; the cutoffs are frozen hypotheses.
Observes only completed-session prices; does not predict future crashes.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import json
from pathlib import Path

import numpy as np
import pandas as pd

from nasdaq_ai.dual_source_backtest import buyhold, simulate, reconcile
from nasdaq_ai.real_research import HOLDOUT_START, MODELS, prepare_labels, walk_forward


@dataclass(frozen=True)
class RegimeConfig:
    vol_short: int = 20
    vol_long: int = 60
    momentum_window: int = 20
    drawdown_window: int = 60
    stress_vol_ratio: float = 1.30
    stress_momentum: float = -0.02
    stress_drawdown: float = -0.12

    def __post_init__(self):
        if not (2 <= self.vol_short < self.vol_long and self.momentum_window > 1 and self.drawdown_window > 1):
            raise ValueError('Invalid regime rolling windows')
        if not (self.stress_vol_ratio > 1 and -1 < self.stress_momentum < 0 and -1 < self.stress_drawdown < 0):
            raise ValueError('Invalid pre-registered risk levels')


def calculate_regimes(bars: pd.DataFrame, config: RegimeConfig = RegimeConfig()) -> pd.DataFrame:
    """Every state for day t depends solely on adjusted CLOSE through day t.

    Return stds use 20 and 60 observed daily returns; the warmup remains RISK_OFF.
    Low confidence intentionally abstains (no automatic model switching).
    """
    if 'close' not in bars.columns or bars.empty:
        raise ValueError('Need completed-session close prices')
    if bars.index.has_duplicates or not bars.index.is_monotonic_increasing:
        raise ValueError('Dates must be sorted and unique')
    close = bars['close'].astype(float)
    if not np.isfinite(close).all() or (close <= 0).any():
        raise ValueError('Bad close values')
    returns = close.pct_change(fill_method=None)
    short_vol = returns.rolling(config.vol_short, min_periods=config.vol_short).std(ddof=1)
    long_vol = returns.rolling(config.vol_long, min_periods=config.vol_long).std(ddof=1)
    ratio = short_vol.div(long_vol.where(long_vol > 0))
    momentum = close.div(close.shift(config.momentum_window)).sub(1)
    trailing_peak = close.rolling(config.drawdown_window, min_periods=config.drawdown_window).max()
    dd = close.div(trailing_peak).sub(1)
    # No backward-fill, no use of adjusted prices as executable fills.
    mature = ratio.notna() & momentum.notna() & dd.notna()
    vol_stress = (ratio >= config.stress_vol_ratio) & (momentum <= config.stress_momentum)
    dd_stress = dd <= config.stress_drawdown
    risk_off = ~mature | vol_stress | dd_stress
    labels = np.select([~mature, dd_stress, vol_stress],
                       ['WARMUP', 'DRAWDOWN_STRESS', 'VOLATILITY_STRESS'], default='NORMAL')
    return pd.DataFrame({'asof_session':bars.index.astype(str),
                         'volatility_short':short_vol, 'volatility_long':long_vol,
                         'volatility_ratio':ratio, 'momentum':momentum,
                         'trailing_drawdown':dd, 'regime':labels, 'risk_off':risk_off.astype(bool)},
                        index=bars.index)


def gated_signals(predictions: pd.DataFrame, states: pd.DataFrame, model: str) -> pd.DataFrame:
    """Keep forecast intact, create a distinct strategy signal with risk-off abstention.

    'model' must be present in predictions. Missing dates cause a hard failure;
    no implicit timezone/forward fill. Original probabilities never overwritten.
    """
    if model not in MODELS or model not in predictions.columns:
        raise ValueError('Unknown model signal')
    if not {'date','target_end_session'}.issubset(predictions.columns):
        raise ValueError('Missing forecast provenance columns')
    if not predictions.date.lt(HOLDOUT_START).all() or not predictions.target_end_session.lt(HOLDOUT_START).all():
        raise ValueError('Locked holdout must not be accessed')
    if predictions.date.duplicated().any() or not predictions.date.is_monotonic_increasing:
        raise ValueError('Prediction sessions must be ordered and unique')
    if states.index.has_duplicates:
        raise ValueError('Duplicate regime dates')
    missing = set(predictions.date) - set(states.index.astype(str))
    if missing:
        raise ValueError('No regime evidence for forecast dates')
    risk = states['risk_off'].reindex(predictions.date.to_list())
    if risk.isna().any():
        raise ValueError('Missing state: fail closed')
    output = predictions.copy()
    output[f'{model}_gated'] = np.where(risk.to_numpy(dtype=bool), 0.0,
                                        predictions[model].to_numpy(dtype=float))
    return output


def compare_on_existing_predictions(adjusted: pd.DataFrame, executable: pd.DataFrame,
                                    prediction_sets: dict[int, pd.DataFrame],
                                    config: RegimeConfig = RegimeConfig(),
                                    models: tuple[str,...] = ('logistic',)) -> dict:
    states = calculate_regimes(adjusted, config)
    eligible = states[(states.index >= '2020-01-01') & (states.index < HOLDOUT_START)]
    summary = {str(y):{'sessions':int(len(block)),
                        'risk_off_sessions':int(block.risk_off.sum()),
                        'volatility_stress_sessions':int((block.regime == 'VOLATILITY_STRESS').sum()),
                        'drawdown_stress_sessions':int((block.regime == 'DRAWDOWN_STRESS').sum())}
               for y,block in eligible.groupby(eligible.index.str[:4])}
    results = {}
    for h in (1,3,5):
        predictions = prediction_sets[h]
        benchmark = buyhold(executable,predictions)
        comparators = {}
        for model in models:
            gated = gated_signals(predictions,states,model)
            baseline = simulate(executable,predictions,model,h)
            guarded = simulate(executable,gated,model+'_gated',h)
            comparators[model] = {'baseline':baseline,'regime_gated':guarded,
                                  'delta_return_percentage_points':100*(guarded['net_return']-baseline['net_return']),
                                  'delta_max_drawdown_percentage_points':100*(guarded['max_drawdown']-baseline['max_drawdown'])}
        results[f'h{h}'] = {'models':comparators,'buyhold':benchmark}
    return {'evaluation':'DEVELOPMENT_ONLY_NOT_HOLDOUT',
            'strategy':'ENTRY_GATE_ONLY_PREEXISTING_POSITIONS_EXIT_AS_SCHEDULED',
            'parameter_status':'PRE_REGISTERED_HYPOTHESIS_NOT_TUNED_ON_EVALUATION',
            'config':asdict(config), 'regime_counts_by_year':summary,
            'results':results,'holdout_scored':False, 'live_profitability_verified':False}


def run(adjusted_file: Path, raw_close_file: Path, output: Path,
        *, models: tuple[str,...] = ('logistic',)) -> dict:
    adjusted, executable, audit = reconcile(adjusted_file.read_bytes(),raw_close_file.read_bytes())
    datasets = prepare_labels(adjusted)
    predictions = {h:walk_forward(datasets[h],h)[0] for h in (1,3,5)}
    result = compare_on_existing_predictions(adjusted,executable,predictions,models=models)
    result['source_audit']=audit
    output.mkdir(parents=True,exist_ok=True)
    calculate_regimes(adjusted).loc[lambda x:x.index < HOLDOUT_START].to_csv(output/'development_regime_states.csv')
    (output/'f7r_regime_report.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    return result


def main():
    import argparse
    p=argparse.ArgumentParser(description='F7R QQQ regime policy comparison; research only')
    p.add_argument('--adjusted',type=Path,default=Path('data/real/QQQ_adjusted.csv'))
    p.add_argument('--raw-close',type=Path,default=Path('data/real/QQQ_raw_adj_close.csv'))
    p.add_argument('--output',type=Path,default=Path('reports/f7r_real'))
    args=p.parse_args()
    report=run(args.adjusted,args.raw_close,args.output)
    print(json.dumps({'status':report['evaluation'],'output':str(args.output),'holdout_scored':False}))


if __name__ == '__main__':
    main()
