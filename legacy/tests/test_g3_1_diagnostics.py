"""Leakage, provenance and reproducibility gates for G3.1 development-only tests."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from nasdaq_ai.g3_1_diagnostics import (
    METHODS, MODELS, _digest, exploratory_paired_bootstrap_losses,
    load_source_predictions, metrics, prequential_predict, run,
)
ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'reports/g3/run_20261017T212507_8119'
REPORT=json.loads((DIR/'python_real_e2e.json').read_text())

def test_real_input_artifacts_match_original_run_hashes():
    for h in (1,3,5):
        d=load_source_predictions(DIR,h,REPORT)
        assert len(d)>1200
        assert d.date.max() < '2025-01-01'
        assert d.target_end_session.max() < '2025-01-01'

def test_all_experiment_methods_use_only_mature_prior_folds():
    d=load_source_predictions(DIR,5,REPORT)
    for model in MODELS:
        for method in METHODS:
            out=prequential_predict(d,model,method)
            assert out.fold_year.min()==2021
            assert out.fold_year.max()==2024
            assert (out.last_observed_calibration_maturity < out.fold_year.astype(str)+'-01-01').all()
            assert out.probability.between(0,1).all()
            assert np.isfinite(out.probability).all()

def test_no_future_labels_can_affect_prior_year_prediction():
    d=load_source_predictions(DIR,3,REPORT)
    orig=prequential_predict(d,'logistic','platt_past_oof_logit_C1')
    tampered=d.copy()
    tampered.loc[tampered.fold_year==2024,'target']=1-tampered.loc[tampered.fold_year==2024,'target']
    alternate=prequential_predict(tampered,'logistic','platt_past_oof_logit_C1')
    assert np.array_equal(orig.loc[orig.fold_year==2024,'probability'].to_numpy(),
                          alternate.loc[alternate.fold_year==2024,'probability'].to_numpy())

def test_actual_digest_tampering_fails_closed(tmp_path):
    src=DIR/'predictions_h1.csv'
    new=tmp_path/src.name
    new.write_bytes(src.read_bytes()+b'\n')
    with pytest.raises(ValueError,match='digest mismatch'):
        load_source_predictions(tmp_path,1,REPORT)

def test_holdout_injected_row_is_rejected(tmp_path):
    src=DIR/'predictions_h1.csv'
    d=pd.read_csv(src)
    d.loc[len(d)]={**d.iloc[-1].to_dict(),'date':'2025-01-02',
                   'fold_year':2025,'target_end_session':'2025-01-03'}
    d.to_csv(tmp_path/src.name,index=False)
    report=dict(REPORT)
    report['artifact_sha256']={src.name:_digest(tmp_path/src.name)}
    with pytest.raises(ValueError,match='Holdout'):
        load_source_predictions(tmp_path,1,report)

def test_metrics_reject_invalid_data():
    with pytest.raises(ValueError,match='Invalid'):
        metrics([0,1],[0.5,float('nan')])

def test_block_bootstrap_is_deterministic():
    y=np.tile([0,1],130)
    a=np.full(len(y),0.55)
    b=np.full(len(y),0.5)
    x=exploratory_paired_bootstrap_losses(y,a,b,resamples=100,seed=19)
    z=exploratory_paired_bootstrap_losses(y,a,b,resamples=100,seed=19)
    assert x==z
    assert x['confidence_not_adjusted_for_36_tests'] is True

def test_end_to_end_g3_1_prequential_research_outputs(tmp_path):
    obj=run(DIR,tmp_path,ROOT/'configs/g3_1_protocol.yml')
    assert obj['holdout_2025_plus_loaded'] is False
    assert obj['economic_backtest_replayed'] is False
    assert obj['champion_selected'] is False
    assert obj['continuous_learning_allowed'] is False
    assert len(obj['horizons'])==3
    assert _digest(tmp_path/'prequential_predictions_dev_2021_2024.csv')==obj['prediction_artifact_sha256']
    for h in obj['horizons'].values():
        assert len(h['models'])==3
        for z in h['models'].values():
            assert len(z['methods'])==5
            assert len(z['methods']['raw']['yearly'])==4

def test_preregistered_protocol_change_is_rejected(tmp_path):
    bad=(ROOT/'configs/g3_1_protocol.yml').read_text().replace('logistic, xgboost, lightgbm','lightgbm, xgboost, logistic')
    proto=tmp_path/'bad.yml';proto.write_text(bad)
    with pytest.raises(ValueError,match='Preregistration'):
        run(DIR,tmp_path/'out',proto)
