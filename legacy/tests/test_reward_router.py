"""Deterministic fixture tests: NOT market returns or real forward observations."""
import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import pytest
import yaml

from nasdaq_ai.reward_router import (SCHEMA, canonical, digest, load_policy,
      register_forecast, register_settlement, rank, route)

UTC=timezone.utc

@pytest.fixture
def policy(tmp_path):
    src=Path(__file__).resolve().parents[1]/'configs/reward_protocol_v1.yml'
    obj=yaml.safe_load(src.read_text())
    obj['minimum_common_matured_sessions']=2
    obj['recent_window_sessions']=15
    dst=tmp_path/'protocol.yml';dst.write_text(yaml.safe_dump(obj))
    return load_policy(dst)


def forecast(day, n, horizon=1):
    gen=datetime(2027,2,3,tzinfo=UTC)+timedelta(days=n*8)
    return {'schema':SCHEMA,'kind':'FORECAST','origin_session':day,
         'horizon_sessions':horizon,'generated_utc':gen.isoformat(),
         'predictions':[
           {'model_id':'lightgbm','probability_up':0.2,'action':'CASH','model_snapshot_sha256':'a'*64},
           {'model_id':'logistic','probability_up':0.9,'action':'LONG','model_snapshot_sha256':'b'*64},
           {'model_id':'xgboost','probability_up':0.75,'action':'LONG','model_snapshot_sha256':'c'*64}]}


def settlement(f, observed, entry, exit, n, horizon=1):
    start=datetime(2027,2,1,tzinfo=UTC)+timedelta(days=8*n)
    # synthetic ordered sessions (not a real exchange schedule)
    sessions=[(start+timedelta(days=j)).date().isoformat() for j in range(horizon+2)]
    sessions[0]=f['origin_session']
    return {'schema':SCHEMA,'kind':'SETTLEMENT','origin_session':f['origin_session'],
      'horizon_sessions':horizon,'observed_utc':observed.isoformat(),
      'sessions':sessions,'entry_open':entry,'exit_open':exit,'dividends_per_share':0.0,
      'cost_bps_per_side':3,'market_input_sha256':'d'*64,
      'forecast_sha256':digest(canonical(f))}


def populate(tmp_path,policy, outcomes=(True,True,False), horizon=1):
    journal=tmp_path/'journal'
    for n,up in enumerate(outcomes):
        origin=(datetime(2027,2,1,tzinfo=UTC)+timedelta(days=n*8)).date().isoformat()
        f=forecast(origin,n,horizon)
        now=datetime.fromisoformat(f['generated_utc'])
        register_forecast(journal,f,policy,now=now)
        obs=datetime(2027,2,6,tzinfo=UTC)+timedelta(days=n*8)
        s=settlement(f,obs,100,102 if up else 98,n,horizon)
        register_settlement(journal,s,now=obs)
    return journal


def test_reward_and_punishment_prioritize_success(tmp_path,policy):
    j=populate(tmp_path,policy,(True,True,True,True),1)
    r=rank(j,policy,horizon=1,asof_utc='2027-04-01T00:00:00+00:00')
    assert r['common_matured_sessions']==4
    assert r['weights']['logistic']>r['weights']['lightgbm']
    assert r['weights']['xgboost']>r['weights']['lightgbm']
    assert sum(r['weights'].values())==pytest.approx(1)
    assert all(.1<=w<=.55 for w in r['weights'].values())
    assert r['auto_promotion_enabled'] is False


def test_negative_performance_penalizes_bad_long(tmp_path,policy):
    j=populate(tmp_path,policy,(False,False,False),1)
    r=rank(j,policy,horizon=1,asof_utc='2027-04-01T00:00:00+00:00')
    assert r['weights']['lightgbm']>r['weights']['logistic']


def test_cold_start_is_equal_and_not_champion(tmp_path,policy):
    j=populate(tmp_path,policy,(True,),1)
    r=rank(j,policy,horizon=1,asof_utc='2027-04-01T00:00:00+00:00')
    assert r['status']=='INSUFFICIENT_COMMON_MATURED_FORWARD_EVIDENCE'
    assert list(r['weights'].values())==pytest.approx([1/3]*3)


def test_forecast_cannot_be_retroactively_registered(tmp_path,policy):
    f=forecast('2027-02-01',0)
    with pytest.raises(ValueError,match='Retroactive'):
        register_forecast(tmp_path,f,policy,now=datetime(2027,2,4,tzinfo=UTC))


