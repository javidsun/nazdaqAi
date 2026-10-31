"""Synthetic unit tests for forward fills and irreducible label maturation."""
import pandas as pd
import pytest
from nasdaq_ai.executable_targets import make_execution_aligned_datasets


def _frames():
    days=pd.bdate_range('2020-01-01', periods=25).strftime('%Y-%m-%d')
    raw=pd.DataFrame({'open':[100 + k for k in range(25)],
                      'dividend_estimated_at_ex_date':[0.]*25}, index=days)
    # Deliberately opposite adjusted-close trend to make the old target wrong.
    adj=pd.DataFrame({'open':[1000-k for k in range(25)],
                      'high':[1005-k for k in range(25)],
                      'low':[995-k for k in range(25)],
                      'close':[1000-k for k in range(25)],
                      'volume':[100000+k for k in range(25)]},index=days)
    return adj,raw


@pytest.mark.parametrize('h',[1,3,5])
def test_labels_use_next_open_and_are_matured_not_close_close(h):
    adjusted,raw=_frames()
    data=make_execution_aligned_datasets(adjusted,raw,fee_bps=0,slippage_bps=0)[h]
    assert data[f'target_up_{h}d'].eq(1).all()
    assert data[f'target_end_session_{h}d'].iloc[0] == adjusted.index[5+h+1]
    assert len(data)==25-5-(h+1)


def test_future_changes_may_change_labels_but_never_past_features():
    adjusted,raw=_frames()
    before=make_execution_aligned_datasets(adjusted,raw)[1]
    changed=raw.copy()
    changed.loc[changed.index[11], 'open']*=10
    after=make_execution_aligned_datasets(adjusted,changed)[1]
    assert before.iloc[0, :7].equals(after.iloc[0, :7])
    assert before[f'future_return_1d'].ne(after[f'future_return_1d']).any()


def test_overlapping_label_must_not_be_available_at_fold_start():
    adjusted,raw=_frames()
    data=make_execution_aligned_datasets(adjusted,raw)[5]
    year_start=adjusted.index[12]
    train=data.loc[data[f'target_end_session_5d'] < year_start]
    assert all(train[f'target_end_session_5d'] < year_start)
    assert not any(train.index >= year_start)


def test_cost_can_flip_label_from_up_to_down():
    adjusted,raw=_frames()
    raw['open']=100.
    raw.iloc[7,0]=100.01
    no_cost=make_execution_aligned_datasets(adjusted,raw,fee_bps=0,slippage_bps=0)[1]
    with_cost=make_execution_aligned_datasets(adjusted,raw,fee_bps=4,slippage_bps=4)[1]
    assert no_cost.iloc[0]['target_up_1d']==1
    assert with_cost.iloc[0]['target_up_1d']==0


def test_dates_mismatch_fail_closed():
    adjusted,raw=_frames()
    with pytest.raises(ValueError,match='sessions must match'):
        make_execution_aligned_datasets(adjusted,raw.iloc[1:])


def test_dividend_received_only_if_held_across_ex_date():
    adjusted, raw = _frames()
    raw['open'] = 100.
    raw.loc[raw.index[6], 'dividend_estimated_at_ex_date'] = 1.
    raw.loc[raw.index[7], 'dividend_estimated_at_ex_date'] = 2.
    outcomes = make_execution_aligned_datasets(adjusted, raw, fee_bps=0, slippage_bps=0)
    # signal t=5; entry open t+1=6: not entitled to ex-date at 6
    # exit open t+2=7: incumbent position entitled to ex-date at 7
    row = outcomes[1].iloc[0]
    assert row['future_return_1d'] == pytest.approx(2/100.)


def test_dividend_missing_or_invalid_is_rejected():
    adjusted, raw = _frames()
    with pytest.raises(ValueError,match='dividend proxy columns required'):
        make_execution_aligned_datasets(adjusted,raw.drop(columns=['dividend_estimated_at_ex_date']))
    raw.loc[raw.index[3],'dividend_estimated_at_ex_date']=-1
    with pytest.raises(ValueError,match='Invalid dividend'):
        make_execution_aligned_datasets(adjusted,raw)
