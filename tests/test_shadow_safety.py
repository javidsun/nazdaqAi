import pytest
from shadow_bridge import combine,FAMILIES
@pytest.mark.parametrize('change',[{'mode':'PRODUCTION'},{'execution_eligible':True}])
def test_execution_or_production_mode_rejected(change):
    baseline={m:{'1':.4,'3':.5,'5':.6} for m in FAMILIES}
    sun={'mode':'SHADOW_ONLY','ensemble_weight':0,'execution_eligible':False,'predictions':[{'horizon_sessions':h,'p_up_raw':.5} for h in [1,3,5]]}
    sun.update(change)
    with pytest.raises(ValueError,match='promotion forbidden'):combine(baseline,sun)