def test_no_reward_until_matured(tmp_path,policy):
    f=forecast('2027-02-01',0)
    register_forecast(tmp_path,f,policy,now=datetime.fromisoformat(f['generated_utc']))
    r=rank(tmp_path,policy,horizon=1,asof_utc='2027-02-04T00:00:00+00:00')
    assert r['common_matured_sessions']==0
    s=settlement(f,datetime(2027,2,3,tzinfo=UTC),100,101,0)
    with pytest.raises(ValueError,match='not yet mature|chronology'):
        register_settlement(tmp_path,s,now=datetime(2027,2,3,tzinfo=UTC))


def test_wrong_source_or_forecast_receipt_rejected(tmp_path,policy):
    f=forecast('2027-02-01',0)
    register_forecast(tmp_path,f,policy,now=datetime.fromisoformat(f['generated_utc']))
    obs=datetime(2027,2,6,tzinfo=UTC)
    s=settlement(f,obs,100,102,0)
    s['forecast_sha256']='a'*64
    with pytest.raises(ValueError,match='immutable forecast'):
        register_settlement(tmp_path,s,now=obs)
    s['forecast_sha256']=digest(canonical(f));s['market_input_sha256']='bad'
    with pytest.raises(ValueError,match='SHA-256'):
        register_settlement(tmp_path,s,now=obs)


def test_tampered_record_fails_closed(tmp_path,policy):
    j=populate(tmp_path,policy,(True,True),1)
    p=next((j/'settlements').glob('*.json'))
    obj=json.loads(p.read_text());obj['exit_open']=999
    p.write_text(json.dumps(obj))
    with pytest.raises(ValueError,match='Altered'):
        rank(j,policy,horizon=1,asof_utc='2027-04-01T00:00:00+00:00')


def test_missing_model_fails_closed(tmp_path,policy):
    f=forecast('2027-02-01',0);f['predictions'].pop()
    with pytest.raises(ValueError,match='Every active model'):
        register_forecast(tmp_path,f,policy,now=datetime(2027,2,3,tzinfo=UTC))


def test_duplicate_immutable_not_overwritten(tmp_path,policy):
    f=forecast('2027-02-01',0)
    now=datetime.fromisoformat(f['generated_utc'])
    assert register_forecast(tmp_path,f,policy,now=now)['status'].startswith('APPENDED')
    assert register_forecast(tmp_path,f,policy,now=now)['status']=='ALREADY_RECORDED'
    f['predictions'][1]['probability_up']=0.1
    with pytest.raises(FileExistsError):register_forecast(tmp_path,f,policy,now=now)


def test_horizon_isolated(tmp_path,policy):
    j=populate(tmp_path,policy,(True,True,True),horizon=1)
    r=rank(j,policy,horizon=3,asof_utc='2027-04-01T00:00:00+00:00')
    assert r['common_matured_sessions']==0


def test_asof_ignores_unobserved_settlement(tmp_path,policy):
    j=populate(tmp_path,policy,(True,True,True),1)
    r=rank(j,policy,horizon=1,asof_utc='2027-02-13T00:00:00+00:00')
    assert r['common_matured_sessions']==1
    assert r['status']=='INSUFFICIENT_COMMON_MATURED_FORWARD_EVIDENCE'


def test_score_capped_when_one_model_dominates(tmp_path,policy):
    j=populate(tmp_path,policy,(False,)*9,1)
    r=rank(j,policy,horizon=1,asof_utc='2027-08-01T00:00:00+00:00')
    assert r['weights']['lightgbm']<=.55+1e-12
    assert sum(r['weights'].values())==pytest.approx(1)


def test_bad_policy_rejects_broker_or_auto_promotion(tmp_path,policy):
    cfg=Path(tmp_path/'protocol.yml');obj=yaml.safe_load(cfg.read_text())
    obj['broker_orders_enabled']=True;cfg.write_text(yaml.safe_dump(obj))
    with pytest.raises(ValueError,match='forbidden'):load_policy(cfg)


def test_route_research_only(tmp_path,policy):
    j=populate(tmp_path,policy,(True,True,True),1)
    origin='2027-03-01';f=forecast(origin,4,1)
    now=datetime.fromisoformat(f['generated_utc'])
    register_forecast(j,f,policy,now=now)
    routed=route(j,policy,origin=origin,horizon=1,asof_utc=now.isoformat())
    assert routed['execution']=='NO_ORDERS_PAPER_RESEARCH_ONLY'
    assert routed['research_signal'] in {'RESEARCH_CONSENSUS_LONG','RESEARCH_STAY_CASH'}
    assert routed['common_matured_sessions']==3
