"""G3.2 preservation and leak-safe economic/protocol/feature tests."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
import yaml
from nasdaq_ai.g3_2_economics import recover_dev_bars, execute, load_evidence
from nasdaq_ai.g3_2_ablation import train_oof,validate_spec,subsets,run
from nasdaq_ai.real_research import FEATURES
from nasdaq_ai.dual_source_backtest import simulate

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'reports/g3/run_20261017T212507_8119'
EVAL=ROOT/'reports/g3/g3_evaluation.json'
PROTOCOL=ROOT/'configs/g3_2_protocol.yml'


def test_prespecified_feature_sets_and_holdout_lock():
    spec=yaml.safe_load(PROTOCOL.read_text())
    validate_spec(spec)
    s=subsets()
    assert len(s)==8 and len(s['full'])==7
    assert all(len(s[k])==6 for k in s if k!='full')
    spec['holdout_first_session']='2026-01-01'
    with pytest.raises(ValueError,match='preregistration'):
        validate_spec(spec)


def test_stored_evidence_sha_and_no_holdout():
    original,preds=load_evidence(RUN)
    assert original['holdout_2025_2026_scored'] is False
    assert all(p.date.max()<'2025-01-01' for p in preds.values())


def test_original_ledgers_reconstruct_full_g3_economic_parity():
    original,_=load_evidence(RUN)
    g3=json.loads(EVAL.read_text())
    prices,audit=recover_dev_bars(RUN,original,g3)
    assert prices.index.max()<'2025-01-01'
    assert len(prices)==1258
    assert audit['source_csv_bytes_loaded'] is False
    assert audit['inferred_dividend_proxy_from_prior_buyhold_2023_12_18_per_share']==pytest.approx(.8080177981562,abs=1e-5)
    for h in (1,3,5):
        p=pd.read_csv(RUN/f'predictions_h{h}.csv')
        for m in ('always_up','unconditional','logistic','xgboost','lightgbm'):
            z=simulate(prices,p,m,h)
            expected=original['results'][f'h{h}']['models'][m]['backtest']
            assert z['capital_end']==pytest.approx(expected['capital_end'],abs=1e-5)
            assert z['round_trips']==expected['round_trips']


def test_sha_tampering_rejected(tmp_path):
    original,_=load_evidence(RUN)
    copy=tmp_path/'source';copy.mkdir()
    (copy/'python_real_e2e.json').write_text(json.dumps(original))
    f='equity_h1_always_up.csv'
    (copy/f).write_bytes((RUN/f).read_bytes()+b'\n# tampered')
    with pytest.raises(ValueError,match='SHA-256'):
        load_evidence(copy)


def test_missing_pinned_sources_fail_closed(tmp_path):
    with pytest.raises(FileNotFoundError):
        run(tmp_path/'missing1.csv',tmp_path/'missing2.csv',PROTOCOL,tmp_path/'out')
    assert not (tmp_path/'out'/'g3_2_ablation.json').exists()


def test_matured_labels_and_feature_ablation_train_oof_stubs():
    idx=pd.bdate_range('2015-01-01','2024-12-31').strftime('%Y-%m-%d')
    x=pd.DataFrame(index=idx)
    for j,name in enumerate(FEATURES):
        x[name]=np.sin(np.arange(len(idx))/20+j)
    x['target_up_1d']=(np.arange(len(idx))%3==0).astype(int)
    x['target_end_session_1d']=pd.Series(idx,index=idx).shift(-2)
    x=x.dropna()
    calls=[]
    def fake_model(train,test,kind,*,features):
        assert len(features)==6
        assert train.maturity.max()<test.index.min()
        calls.append((str(train.maturity.max()),str(test.index.min())))
        return np.full(len(test),.52)
    p,folds=train_oof(x,1,'logistic',subsets()['drop_volume_ratio5'],predict=fake_model)
    assert len(folds)==5 and len(calls)==5
    assert len(p)>1200
    assert p.date.max()<'2025-01-01' and p.target_end_session.max()<'2025-01-01'


def test_cost_stress_precomputed_output_no_holdout_or_model_promotion():
    path=ROOT/'reports/g3_2/economic_stress/g3_2_cost_stress.json'
    assert path.is_file()
    r=json.loads(path.read_text())
    assert r['holdout_2025_plus_loaded'] is False
    assert r['vendor_original_source_bytes_loaded'] is False
    assert r['feature_ablation_trained'] is False
    assert r['model_promoted'] is False
    for h in (1,3,5):
        case=r['horizons'][f'h{h}']
        assert len(case)==3
        for kind in ('logistic','xgboost','lightgbm'):
            low=case['frozen_1_fee_2_slip']['models'][kind]
            high=case['stress_5_fee_10_slip']['models'][kind]
            assert high['end_capital_usd']<low['end_capital_usd']
            assert high['bootstrap_superiority_indicated'] is False


def test_economic_changed_signal_results_2021_2024_are_real_dev_replay():
    f=ROOT/'reports/g3_2/economic_stress/g3_2_g3_1_changed_signal_economics.json'
    r=json.loads(f.read_text())
    assert r['run_count']==90 and len(r['models'])==45
    assert r['holdout_scored'] is False and r['promoted_model'] is None
    assert r['input_prices_vendor_verified_in_this_run'] is False
    assert all(not v['cost_cases']['frozen_1_fee_2_slip']['bootstrap_lower_positive']
               for v in r['models'].values())

def test_actual_logistic_fit_uses_provided_feature_subset_only():
    from nasdaq_ai.real_research import model_probabilities
    rng=np.random.default_rng(42)
    n=1500
    x=pd.DataFrame({v:rng.normal(size=n) for v in FEATURES})
    x['target']=(x.return_1d>0).astype(int)
    y=x.iloc[1000:].copy();z=x.iloc[:1000].copy()
    p=model_probabilities(z,y,'logistic',features=subsets()['drop_volume_ratio5'])
    assert p.shape==(500,)
    assert np.isfinite(p).all() and ((0<p)&(p<1)).all()
    assert np.max(np.abs(p-model_probabilities(z,y,'logistic'))) < .5

def test_v1_2_full_release_chain_and_parent_archive():
    import importlib.util
    path=ROOT/'scripts/verify_master_v1_2_release_chain.py'
    sp=importlib.util.spec_from_file_location('verify_master_v12',path)
    md=importlib.util.module_from_spec(sp)
    sp.loader.exec_module(md)
    summary=md.check()
    assert summary['status']=='PASS'
    assert summary['parent_master_v1_1_unchanged'] is True
    assert summary['g3_original_result_CSV_sha_verified']==40
    assert summary['g3_2_source_feature_ablation_scenarios_pending']==0
