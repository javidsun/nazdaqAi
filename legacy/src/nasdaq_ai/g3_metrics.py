"""G3 trustworthy risk/return + probability scoring of verified research artifacts.

No dataset fetch, training, re-fit or parameter search happens in this module.
The frozen DEV protocol never touches 2025+ holdout. Any unverified receipt
is fatal and is not a prompt to weaken the evidence gate.
"""
from __future__ import annotations

import json
from hashlib import sha256
from math import sqrt
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from nasdaq_ai.real_research import MODELS, HOLDOUT_START

HORIZONS = (1, 3, 5)
CAPITAL = 10_000.0
BINS = 10


def _finite(values: np.ndarray, name: str) -> None:
    if not np.isfinite(values).all():
        raise ValueError(f'{name}: NaN/Infinity forbidden')


def risk_metrics(equity: pd.DataFrame, *, capital: float = CAPITAL,
                 sessions_year: int = 252, annual_risk_free: float = 0.) -> dict[str, Any]:
    """Report daily marked-to-opening equity economics with cash days included.

    Annualized Sharpe = sqrt(252) * mean(daily excess) / sample std; this
    conventional estimator is NOT a serial-correlation-corrected Sharpe.
    """
    if (not 0 <= annual_risk_free < 1 or not capital > 0 or sessions_year < 200):
        raise ValueError('Invalid capital or risk-free contract')
    if not {'date', 'equity', 'cash', 'shares', 'open_price'}.issubset(equity):
        raise ValueError('Missing independent equity ledger fields')
    if len(equity) < 2 or equity.date.duplicated().any() or not equity.date.is_monotonic_increasing:
        raise ValueError('Insufficient, duplicated or unsorted equity dates')
    if not equity.date.astype(str).lt(HOLDOUT_START).all():
        raise ValueError('DEV evaluator attempted to access 2025+ holdout')
    e = equity.equity.to_numpy(float)
    _finite(e, 'equity')
    _finite(equity[['cash','shares','open_price']].to_numpy(float), 'ledger')
    if np.any(e <= 0) or np.any(equity.shares.to_numpy(float) < 0):
        raise ValueError('Nonpositive equity or short positions unsupported')
    if not np.allclose(e, equity.cash.to_numpy(float) + equity.shares.to_numpy(float) * equity.open_price.to_numpy(float), rtol=1e-10, atol=1e-6):
        raise ValueError('Cash + shares * price != equity')
    # Account for initial capital: first mark may already have entry costs/gap.
    values = np.r_[float(capital), e]
    returns = values[1:] / values[:-1] - 1.
    _finite(returns, 'returns')
    excess = returns - ((1+annual_risk_free)**(1/sessions_year)-1)
    sd = float(np.std(excess, ddof=1)) if len(excess) > 1 else 0.
    sharpe = float(np.sqrt(sessions_year) * np.mean(excess) / sd) if sd > 1e-14 else None
    downside = float(np.sqrt(np.mean(np.minimum(excess, 0)**2)))
    sortino = float(np.sqrt(sessions_year) * np.mean(excess) / downside) if downside > 1e-14 else None
    maxdd = float(np.min(values / np.maximum.accumulate(values) - 1.))
    net = float(values[-1]/capital - 1)
    cagr = float((values[-1]/capital)**(sessions_year/len(returns))-1)
    yearly: dict[str, dict] = {}
    for year, grp in pd.DataFrame({'date':equity.date, 'return':returns}).groupby(lambda i: str(equity.date.iloc[i])[:4], sort=True):
        yearly[year] = {'sessions':int(len(grp)), 'linked_return':float(np.prod(1+grp['return'])-1)}
    return {
        'start_capital_usd':float(capital), 'end_capital_usd':float(values[-1]),
        'net_profit_usd':float(values[-1]-capital), 'net_return':net,
        'cagr':cagr, 'annualized_volatility':float(sd*sqrt(sessions_year)),
        'annualized_sharpe_rf0':sharpe, 'annualized_sortino_rf0':sortino,
        'max_drawdown':maxdd,
        'calmar':float(cagr / (-maxdd)) if maxdd < -1e-12 else None,
        'sessions':int(len(returns)), 'invested_sessions':int((equity.shares>0).sum()),
        'exposure_ratio':float((equity.shares>0).mean()),
        'annual_linked_returns':yearly,
        'sharpe_caveat':'sqrt(252) assumes sufficiently weak return serial dependence; autocorrelation-aware CI not estimated',
        'dividend_caveat':'economic cash credits are inferred from adjustment ratios, not fund-verified payment dates',
    }


