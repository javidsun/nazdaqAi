import copy
import pytest
from shadow_bridge import combine,FAMILIES

def fixture():return ({m:{'1':.4,'3':.5,'5':.6} for m in FAMILIES},{'mode':'SHADOW_ONLY','ensemble_weight':0,'execution_eligible':False,'predictions':[{'horizon_sessions':h,'p_up_raw':.99} for h in (1,3,5)]})
def test_four_preserved_and_sun_zero():
    b,s=fixture();o=combine(b,s);assert o['ensemble']=={'1':.4,'3':.5,'5':.6};assert o['sun_weight']==0
    s['predictions'][0]['p_up_raw']=.01;assert combine(b,s)['ensemble']==o['ensemble']
def test_missing_model_rejected():
    b,s=fixture();del b['random_forest']
    with pytest.raises(ValueError):combine(b,s)
def test_wrong_horizon_rejected():
    b,s=fixture();b['xgboost']['2']=.5
    with pytest.raises(ValueError):combine(b,s)
def test_promotion_rejected():
    b,s=fixture();s['ensemble_weight']=.1
    with pytest.raises(ValueError):combine(b,s)
def test_nan_rejected():
    b,s=fixture();b['lightgbm']['1']=float('nan')
    with pytest.raises(ValueError):combine(b,s)
