#!/usr/bin/env python3
"""G3.3 diagnostic-only secondary financial audit of 72 G3.2 forecasts.

Requires the ORIGINAL G3 equity ledger files and the ORIGINAL G3.2 forecast
CSV files preserved in Master. This DOES NOT reconstruct 2015-2024 market data:
only 2020-2024 executable OPEN prices and *estimated* ex-date dividend cash
are inferred from independent G3 trade-ledger holdings/cash, except known
pinned-source day anchors explicitly documented below. Therefore no broker
certification or uninspected holdout is possible from this evidence.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from nasdaq_ai.g3_metrics import risk_metrics, trade_diagnostics, benchmark_curve, probability_metrics
from nasdaq_ai.real_e2e import replay_ledger
from nasdaq_ai.dual_source_backtest import simulate

MODELS=('logistic','xgboost','lightgbm')
FEATURES=('full','drop_return_1d','drop_return_3d','drop_return_5d','drop_volatility_5d',
          'drop_ma5_gap','drop_intraday_range','drop_volume_ratio5')
HORIZONS=(1,3,5)
HOLDOUT='2025-01-01'
COSTS={'original_3bps_side':(1.,2.),'stress_10bps_side':(5.,5.),'stress_15bps_side':(5.,10.)}

# Same pinned public GitHub sources used by original G3, read via connected
# GitHub fetch_file at original blob refs. These limited *DEV* anchors are not
# a substitute for original full signed vendor datasets.
PINNED_DEV_ANCHORS={
 '2020-01-02':{'adjusted_open':206.1798,'adjusted_close':207.8723,
               'raw_close':216.16000366210938},
 '2023-12-15':{'adjusted_close':398.5453,'raw_close':405.3399963378906},
 '2023-12-18':{'adjusted_close':401.0556,'raw_close':407.0799865722656},
 '2024-12-30':{'adjusted_close':511.2669,'raw_close':515.6099853515625},
 '2024-12-31':{'adjusted_close':506.9239,'raw_close':511.2300109863281},
}

def _ratio(date:str)->float:
 x=PINNED_DEV_ANCHORS[date]
 return x['adjusted_close']/x['raw_close']

def _anchor_div(prior:str,current:str)->float:
 x=PINNED_DEV_ANCHORS[prior]
 return max(0.,x['raw_close']*(1-_ratio(prior)/_ratio(current)))

def digest(path:Path)->str:
 return hashlib.sha256(path.read_bytes()).hexdigest()

def reconstruct_open_div_from_g3(g3:Path)->tuple[pd.DataFrame,dict]:
 """Invert 15 saved G3 economic ledgers and require agreement on every overlap."""
 paths=sorted(g3.glob('equity_h[135]_*.csv'))
 if len(paths)!=18:
  raise ValueError(f'Expected precisely 18 historical G3 equity curves; found {len(paths)}')
 frames={p.stem:pd.read_csv(p) for p in paths}
 ref=frames['equity_h5_always_up'];dates=ref.date.tolist()
 if len(dates)!=1257 or dates[0]!='2020-01-03' or dates[-1]!='2024-12-31':
  raise ValueError('Historical research sessions mismatch')
 observations={d:[] for d in dates}
 for name,frame in frames.items():
  if frame.date.tolist()!=dates or not np.allclose(frame.open_price,ref.open_price,atol=1e-8,rtol=1e-12):
   raise ValueError('Inconsistent historical G3 opening price series')
  for i in range(1,len(frame)):
   pre=frame.iloc[i-1];cur=frame.iloc[i];shares=float(pre.shares)
   if shares<=1e-14:continue
   if float(cur.shares)<1e-14:
    proceeds=shares*float(cur.open_price)*(1-.0002)*(1-.0001)
   elif np.isclose(float(cur.shares),shares,rtol=1e-12,atol=1e-8):
    proceeds=0.
   else:raise ValueError(f'Unexpected position transition {name} {cur.date}')
   dividend=(float(cur.cash)-float(pre.cash)-proceeds)/shares
   observations[str(cur.date)].append((name,dividend))
 unknown=[d for d,observed in observations.items() if not observed]
 if set(unknown)!={'2020-01-03','2023-12-18','2024-12-31'}:
  raise ValueError(f'Missing dividend evidence changed: {unknown}')
 # 2023-12-18 is a real estimated ex-date event missing from ALL G3
 # portfolio holdings. Zero-filling it would bias 72 new variants.
 explicit={'2020-01-03':0.,'2023-12-18':_anchor_div('2023-12-15','2023-12-18'),
           '2024-12-31':_anchor_div('2024-12-30','2024-12-31')}
 # The 2024-12-31 ratio shift is numerical vendor rounding (not a dividend).
 if explicit['2024-12-31']>.0002:
  raise ValueError('Unexpected year-end dividend requires new provenance')
 explicit['2024-12-31']=0.
 values={}
 for date,items in observations.items():
  if items:
   est=np.asarray([v for _,v in items],dtype=float)
   if np.ptp(est)>1e-7 or est.max()>=10 or est.min() < -1e-7:
    raise ValueError(f'Inconsistent G3 cash/dividend inference on {date}')
   values[date]=max(0.,float(np.median(est)))
  else:values[date]=explicit[date]
 start=PINNED_DEV_ANCHORS['2020-01-02']
 first_open=start['adjusted_open']*start['raw_close']/start['adjusted_close']
 out=pd.DataFrame({'date':['2020-01-02']+dates,
                   'open':[first_open]+ref.open_price.tolist(),
                   'dividend_estimated_at_ex_date':[0.]+[values[d] for d in dates]}).set_index('date')
 assert out.index.max()<HOLDOUT
 audit={'g3_equity_sources_count':len(paths),'derivation':'invert prior-position dividends and sale proceeds from prior G3 cash/share ledger',
        'distinct_matured_dates':len(dates), 'dividend_ex_date_events':sum(v>.04 for v in values.values()),
        'days_without_historical_position_coverage':unknown,
        '2023_12_18_missing_dividend_from_original_ledger_usd_per_share':explicit['2023-12-18'],
        'independent_pinned_public_source_anchor_dates':list(PINNED_DEV_ANCHORS),
        'full_original_pinned_source_bytes_in_master':False,
        'status':'SECONDARY_RESEARCH_LEDGER_RECONSTRUCTION_NOT_VENDOR_SOURCE_CERTIFICATION'}
 return out,audit

def third_engine(prices:pd.DataFrame,pred:pd.DataFrame,model:str,h:int,fee:float=1.,slip:float=2.)->pd.DataFrame:
 """Self-contained trade-rule reconstruction, not using either portfolio engine."""
 assert pred.date.max()<HOLDOUT and pred.target_end_session.max()<HOLDOUT
 rows=prices.reset_index();lookup=dict(zip(pred.date,pred[model]));
 start=rows.index[rows.date.eq(pred.date.iloc[0])].item()+1
 free=10000.;quantity=0.;expiry=-1;daily=[];ff=fee/10000;ss=slip/10000
 for i in range(start,len(rows)):
  day=str(rows.at[i,'date']);op=float(rows.at[i,'open']);div=float(rows.at[i,'dividend_estimated_at_ex_date'])
  if quantity:free+=quantity*div
  if quantity and i==expiry:
   free+=quantity*op*(1-ff)*(1-ss)
   quantity=0.
  elif not quantity and lookup.get(str(rows.at[i-1,'date']),0.)>=.60 and i+h<len(rows):
   quantity=free/(op*(1+ff)*(1+ss));free=0.;expiry=i+h
  daily.append((day,free,quantity,op,free+quantity*op))
 if quantity:raise ValueError('Unexpected unclosed holding')
 return pd.DataFrame(daily,columns=['date','cash','shares','open_price','equity'])

def differential_returns(a:pd.DataFrame,b:pd.DataFrame)->np.ndarray:
 if a.date.tolist()!=b.date.tolist():raise ValueError('unaligned comparison')
 x=np.r_[10000.,a.equity.to_numpy(float)];y=np.r_[10000.,b.equity.to_numpy(float)]
 return x[1:]/x[:-1]-y[1:]/y[:-1]

def simultaneous_max_bootstrap(diff:np.ndarray,*,reps:int=10000,block:int=20,seed:int=42)->dict:
 """Exploratory selection-aware 1-sided familywise block-percentile screen.

 No model promotion: all strategies tuned/evaluated repeatedly on the SAME DEV.
 This cannot eliminate adaptive research bias or prove live edge.
 """
 if diff.ndim!=2 or diff.shape[0]!=72 or diff.shape[1]<1200 or reps<2000:
  raise ValueError('Mismatch in frozen 72-member bootstrap family')
 rng=np.random.default_rng(seed)
 means=diff.mean(axis=1); centered=diff-means[:,None]
 n=diff.shape[1];blocks=(n+block-1)//block;offset=np.arange(block)
 max_boot=np.empty(reps)
 # BLAS uses 1 thread to make CPU and timing predictable.
 from threadpoolctl import threadpool_limits
 with threadpool_limits(limits=1):
  for offset_run in range(0,reps,100):
   c=min(100,reps-offset_run)
   starts=rng.integers(0,n,size=(c,blocks))
   idx=((starts[:,:,None]+offset[None,None,:])%n).reshape(c,-1)[:,:n]
   weights=np.zeros((n,c),dtype=float)
   for j in range(c):weights[:,j]=np.bincount(idx[j],minlength=n)/n
   centered_means=centered@weights
   max_boot[offset_run:offset_run+c]=np.max(centered_means,axis=0)
 threshold=float(np.quantile(max_boot,.95));observed=float(max(means))
 return {'familywise_one_sided_95pct_max_centered_bootstrap_critical_daily_excess':threshold,
         'max_observed_daily_excess':observed,
         'max_test_pvalue_exploratory':float((np.count_nonzero(max_boot>=observed)+1)/(reps+1)),
         'positive_simultaneous_lower_count':int((means-threshold>0).sum()),
         'max_simultaneous_lower_daily_excess':float(np.max(means-threshold)),
         'resamples':reps,'block_size':block,'seed':seed,
         'constraint':'post-selection DEV research; p-value does not validate out-of-sample trading profitability'}

def audit(root:Path,output:Path,reps:int=10000)->dict:
 project=root
 g3=project/'reports/g3/run_20261017T212507_8119'
 g32=project/'reports/g3_2/real_source_feature_ablation'
 old=json.loads((g32/'g3_2_ablation.json').read_text())
 prices,derivation=reconstruct_open_div_from_g3(g3)
 output.mkdir(parents=True,exist_ok=True)
 price_path=output/'reconstructed_dev_execution_evidence.csv'
 prices.to_csv(price_path,index_label='date',float_format='%.17g')
 # Recover all original 15 portfolios (including always-up and unconditional).
 original_checks=[]
 for h in HORIZONS:
  pred=pd.read_csv(g3/f'predictions_h{h}.csv')
  for m in ('always_up','unconditional',*MODELS):
   trades,equity,summary=replay_ledger(prices,pred,m,h)
   original=pd.read_csv(g3/f'equity_h{h}_{m}.csv')
   diff=float(np.max(np.abs(equity.equity-original.equity)))
   if diff>1e-6:raise AssertionError(f'G3 reference parity {h} {m}: {diff}')
   original_checks.append({'h':h,'model':m,'max_equity_usd_error':diff})
 all_diffs=[];rows=[];all_checks=[]
 for h in HORIZONS:
  ref=pd.read_csv(g3/f'predictions_h{h}.csv')
  baseline=benchmark_curve(prices,ref)
  for m in MODELS:
   for variant in FEATURES:
    name=f'h{h}_{m}_{variant}'
    csv_path=g32/f'predictions_{name}.csv'
    forecast=pd.read_csv(csv_path)
    if digest(csv_path)!=old['artifacts_sha256'][csv_path.name]:raise ValueError(f'Altered original forecast: {name}')
    if forecast.date.max()>=HOLDOUT or forecast.target_end_session.max()>=HOLDOUT:raise ValueError('Holdout disclosure')
    ledger,equity,summary=replay_ledger(prices,forecast,m,h)
    ref_result=simulate(prices,forecast,m,h)
    third=third_engine(prices,forecast,m,h)
    ref_equity_error=float(np.max(np.abs(equity.equity-third.equity)))
    if ref_equity_error>1e-6 or abs(summary['capital_end']-ref_result['capital_end'])>1e-6:
     raise AssertionError(f'Independent triple accounting engines diverged {name}')
    risk=risk_metrics(equity);economics=old['horizons'][f'h{h}'][m][variant]['economics']
    pnl_diff=float(risk['net_profit_usd']-economics['net_profit_usd'])
    sharpe_diff=float((risk['annualized_sharpe_rf0'] or 0)-(economics['sharpe_rf0'] or 0))
    if abs(pnl_diff)>1e-5 or abs(sharpe_diff)>1e-8:
     raise AssertionError(f'G3.2 originally reported metrics differ {name}: {pnl_diff} {sharpe_diff}')
    prob=probability_metrics(forecast,m)
    if abs(prob['brier']-old['horizons'][f'h{h}'][m][variant]['prediction']['brier'])>1e-9:
     raise AssertionError(f'Probability mismatch {name}')
    stats=trade_diagnostics(ledger)
    stress=[]
    for label,(fee,slip) in COSTS.items():
     if label=='original_3bps_side':rr=risk
     else:
      _,stress_equity,_=replay_ledger(prices,forecast,m,h,fee_bps=fee,slippage_bps=slip)
      rr=risk_metrics(stress_equity)
     stress.append({'case':label,'net_profit_usd':rr['net_profit_usd'],
                    'sharpe_rf0':rr['annualized_sharpe_rf0'],'max_drawdown':rr['max_drawdown']})
    d=differential_returns(equity,baseline)
    all_diffs.append(d)
    row={'variant_id':name,'horizon':h,'model':m,'feature_subset':variant,
         'research_scope':'DEV_2020_2024_REPEATEDLY_INSPECTED',
         'net_profit_usd':risk['net_profit_usd'],'cagr':risk['cagr'],
         'sharpe_rf0':risk['annualized_sharpe_rf0'],'sortino_rf0':risk['annualized_sortino_rf0'],
         'max_drawdown':risk['max_drawdown'],'exposure':risk['exposure_ratio'],
         'trades':stats['trades'],'win_rate':stats['win_rate'],
         'profit_factor':stats['profit_factor'],
         'brier':prob['brier'],'logloss':prob['log_loss'],'roc_auc':prob['roc_auc'],
         'benchmark_profit_usd':risk_metrics(baseline)['net_profit_usd'],
         'mean_daily_excess_benchmark':float(d.mean()),
         'independent_engines_max_equity_error':ref_equity_error,
         'original_report_pnl_delta':pnl_diff,'original_report_sharpe_delta':sharpe_diff,
         'cost_stress':stress,
         'original_prediction_sha256':digest(csv_path),'promotable':False}
    rows.append(row)
    ledger.to_csv(output/f'trades_{name}.csv',index=False,float_format='%.17g')
    equity.to_csv(output/f'equity_{name}.csv',index=False,float_format='%.17g')
    all_checks.append({'id':name,'engines':['simulate','replay_ledger','third_engine'],
                       'max_day_equity_error':ref_equity_error,'pnl_difference':pnl_diff})
 results=pd.DataFrame([{k:v for k,v in item.items() if k!='cost_stress'} for item in rows]);results.to_csv(output/'g3_3_72_model_scorecard.csv',index=False)
 stress_rows=[{'variant_id':r['variant_id'],**c} for r in rows for c in r['cost_stress']]
 pd.DataFrame(stress_rows).to_csv(output/'g3_3_cost_stress_216.csv',index=False)
 diff=np.asarray(all_diffs,dtype=float)
 bootstrap={str(b):simultaneous_max_bootstrap(diff,reps=reps,block=b,seed=42) for b in (10,20,40)}
 best=sorted(rows,key=lambda d:d['net_profit_usd'],reverse=True)[:6]
 report={'status':'G3_3_SECONDARY_ECONOMIC_REPLAY_VERIFIED_NOT_SOURCE_VINTAGE_CERTIFIED',
         'version':'G3.3-SECONDARY-DIAGNOSTIC-v1','parent_protocol':'G3.2-DEV-ABLATION-FROZEN-v1',
         'holdout_scored':False,'source_bytes_original_available':False,
         'source_reconstruction':derivation,
         'original_g3_portfolios_replayed':len(original_checks),
         'g3_2_portfolios_replayed':len(rows),
         'third_engine_portfolios_checked':len(all_checks),
         'full_original_report_agreements':len(rows),
         'file_sha256_checks':len(rows),
         'benchmark_profit_usd':risk_metrics(benchmark_curve(prices,pd.read_csv(g3/'predictions_h5.csv')))['net_profit_usd'],
         'positive_dev_profit_above_benchmark':sum(r['net_profit_usd']>r['benchmark_profit_usd'] for r in rows),
         'top_reported_development_strategies':best,
         'familywise_max_bootstrap_exploratory':bootstrap,
         'champion':None,'champion_approved':False,
         'reason_no_champion':'Same repeatedly-inspected 2020–2024 research sample; multiple comparisons and probability quality not validated on fresh data; bootstrap cannot undo adaptive search or substitute for real forward testing',
         'production_approved':False,'continuous_learning_model_promotion_enabled':False,
         'estimated_ex_dividend_cash_not_vetted_vendor_record':True,
         'individual_cases':rows,
         'output_receipts_sha256':{p.name:digest(p) for p in sorted(output.glob('*.csv'))}}
 (output/'g3_3_secondary_audit.json').write_text(json.dumps(report,indent=2,allow_nan=False,ensure_ascii=False)+'\n')
 return report

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--project',type=Path,default=Path('.'))
 parser.add_argument('--output',type=Path,default=Path('reports/g3_3'))
 parser.add_argument('--resamples',type=int,default=10000)
 args=parser.parse_args();summary=audit(args.project,args.output,args.resamples)
 print(json.dumps({'status':summary['status'],'replayed':summary['g3_2_portfolios_replayed'],
                   'independent_engines':summary['third_engine_portfolios_checked'],
                   'nominal_over_benchmark':summary['positive_dev_profit_above_benchmark'],
                   'max_bootstrap_20':summary['familywise_max_bootstrap_exploratory']['20'],
                   'approved_champion':summary['champion_approved']},indent=2))