def paired_return_bootstrap(candidate: pd.DataFrame, benchmark: pd.DataFrame, *,
                            block_size: int = 20, resamples: int = 1500,
                            familywise_alpha: float = 0.05, comparisons: int = 9,
                            seed: int = 42) -> dict[str, Any]:
    """Circular block bootstrap CI for mean daily excess vs *aligned* buyhold.

    This is a sensitivity/uncertainty screen, not a guaranteed valid confidence
    interval for adaptive, selected strategies or non-stationary markets.
    Bonferroni treats the nine model-horizon comparisons conservatively.
    """
    if not (3 <= block_size < len(candidate) and 100 <= resamples <= 50_000
            and 0 < familywise_alpha < 1 and comparisons >= 1):
        raise ValueError('Invalid bootstrap pre-registration')
    if not candidate.date.reset_index(drop=True).equals(benchmark.date.reset_index(drop=True)):
        raise ValueError('Paired comparison requires identical session dates')
    def series(df):
        e=np.r_[CAPITAL, df.equity.to_numpy(float)]
        _finite(e, 'equity series')
        if (e<=0).any(): raise ValueError('Negative equity')
        return e[1:]/e[:-1]-1
    differences=series(candidate)-series(benchmark)
    rng=np.random.default_rng(seed)
    n=len(differences);count=(n+block_size-1)//block_size
    estimates=np.empty(resamples)
    for iteration in range(resamples):
        start=rng.integers(0,n,size=count)
        offsets=(start[:,None]+np.arange(block_size)[None,:])%n
        estimates[iteration]=differences[offsets.ravel()[:n]].mean()
    # Simultaneous two-sided Bonferroni interval: alpha/(2*m) per tail.
    tail_probability = familywise_alpha / (2 * comparisons)
    lo=float(np.quantile(estimates, tail_probability))
    hi=float(np.quantile(estimates, 1-tail_probability))
    return {'daily_mean_excess':float(np.mean(differences)),
            'lower_bonferroni_percentile':lo,'upper_bonferroni_percentile':hi,
            'lower_exceeds_zero':lo>0,'tail_probability':tail_probability,
            'confidence_coverage_familywise':1-familywise_alpha,
            'bootstrap_block_sessions':block_size,
            'bootstrap_samples':resamples,'familywise_alpha':familywise_alpha,
            'comparisons':comparisons,
            'caveat':'Circular block percentile bootstrap is exploratory and ignores hyperparameter-search selection uncertainty'}


def probability_metrics(predictions: pd.DataFrame, kind: str, *, bins: int = BINS) -> dict[str, Any]:
    if kind not in predictions or not {'date','target','target_end_session'}.issubset(predictions):
        raise ValueError('Prediction output schema mismatch')
    if len(predictions) < 20 or not predictions.date.astype(str).lt(HOLDOUT_START).all() or not predictions.target_end_session.astype(str).lt(HOLDOUT_START).all():
        raise ValueError('Missing development data or holdout leakage')
    y = predictions.target.to_numpy(dtype=float)
    p = predictions[kind].to_numpy(dtype=float)
    _finite(y, 'target'); _finite(p,'probability')
    if not np.isin(y,[0.,1.]).all() or ((p<0)|(p>1)).any():
        raise ValueError('Non-binary outcome or invalid probability')
    eps = 1e-12
    logloss = float(-np.mean(y*np.log(np.clip(p,eps,1-eps))+(1-y)*np.log(np.clip(1-p,eps,1-eps))))
    brier = float(np.mean((p-y)**2))
    reliability = []
    weighted_calibration_error = 0.
    for idx in range(bins):
        lo,hi=idx/bins,(idx+1)/bins
        selected=(p>=lo)&((p<hi) if idx < bins-1 else (p<=hi))
        count=int(selected.sum())
        if count:
            pavg=float(np.mean(p[selected])); yavg=float(np.mean(y[selected]))
            weighted_calibration_error+=count/len(y)*abs(yavg-pavg)
            reliability.append({'bin':idx,'count':count,'mean_prediction':pavg,'frequency_up':yavg})
    return {'samples':len(y),'brier':brier,'log_loss':logloss,
            'accuracy_at_0_5':float(np.mean((p>=.5)==y)),
            'roc_auc':float(roc_auc_score(y,p)) if len(np.unique(y))==2 else None,
            'expected_calibration_error_10_bins':float(weighted_calibration_error),
            'reliability_bins':reliability,
            'observed_positive_fraction':float(np.mean(y))}


