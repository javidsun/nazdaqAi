"""Research-only, prospective reward/penalty router for QQQ model cohorts.

NOT an RL training environment, production trading engine, broker connector, or
proof of trading edge. Rewards become available ONLY after independently
provided *post-forecast* outcomes mature. Each horizon is scored separately.

Ledger is locally append-only and tamper-evident via canonical SHA-256; it is
NOT externally time-stamped or a certified vendor market feed.
"""
from __future__ import annotations

import argparse
from datetime import datetime, date, timezone
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any

import yaml

SCHEMA = 'NASDAQ_AI_REWARD_ROUTER_V1'
MIN_ORIGIN = '2026-10-19'
SUPPORTED_HORIZONS = (1, 3, 5)


def canonical(obj: object) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8')


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def utc(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError('A timezone-aware timestamp is required')
    return dt.astimezone(timezone.utc)


def _day(raw: str) -> date:
    d = date.fromisoformat(raw)
    if d.isoformat() != raw:
        raise ValueError('Dates must be canonical YYYY-MM-DD')
    return d


def load_policy(path: Path) -> dict[str, Any]:
    policy = yaml.safe_load(path.read_text())
    if policy.get('schema') != SCHEMA or policy.get('mode') != 'RESEARCH_SHADOW_ONLY':
        raise ValueError('Unsupported or unsafe reward policy')
    active = policy['active_models']
    if len(active) < 2 or len(set(active)) != len(active) or not all(isinstance(x,str) and x.isidentifier() for x in active):
        raise ValueError('Model IDs must be unique, nonempty and safe')
    if set(active).intersection(set(policy.get('planned_models', []))):
        raise ValueError('Planned but unimplemented models cannot receive weight')
    if policy['minimum_common_matured_sessions'] < 2 or policy['recent_window_sessions'] < policy['minimum_common_matured_sessions']:
        raise ValueError('Invalid sample bounds')
    if not (0 < policy['decay_per_session'] <= 1 and policy['temperature'] > 0):
        raise ValueError('Invalid reward decay / temperature')
    n = len(active)
    lo, hi = policy['minimum_weight'], policy['maximum_weight']
    if not (0 <= lo <= 1/n <= hi <= 1 and n*lo <= 1 <= n*hi):
        raise ValueError('Infeasible or unsafe portfolio weight bounds')
    if policy.get('broker_orders_enabled') is not False or policy.get('auto_promotion_enabled') is not False:
        raise ValueError('Real trading and automatic promotion are forbidden')
    if set(policy['horizons']) != set(SUPPORTED_HORIZONS):
        raise ValueError('Only the agreed short horizons are supported')
    return policy


def _validated_forecast(payload: dict, policy: dict, now: datetime) -> None:
    if set(payload) != {'schema','kind','origin_session','horizon_sessions','generated_utc','predictions'}:
        raise ValueError('Forecast schema mismatch')
    if payload['schema'] != SCHEMA or payload['kind'] != 'FORECAST':
        raise ValueError('Wrong forecast kind/schema')
    origin = _day(payload['origin_session'])
    if origin.isoformat() < MIN_ORIGIN or origin >= now.date():
        raise ValueError('Retrospective/unfinished-session forecast prohibited')
    if payload['horizon_sessions'] not in SUPPORTED_HORIZONS or type(payload['horizon_sessions']) is not int:
        raise ValueError('Unsupported horizon')
    when = utc(payload['generated_utc'])
    if when > now or when.date() <= origin:
        raise ValueError('Forecast must be written after closed origin session but not in the future')
    rows = payload['predictions']
    if not isinstance(rows,list) or len(rows) != len(policy['active_models']):
        raise ValueError('Every active model must report on identical sessions')
    ids = [r.get('model_id') for r in rows]
    if ids != sorted(policy['active_models']):
        raise ValueError('Predictions must include exactly all active models, sorted')
    for r in rows:
        if set(r) != {'model_id','probability_up','action','model_snapshot_sha256'}:
            raise ValueError('Prediction schema mismatch')
        p = r['probability_up']
        if type(p) not in (int,float) or not math.isfinite(p) or not (0 <= p <= 1):
            raise ValueError('Invalid forecast probability')
        if r['action'] not in ('LONG','CASH'):
            raise ValueError('This research system is long/cash only')
        if not _valid_hash(r['model_snapshot_sha256']):
            raise ValueError('Every model requires a pinned snapshot hash')


def _valid_hash(h: str) -> bool:
    return isinstance(h,str) and len(h)==64 and all(c in '0123456789abcdef' for c in h)


def _validated_settlement(payload: dict, forecast: dict, forecast_hash: str, now: datetime) -> None:
    expected = {'schema','kind','origin_session','horizon_sessions','observed_utc','sessions',
                'entry_open','exit_open','dividends_per_share','cost_bps_per_side',
                'market_input_sha256','forecast_sha256'}
    if set(payload) != expected or payload.get('schema') != SCHEMA or payload.get('kind') != 'SETTLEMENT':
        raise ValueError('Settlement schema mismatch')
    if (payload['origin_session'] != forecast['origin_session'] or
        payload['horizon_sessions'] != forecast['horizon_sessions'] or
        payload['forecast_sha256'] != forecast_hash):
        raise ValueError('Settlement must match immutable forecast')
    s = payload['sessions']; h = forecast['horizon_sessions']
    if not isinstance(s,list) or len(s) != h+2 or s[0] != forecast['origin_session']:
        raise ValueError('Require origin + next open + exit open on an explicit full trading-session calendar')
    sessions = [_day(v) for v in s]
    if any(x >= y for x,y in zip(sessions,sessions[1:])):
        raise ValueError('Trading sessions must be strictly increasing')
    observed = utc(payload['observed_utc']); forecast_time = utc(forecast['generated_utc'])
    if observed > now or observed <= forecast_time or observed.date() <= sessions[-1]:
        raise ValueError('Outcome is not yet mature or violates observation chronology')
    for field in ('entry_open','exit_open','dividends_per_share','cost_bps_per_side'):
        x = payload[field]
        if type(x) not in (int,float) or not math.isfinite(x):
            raise ValueError(f'Invalid market observation: {field}')
    if payload['entry_open'] <= 0 or payload['exit_open'] <= 0 or payload['dividends_per_share'] < 0:
        raise ValueError('Invalid executable price or dividend')
    if not 0 <= payload['cost_bps_per_side'] <= 100:
        raise ValueError('Fee+slippage proxy outside declared research bounds')
    if not _valid_hash(payload['market_input_sha256']):
        raise ValueError('Missing full SHA-256 reference for forward market source')


def _event_path(directory: Path, kind: str, origin: str, horizon: int) -> Path:
    return directory/kind/f'{origin}_h{horizon}.json'


def _read_sealed(path: Path) -> tuple[dict,str]:
    raw = path.read_bytes(); obj = json.loads(raw)
    h = obj.pop('record_sha256',None)
    if not _valid_hash(h) or digest(canonical(obj)) != h or canonical({**obj,'record_sha256':h}) != raw:
        raise ValueError(f'Altered/noncanonical evidence: {path}')
    return obj,h


def _seal(path:Path, obj:dict) -> dict:
    raw_payload = canonical(obj); h = digest(raw_payload)
    sealed = canonical({**obj,'record_sha256':h})
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_bytes() != sealed:
            raise FileExistsError('Immutable event exists with DIFFERENT content')
        return {'status':'ALREADY_RECORDED','record_sha256':h,'path':str(path)}
    with path.open('xb') as f:
        f.write(sealed); f.flush(); os.fsync(f.fileno())
    return {'status':'APPENDED_IMMUTABLE_RESEARCH_EVENT','record_sha256':h,'path':str(path)}


def register_forecast(journal:Path, data:dict, policy:dict, *,now:datetime|None=None)->dict:
    now=now or datetime.now(timezone.utc)
    _validated_forecast(data,policy,now)
    if (now-utc(data['generated_utc'])).total_seconds()>300:
        raise ValueError('Retroactive forecast registration forbidden; local clock evidence must be fresh')
    # Sessions must be appended in increasing order separately for each horizon.
    root=journal/'forecasts'
    for old in root.glob(f'*_h{data["horizon_sessions"]}.json'):
        obj,_=_read_sealed(old)
        if obj['origin_session'] > data['origin_session']:
            raise ValueError('Retrospective/backfilled forecast after a newer one')
    return _seal(_event_path(journal,'forecasts',data['origin_session'],data['horizon_sessions']),data)


def register_settlement(journal:Path, data:dict, *,now:datetime|None=None)->dict:
    now=now or datetime.now(timezone.utc)
    fpath=_event_path(journal,'forecasts',data['origin_session'],data['horizon_sessions'])
    forecast,fhash=_read_sealed(fpath)
    _validated_settlement(data,forecast,fhash,now)
    if (now-utc(data['observed_utc'])).total_seconds()>300:
        raise ValueError('Settlement record is stale; use current observation time')
    return _seal(_event_path(journal,'settlements',data['origin_session'],data['horizon_sessions']),data)


def _raw_score(prob:float, action:str, label:int, market_return:float, executed_long_return:float)->float:
    strategy_return = executed_long_return if action == 'LONG' else 0.0
    brier_skill = 0.25 - (prob-label)**2  # Common, non-manipulable 50% reference
    return (0.50*math.tanh((strategy_return-market_return)/0.02)
            +0.30*brier_skill +0.20*math.tanh(strategy_return/0.02))


def _bounded_weights(scores:dict[str,float],policy:dict)->dict[str,float]:
    models=sorted(scores)
    temperature=policy['temperature']
    maximum=max(scores.values())
    masses={m:math.exp((scores[m]-maximum)/temperature) for m in models}
    total=sum(masses.values())
    raw={m:masses[m]/total for m in models}
    lo,hi=policy['minimum_weight'],policy['maximum_weight']
    # Proportional projection onto capped simplex: monotonically preserves priority.
    left,right=0.,1.
    while sum(min(hi,max(lo,right*raw[m])) for m in models)<1:
        right*=2
    for _ in range(85):
        mid=(left+right)/2
        if sum(min(hi,max(lo,mid*raw[m])) for m in models)<1:left=mid
        else:right=mid
    weights={m:min(hi,max(lo,right*raw[m])) for m in models}
    # Round in display only; internal weights remain floating point.
    return weights


def rank(journal:Path,policy:dict,*,horizon:int,asof_utc:str)->dict:
    asof=utc(asof_utc)
    if horizon not in SUPPORTED_HORIZONS:raise ValueError('Wrong horizon')
    forecasts={}
    for fp in (journal/'forecasts').glob(f'*_h{horizon}.json'):
        f,h=_read_sealed(fp)
        if f['horizon_sessions']!=horizon or fp != _event_path(journal,'forecasts',f['origin_session'],horizon):
            raise ValueError('Misfiled forecast')
        _validated_forecast(f,policy,max(asof, utc(f['generated_utc'])))
        forecasts[f['origin_session']]=(f,h)
    rows=[]
    for sp in (journal/'settlements').glob(f'*_h{horizon}.json'):
        s,_=_read_sealed(sp)
        if sp!=_event_path(journal,'settlements',s['origin_session'],horizon):
            raise ValueError('Misfiled settlement')
        f,h=forecasts[s['origin_session']]
        _validated_settlement(s,f,h,max(asof,utc(s['observed_utc'])))
        if utc(s['observed_utc'])>asof or utc(f['generated_utc'])>asof:continue
        # Chronology and common comparison scope are established before scoring.
        fee=s['cost_bps_per_side']/10000
        market_return=(s['exit_open']+s['dividends_per_share'])/s['entry_open']-1
        executed=(s['exit_open']*(1-fee)+s['dividends_per_share'])/(s['entry_open']*(1+fee))-1
        label=int(executed>0)
        record={r['model_id']:_raw_score(r['probability_up'],r['action'],label,market_return,executed)
                for r in f['predictions']}
        rows.append((s['origin_session'], record))
    rows.sort(key=lambda x:x[0])
    window=rows[-policy['recent_window_sessions']:]
    n=len(window)
    models=sorted(policy['active_models'])
    if n<policy['minimum_common_matured_sessions']:
        weights={m:1/len(models) for m in models}
        scores={m:None for m in models}
        state='INSUFFICIENT_COMMON_MATURED_FORWARD_EVIDENCE'
    else:
        decay=policy['decay_per_session']
        powers=[decay**(n-1-i) for i in range(n)]
        den=sum(powers)
        scores={m:sum(p*v[m] for p,(_,v) in zip(powers,window))/den for m in models}
        weights=_bounded_weights(scores,policy)
        state='SHADOW_RESEARCH_WEIGHTS_NOT_CHAMPION'
    return {'schema':SCHEMA,'status':state,'horizon_sessions':horizon,'asof_utc':asof.isoformat(),
       'common_matured_sessions':len(rows),'used_recent_sessions':n,
       'scores':scores,'weights':weights,
       'ranked_models':sorted(models,key=lambda m:(-(scores[m] if scores[m] is not None else 0),m)),
       'broker_orders_enabled':False,'auto_promotion_enabled':False,'holdout_2025_2026_scored':False,
       'warning':'Locally attested market outcomes; NOT proof of edge or externally verified timestamps.'}


def route(journal:Path,policy:dict,*,origin:str,horizon:int,asof_utc:str)->dict:
    f,_=_read_sealed(_event_path(journal,'forecasts',origin,horizon))
    asof=utc(asof_utc)
    if utc(f['generated_utc'])>asof:raise ValueError('Cannot use a forecast before publication')
    r=rank(journal,policy,horizon=horizon,asof_utc=f['generated_utc'])
    # Only earlier-origin outcomes are eligible when calculating weights.
    # An origin forecast cannot earn rewards from its own outcome.
    long_models=[v['model_id'] for v in f['predictions'] if v['action']=='LONG']
    weight_long=sum(r['weights'][m] for m in long_models)
    eligible=len(long_models)>=policy['minimum_long_votes'] and weight_long>=policy['consensus_weight_threshold']
    result={**r,'origin_session':origin,'long_vote_count':len(long_models),'long_vote_weight':weight_long,
            'research_signal':'RESEARCH_CONSENSUS_LONG' if eligible else 'RESEARCH_STAY_CASH',
            'execution':'NO_ORDERS_PAPER_RESEARCH_ONLY'}
    return result


def main()->None:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--policy',type=Path,default=Path('configs/reward_protocol_v1.yml'))
    ap.add_argument('--journal',type=Path,default=Path('reports/g3_5/reward_journal'))
    sub=ap.add_subparsers(dest='action',required=True)
    for name in ('forecast','settle'):
        x=sub.add_parser(name); x.add_argument('--file',type=Path,required=True)
    r=sub.add_parser('rank');r.add_argument('--horizon',type=int,required=True);r.add_argument('--asof-utc',required=True)
    s=sub.add_parser('route');s.add_argument('--origin',required=True);s.add_argument('--horizon',type=int,required=True);s.add_argument('--asof-utc',required=True)
    args=ap.parse_args();policy=load_policy(args.policy)
    if args.action in ('forecast','settle'):
        obj=json.loads(args.file.read_text())
        result=register_forecast(args.journal,obj,policy) if args.action=='forecast' else register_settlement(args.journal,obj)
    elif args.action=='rank':result=rank(args.journal,policy,horizon=args.horizon,asof_utc=args.asof_utc)
    else:result=route(args.journal,policy,origin=args.origin,horizon=args.horizon,asof_utc=args.asof_utc)
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))

if __name__=='__main__':main()
