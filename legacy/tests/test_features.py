"""F2 regression, temporal leakage and catalog-to-engine tests (offline only)."""
from __future__ import annotations
from datetime import date, timedelta
from pathlib import Path
import math

import numpy as np
import pandas as pd
import pytest
import yaml

from nasdaq_ai.features import (
    DEFAULT_CATALOG, build_features, build_training_dataset, evaluate_operation,
    load_catalog, read_validated_bars, run,
)
from nasdaq_ai.quality import DataQualityError

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/fixtures/qqq_f2_synthetic_82.csv"


@pytest.fixture
def bars():
    return read_validated_bars(FIXTURE)


@pytest.fixture
def catalog():
    return load_catalog()


def test_catalog_contract(catalog):
    assert len(catalog['features']) == catalog['metadata']['feature_count'] == 7
    assert catalog['metadata']['targets']['horizons_sessions'] == [1,3,5]


def test_feature_order_and_earliest_usable_row(bars, catalog):
    feats = build_features(bars, catalog)
    assert list(feats.columns) == [d['id'] for d in catalog['features']]
    assert feats.iloc[5].notna().all()
    assert feats.iloc[4]['return_5d'] != feats.iloc[4]['return_5d']


@pytest.mark.parametrize("h,expected", [(1,76),(3,74),(5,72)])
def test_matured_label_rows(bars, catalog, h, expected):
    f=build_features(bars,catalog)
    out=build_training_dataset(bars,f,h)
    assert len(out) == expected
    assert out[f'target_up_{h}d'].isin((0,1)).all()
    assert pd.to_datetime(out[f'target_end_session_{h}d']).gt(pd.to_datetime(out.index)).all()


@pytest.mark.parametrize('h', [1,3,5])
def test_labels_match_actual_future_closes(bars, catalog, h):
    out=build_training_dataset(bars,build_features(bars,catalog),h)
    for idx,row in out.iterrows():
        i=bars.index.get_loc(idx)
        a=float(bars.iloc[i]['close']); b=float(bars.iloc[i+h]['close'])
        assert int(row[f'target_up_{h}d']) == int(b>a)
        assert float(row[f'future_return_{h}d']) == pytest.approx(b/a-1, abs=1e-12)
        assert row[f'target_end_session_{h}d'] == bars.index[i+h]


@pytest.mark.parametrize('id_,expected', [
    ('return_1d',lambda b,i:b.close.iloc[i]/b.close.iloc[i-1]-1),
    ('return_3d',lambda b,i:b.close.iloc[i]/b.close.iloc[i-3]-1),
    ('return_5d',lambda b,i:b.close.iloc[i]/b.close.iloc[i-5]-1),
    ('volatility_5d',lambda b,i:np.std(b.close.pct_change(fill_method=None).iloc[i-4:i+1].values,ddof=1)),
    ('ma5_gap',lambda b,i:b.close.iloc[i]/b.close.iloc[i-4:i+1].mean()-1),
    ('intraday_range',lambda b,i:(b.high.iloc[i]-b.low.iloc[i])/b.close.iloc[i]),
    ('volume_ratio5',lambda b,i:b.volume.iloc[i]/b.volume.iloc[i-4:i+1].mean()),
])
def test_catalog_formula_against_independent_reference(bars, catalog, id_, expected):
    spec=next(f for f in catalog['features'] if f['id']==id_)
    assert spec['latest_input_session_offset'] == 0
    result=evaluate_operation(bars,spec)
    for i in [5, 20, 40, 70]:
        assert result.iloc[i] == pytest.approx(expected(bars,i), abs=1e-12)


def test_append_future_bar_cannot_change_past_features(bars, catalog):
    features=build_features(bars,catalog)
    last=date.fromisoformat(bars.index[-1]); future=last+timedelta(days=1)
    while future.weekday()>4: future+=timedelta(days=1)
    row=bars.iloc[-1].copy()
    row['open']=5000; row['high']=5500; row['low']=4000; row['close']=5000; row['volume']=9_999_999
    grown=pd.concat([bars,pd.DataFrame([row],index=[future.isoformat()])])
    grown.index.name=bars.index.name
    pd.testing.assert_frame_equal(features,build_features(grown,catalog).iloc[:-1])


def test_future_labels_do_not_appear_before_maturity(bars,catalog):
    f=build_features(bars,catalog)
    for h in (1,3,5):
        output=build_training_dataset(bars,f,h)
        assert bars.index[-h] not in output.index
        assert output.index[-1]==bars.index[-h-1]


def test_no_bars_in_input(bars,catalog):
    with pytest.raises(ValueError):
        build_training_dataset(bars,build_features(bars,catalog),2)


def test_unknown_feature_operation_rejected(bars, catalog):
    altered=dict(catalog['features'][0]); altered['operation']='eval_python'
    with pytest.raises(ValueError,match='Unknown'):
        evaluate_operation(bars,altered)


def test_catalog_disallows_lookahead(tmp_path, catalog):
    catalog['features'][0]['latest_input_session_offset']=1
    new_path=tmp_path/'bad.yml'
    new_path.write_text(yaml.safe_dump(catalog),encoding='utf-8')
    with pytest.raises(ValueError,match='Lookahead'):
        load_catalog(new_path)


def test_output_manifest_records_catalog_hash(tmp_path):
    from nasdaq_ai.features import sha256
    report=run(FIXTURE,tmp_path,price_basis="synthetic")
    assert report['catalog_sha256']==sha256(DEFAULT_CATALOG)
    assert report['source_sha256']==sha256(FIXTURE)
    assert report['complete_training_rows']=={'h1':76,'h3':74,'h5':72}
    assert report['real_market_data_verified'] is False
    assert (tmp_path/'training_h5.csv').exists()


def test_price_basis_must_be_explicit(tmp_path):
    with pytest.raises(ValueError, match='price-basis'):
        run(FIXTURE, tmp_path)