def trade_diagnostics(trades: pd.DataFrame) -> dict[str, Any]:
    if not {'net_return','entry_equity','exit_equity'}.issubset(trades):
        raise ValueError('Trade ledger missing economic fields')
    if trades.empty:
        return {'trades':0,'win_rate':None,'profit_factor':None,'mean_trade_return':None}
    t=trades.copy()
    for col in ('net_return','entry_equity','exit_equity'):
        _finite(t[col].to_numpy(float), col)
    if (t.entry_equity<=0).any() or (t.exit_equity<0).any():
        raise ValueError('Invalid trade equity')
    if not np.allclose(t.exit_equity/t.entry_equity-1,t.net_return,atol=1e-8,rtol=1e-8):
        raise ValueError('Trade return/ledger inconsistency')
    dollars=(t.exit_equity-t.entry_equity).to_numpy(float)
    gross_gain=float(dollars[dollars>0].sum()); gross_loss=float(-dollars[dollars<0].sum())
    return {'trades':len(t),'win_rate':float((t.net_return>0).mean()),
            'profit_factor':gross_gain/gross_loss if gross_loss>0 else None,
            'mean_trade_return':float(t.net_return.mean()),
            'gross_winning_dollars':gross_gain,'gross_losing_dollars':gross_loss}


def benchmark_curve(price_source: pd.DataFrame, predictions: pd.DataFrame,
                    *, fee_bps: float = 1., slippage_bps: float = 2.) -> pd.DataFrame:
    """Full cash+shares+dividend series: same fill contract as G2 buyhold.

    The final record includes liquidation, so return/CAGR include both costs.
    """
    if predictions.empty:
        raise ValueError('Missing prediction signal dates')
    prices = price_source.reset_index()
    ix = prices.index[prices.date == str(predictions.date.min())]
    if len(ix)!=1:
        raise ValueError('Benchmark first session missing')
    start=int(ix[0])+1
    if start >= len(prices):
        raise ValueError('Benchmark first execution session missing')
    first_open=float(prices.at[start,'open'])
    cost=(fee_bps+slippage_bps)/10000
    shares=CAPITAL/(first_open*(1+cost))
    dividends=0.
    rows=[]
    for i in range(start,len(prices)):
        day=str(prices.at[i,'date'])
        opened=float(prices.at[i,'open'])
        if i>start: dividends+=shares*float(prices.at[i,'dividend_estimated_at_ex_date'])
        is_last=i==len(prices)-1
        marked=dividends+shares*opened*(1-cost if is_last else 1.)
        rows.append({'date':day,'cash':marked if is_last else dividends,
                     'shares':0. if is_last else shares,'open_price':opened,'equity':marked})
    return pd.DataFrame(rows)


