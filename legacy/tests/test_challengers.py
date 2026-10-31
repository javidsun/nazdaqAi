"""F4 adversarial tests: matching baseline, non-scoring holdout, no fabricated market claims."""
from __future__ import annotations

import csv
import json
import shutil

import numpy as np
import pandas as pd
import pytest
import yaml

from nasdaq_ai.challengers import (ROOT, BASELINE_IDS, MODEL_IDS, read_config,
                                   fit_model, run)
from nasdaq_ai.features import sha256

F2 = ROOT/'data/f2_synthetic_results'
F3 = ROOT/'data/f3_synthetic_results'


@pytest.mark.parametrize('h', [1, 3, 5])
def test_safe_holdout_maturity_boundary_and_matched_f3(h, tmp_path):
    result = run(F2, F3, tmp_path/'f4')
    group = result['comparison'][f'h{h}']
    preds = pd.read_csv(tmp_path/'f4'/f'f4_dev_predictions_h{h}.csv')
    frame = pd.read_csv(F2/f'training_h{h}.csv')
    assert group['holdout_rows_unopened'] > 0
    assert group['safe_dev_test_rows'] == len(preds)
    assert group['excluded_dev_rows_whose_labels_mature_in_holdout'] >= 1
    assert preds['date'].nunique() == len(preds)
    assert (preds['target_end_session'] < group['first_holdout_session']).all()
    assert not preds['date'].isin(frame['date'].tail(group['holdout_rows_unopened'])).any()
    for model in MODEL_IDS:
        assert preds[model].between(0, 1).all()
    assert group['promoted_model'] is None


def test_full_run_is_deterministic(tmp_path):
    one = run(F2,F3,tmp_path/'one')
    two = run(F2,F3,tmp_path/'two')
    assert one['prediction_sha256']==two['prediction_sha256']
    assert one['comparison']==two['comparison']
    assert one['holdout_scored'] is False
    assert one['profitability_verified'] is False
    assert one['training_with_verified_market_data'] is False
    assert one['model_selection_allowed'] is False


def test_challenger_single_class_fallback():
    for model in MODEL_IDS:
        a,s = fit_model(model, {},np.zeros((10,7)),np.ones(10,dtype=int),np.zeros((3,7)))
        assert s == 'SINGLE_CLASS_PRIOR_FALLBACK'
        assert np.allclose(a, 11/12)


def test_reject_tampered_f3_predictions(tmp_path):
    shutil.copytree(F3,tmp_path/'f3')
    p=tmp_path/'f3'/'f3_dev_predictions_h1.csv'
    p.write_text(p.read_text()+'\n')
    with pytest.raises(ValueError, match='checksum mismatch'):
        run(F2,tmp_path/'f3',tmp_path/'out')


def test_reject_tampered_f3_report(tmp_path):
    shutil.copytree(F3,tmp_path/'f3')
    p=tmp_path/'f3'/'f3_report.json'
    d=json.loads(p.read_text())
    d['config_sha256']='0'*64
    p.write_text(json.dumps(d))
    with pytest.raises(ValueError, match='provenance mismatch'):
        run(F2,tmp_path/'f3',tmp_path/'out')


def test_reject_silent_feature_addition(tmp_path):
    shutil.copytree(F2,tmp_path/'f2')
    file=tmp_path/'f2'/'training_h1.csv'
    df=pd.read_csv(file)
    df['future_leak_feature']=df['future_return_1d']
    df.to_csv(file,index=False)
    with pytest.raises(ValueError, match='Unexpected F2 columns'):
        run(tmp_path/'f2',F3,tmp_path/'out')


def test_reject_unsafe_live_switch(tmp_path):
    cfg=read_config()
    cfg['reporting']['production_promotion_enabled']=True
    path=tmp_path/'bad.yml';path.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError, match='promotion forbidden'):
        run(F2,F3,tmp_path/'out',config_path=path)


def test_holdout_label_mutation_does_not_change_challenger_predictions(tmp_path):
    original = run(F2,F3,tmp_path/'original')
    fake=tmp_path/'f2';shutil.copytree(F2,fake)
    # Rewrite ONLY the locked label and its return with csv.DictWriter. Never
    # alter any feature cells or development labels, even through rounding.
    for h in [1,3,5]:
        input_path=fake/f'training_h{h}.csv'
        with input_path.open(newline='') as f:
            reader=csv.DictReader(f)
            fieldnames=reader.fieldnames
            data=list(reader)
        dev=len(data)-original['comparison'][f'h{h}']['holdout_rows_unopened']
        for record in data[dev:]:
            record[f'target_up_{h}d']='0' if record[f'target_up_{h}d']=='1' else '1'
            record[f'future_return_{h}d']='0.01' if record[f'target_up_{h}d']=='1' else '-0.01'
        with input_path.open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fieldnames);w.writeheader();w.writerows(data)
    # F3 provenance intentionally pins training hashes; rederive F3 on changed
    # data rather than bypassing the checksum check.
    from nasdaq_ai.baselines import run as run_f3
    derived_f3=tmp_path/'fresh_f3'
    run_f3(fake,derived_f3)
    mutated=run(fake,derived_f3,tmp_path/'mutated')
    assert original['prediction_sha256']==mutated['prediction_sha256']
    assert original['comparison']==mutated['comparison']


def test_predicted_probs_do_not_consume_targets_on_test_rows(tmp_path):
    base = run(F2,F3,tmp_path/'base')
    # Different labels ONLY for scored development rows necessitate regenerating
    # F3 (their output target changes), but F4 challenger probabilities should
    # depend exclusively on train labels, never a test row's target.
    copy=tmp_path/'copy';shutil.copytree(F2,copy)
    for h in (1,3,5):
        p=copy/f'training_h{h}.csv'
        with p.open(newline='') as f:
            reader=csv.DictReader(f);keys=reader.fieldnames; rows=list(reader)
        # Last scored fold is at end; rewrite its outcome only. It won't be in
        # the training set for another fold if it is in the final test batch.
        scored=pd.read_csv(tmp_path/'base'/f'f4_dev_predictions_h{h}.csv')
        last_fold=scored['fold'].max()
        mutate=set(scored.loc[scored.fold==last_fold,'date'])
        for row in rows:
            if row['date'] in mutate:
                row[f'target_up_{h}d']='0' if row[f'target_up_{h}d']=='1' else '1'
                row[f'future_return_{h}d']='0.01' if row[f'target_up_{h}d']=='1' else '-0.01'
        with p.open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
    from nasdaq_ai.baselines import run as run_f3
    new_f3=tmp_path/'new_f3';run_f3(copy,new_f3)
    changed=run(copy,new_f3,tmp_path/'changed')
    for h in (1,3,5):
        a=pd.read_csv(tmp_path/'base'/f'f4_dev_predictions_h{h}.csv')
        b=pd.read_csv(tmp_path/'changed'/f'f4_dev_predictions_h{h}.csv')
        assert np.allclose(a[list(MODEL_IDS)].to_numpy(), b[list(MODEL_IDS)].to_numpy())
