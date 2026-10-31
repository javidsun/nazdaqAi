"""F3 tests: time-aware splits, anti-leakage, baseline metrics, provenance."""
from __future__ import annotations
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from nasdaq_ai.baselines import (
    ROOT, DEFAULT_CONFIG, chronological_folds, logistic_probabilities,
    read_training_frame, read_config, reliability_bins, run, score_probabilities,
    smoothed_prior,
)
from nasdaq_ai.features import load_catalog

F2 = ROOT/'data/f2_synthetic_results'
FEATURES = [x['id'] for x in load_catalog()['features']]


@pytest.mark.parametrize('h', [1, 3, 5])
def test_matured_label_purging_for_every_fold(h):
    frame = read_training_frame(F2/f'training_h{h}.csv', h, FEATURES)
    folds, dev_end = chronological_folds(frame, h, read_config())
    assert folds and dev_end < len(frame)
    heldout = set(frame.date.iloc[dev_end:])
    for fold in folds:
        train = frame.iloc[fold.train]
        test = frame.iloc[fold.test]
        assert fold.purge_gap == h
        assert fold.train[-1] <= fold.test[0] - h - 1
        assert train[f'target_end_session_{h}d'].max() < test.date.min()
        assert not set(test.date) & heldout
        assert not set(train.date) & heldout


def test_always_up_and_down_score_exact():
    y = np.array([1, 0, 1, 1, 0])
    up = score_probabilities(y, np.ones(5))
    down = score_probabilities(y, np.zeros(5))
    assert up['accuracy'] == pytest.approx(3/5)
    assert down['accuracy'] == pytest.approx(2/5)
    assert up['brier'] == pytest.approx(2/5)
    assert down['brier'] == pytest.approx(3/5)
    assert up['roc_auc'] == .5


def test_unconditional_probability_only_uses_training_labels():
    assert smoothed_prior(np.array([1,1,0,1]), 1) == pytest.approx(4/6)


def test_unseen_class_stays_valid_probability():
    p, meta = logistic_probabilities(
        np.ones((12, 7)), np.ones(12, dtype=int), np.zeros((3,7)), 1, read_config())
    assert meta['status'] == 'FALLBACK_SINGLE_CLASS_TRAIN'
    assert np.all(p>0) and np.all(p<1)


@pytest.mark.parametrize('h', [1,3,5])
def test_reject_unexpected_columns_prevent_future_return_feature_leak(h, tmp_path):
    frame = pd.read_csv(F2/f'training_h{h}.csv')
    frame['leaked_feature'] = frame[f'future_return_{h}d']
    f = tmp_path/'bad.csv'
    frame.to_csv(f, index=False)
    with pytest.raises(ValueError, match='Unexpected F2 columns'):
        read_training_frame(f, h, FEATURES)


def test_reject_label_return_mismatch(tmp_path):
    frame = pd.read_csv(F2/'training_h3.csv')
    frame.loc[0, 'target_up_3d'] = 1 - frame.loc[0, 'target_up_3d']
    f=tmp_path/'bad.csv';frame.to_csv(f,index=False)
    with pytest.raises(ValueError, match='contradict'):
        read_training_frame(f, 3, FEATURES)


def test_reject_nonfinite_features(tmp_path):
    frame=pd.read_csv(F2/'training_h1.csv')
    frame.loc[0,'return_1d']=np.nan
    f=tmp_path/'bad.csv';frame.to_csv(f,index=False)
    with pytest.raises(ValueError, match='Missing or nonfinite'):
        read_training_frame(f,1,FEATURES)


def test_reliability_bin_equal_one_in_last_bin():
    b=reliability_bins(np.array([1,0]),np.array([1.,0.]),5)
    assert b[0]['count']==1 and b[-1]['bin']==4


def test_deterministic_full_pipeline_and_holdout_separation(tmp_path):
    a=run(F2,tmp_path/'one')
    b=run(F2,tmp_path/'two')
    assert a['status']=='OFFLINE_SYNTHETIC_BASELINES_ONLY'
    assert a['inputs_and_outputs_sha256']==b['inputs_and_outputs_sha256']
    assert not a['final_holdout_scored']
    assert not a['economic_profitability_verified']
    for h in [1,3,5]:
        group=a['metrics'][f'h{h}']
        assert group['pooled_development_only']['logistic']['samples']>0
        assert group['final_holdout_rows']>0
        assert (tmp_path/'one'/f'f3_reliability_h{h}.svg').exists()
        pred=pd.read_csv(tmp_path/'one'/f'f3_dev_predictions_h{h}.csv')
        original=pd.read_csv(F2/f'training_h{h}.csv')
        cutoff=group['development_rows']
        assert not (pred.date.isin(original.date.iloc[cutoff:])).any()
        assert all(0<=p<=1 for p in pred.logistic)


def test_holdout_labels_changed_must_not_change_dev_predictions(tmp_path):
    import shutil
    f2_copy = tmp_path/'f2'
    shutil.copytree(F2, f2_copy)
    orig = run(F2, tmp_path/'orig')
    import csv
    for h in [1,3,5]:
        p = f2_copy/f'training_h{h}.csv'
        with p.open(newline='') as f:
            reader=csv.DictReader(f)
            cols=reader.fieldnames
            data=list(reader)
        dev=orig['metrics'][f'h{h}']['development_rows']
        for rec in data[dev:]:
            rec[f'target_up_{h}d']='0' if rec[f'target_up_{h}d']=='1' else '1'
            rec[f'future_return_{h}d']='0.01' if rec[f'target_up_{h}d']=='1' else '-0.01'
        with p.open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=cols)
            writer.writeheader()
            writer.writerows(data)
    changed = run(f2_copy, tmp_path/'changed')
    for h in [1,3,5]:
        col=f'h{h}'
        assert (orig['inputs_and_outputs_sha256'][col]['predictions_sha256']
                ==changed['inputs_and_outputs_sha256'][col]['predictions_sha256'])
        assert orig['metrics'][col]['pooled_development_only']==changed['metrics'][col]['pooled_development_only']


def test_enable_temporal_platt_with_more_history(tmp_path):
    config=read_config()
    config['calibration']['strategy']='temporal_platt'
    path=tmp_path/'config.yml'
    path.write_text(yaml.safe_dump(config),encoding='utf-8')
    result=run(F2,tmp_path/'calibrated',path)
    statuses={fold['calibration']['status'] for x in result['metrics'].values() for fold in x['folds']}
    assert statuses <= {'TEMPORAL_PLATT_CALIBRATED','CALIBRATION_SKIPPED_INSUFFICIENT_DATA', 'FALLBACK_SINGLE_CLASS_TRAIN'}
    assert statuses


def test_invalid_catalog_hash_fails_closed(tmp_path):
    f2=tmp_path/'input'
    import shutil
    shutil.copytree(F2,f2)
    r=json.loads((f2/'f2_report.json').read_text())
    r['catalog_sha256']='00'*32
    (f2/'f2_report.json').write_text(json.dumps(r))
    with pytest.raises(ValueError, match='checksum'):
        run(f2,tmp_path/'out')

@pytest.mark.parametrize('h', [1,3,5])
def test_f3_dev_scoring_never_touches_holdout_label_maturity(h, tmp_path):
    report = run(F2, tmp_path/'baseline')
    group = report['metrics'][f'h{h}']
    preds = pd.read_csv(tmp_path/'baseline'/f'f3_dev_predictions_h{h}.csv')
    assert preds['target_end_session'].lt(group['first_holdout_session']).all()
    assert group['dev_test_rows_excluded_by_label_maturity'] >= 1