def evaluate(report_path: Path, adjusted_path: Path, raw_path: Path, output: Path) -> dict[str,Any]:
    """Fail closed unless real original-file and artifact gate passes.

    Computes all models' DEV diagnostics and comparison on 2020–24 only.
    Never reads training data/holdout for optimization.
    """
    from scripts.release_gate import check
    from nasdaq_ai.dual_source_backtest import reconcile
    gate=check(report_path,adjusted_path,raw_path)
    result={'phase':'G3','source':'pinned_public_history_research',
            'protocol':'g3_dev_protocol_v1','real_e2e_gate':gate['research_gate_status'],
            'final_holdout_2025_2026_scored':False,
            'production_approved':False,'live_trades':0,
            'issues':list(gate['issues']),'horizons':{},
            'promotion_to_continuous_learning':'BLOCKED'}
    if not gate['real_python_run_approved']:
        result['status']='BLOCKED_SOURCE_OR_EVIDENCE'
        output.parent.mkdir(parents=True,exist_ok=True)
        output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
        return result
    report=json.loads(report_path.read_text())
    _, executable, _ = reconcile(adjusted_path.read_bytes(), raw_path.read_bytes())
    # G2 sources are validated. Every observed file is already digest-checked.
    for horizon in HORIZONS:
        prefix=f'h{horizon}'
        preds=pd.read_csv(report_path.parent/f'predictions_{prefix}.csv')
        models={}
        for model in MODELS:
            cash=pd.read_csv(report_path.parent/f'equity_{prefix}_{model}.csv')
            trades=pd.read_csv(report_path.parent/f'trades_{prefix}_{model}.csv')
            risk=risk_metrics(cash)
            prob=probability_metrics(preds,model)
            td=trade_diagnostics(trades)
            summary=report['results'][prefix]['models'][model]['backtest']
            if not np.isclose(risk['net_profit_usd'],summary['net_profit'],rtol=1e-9,atol=1e-5):
                raise AssertionError(f'{prefix} {model}: equity series differs from validated summary')
            e=cash.equity.to_numpy(dtype=float)
            legacy_drawdown=float(np.min(e/np.maximum.accumulate(e)-1))
            if not np.isclose(legacy_drawdown,summary['max_drawdown'],rtol=1e-8,atol=1e-6):
                raise AssertionError(f'{prefix} {model}: historical ledger drawdown differs from validated summary')
            if td['trades']!=summary['round_trips']:
                raise AssertionError(f'{prefix} {model}: trades differ')
            models[model]={'risk':risk,'probability':prob,'trades':td}
        benchmark=benchmark_curve(executable,preds)
        benchmark_risk=risk_metrics(benchmark)
        old_bh=report['results'][prefix]['benchmark']
        if not np.isclose(benchmark_risk['end_capital_usd'],old_bh['capital_end'],atol=1e-5,rtol=1e-9):
            raise AssertionError(f'{prefix}: independent BuyHold final capital differs from G2')
        prior=models['unconditional']['probability']['brier']
        decision={}
        for kind in ('logistic','xgboost','lightgbm'):
            m=models[kind]
            r=m['risk']
            quality=m['probability']['brier'] < prior-1e-5
            beats_return=r['end_capital_usd'] > benchmark_risk['end_capital_usd']
            beats_risk=(r['annualized_sharpe_rf0'] is not None
                and benchmark_risk['annualized_sharpe_rf0'] is not None
                and r['annualized_sharpe_rf0'] > benchmark_risk['annualized_sharpe_rf0'] + 0.1)
            beats_dd=r['max_drawdown'] >= benchmark_risk['max_drawdown']
            model_curve=pd.read_csv(report_path.parent/f'equity_{prefix}_{kind}.csv')
            bs=paired_return_bootstrap(model_curve,benchmark)
            decision[kind]={'brier_beats_prior':quality,'net_profit_beats_buyhold':beats_return,
                            'sharpe_beats_buyhold_plus_0_1':beats_risk,
                            'maxdd_not_worse_than_buyhold':beats_dd,
                            'min_30_completed_trades':m['trades']['trades']>=30,
                            'bootstrap_daily_excess':bs,
                            'development_candidate_pass':all((quality,beats_return,beats_risk,
                                beats_dd,m['trades']['trades']>=30,bs['lower_exceeds_zero']))} 
        result['horizons'][prefix]={'models':models,'buyhold':benchmark_risk,
                                   'benchmark_no_trade_capital':CAPITAL,
                                   'frozen_candidate_gates':decision}
    result['status']='DEV_SCORED_NOT_EDGE_CERTIFIED'
    result['any_candidate_meets_development_gate']=any(
        d['development_candidate_pass']
        for h in result['horizons'].values() for d in h['frozen_candidate_gates'].values())
    result['promotion_to_continuous_learning']='BLOCKED_PENDING_PRE_REGISTERED_HOLDOUT_AND_PAPER'
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    return result
