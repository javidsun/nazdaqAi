import unittest,copy
from architecture_contract import validate_forecast,validate_baseline_registry,AdmissionError,BASE_MODELS,HORIZONS

GOOD={'forecast_id':'f1','model_id':'random_forest','model_version_sha256':'a'*64,'symbol':'QQQ','horizon_sessions':3,'origin_session':'2026-10-29','decision_at':'2026-10-29T13:36:00Z','feature_cutoff_at':'2026-10-29T13:35:00Z','max_source_available_at':'2026-10-29T13:34:00Z','p_up_raw':0.46,'calibrator_id':'cal-1','p_up_calibrated':0.48,'source_receipt_sha256':'b'*64,'experiment_id':'research-only'}
class TestArchitectureContract(unittest.TestCase):
 def test_good(self):self.assertTrue(validate_forecast(GOOD))
 def test_registry(self):self.assertTrue(validate_baseline_registry(BASE_MODELS,HORIZONS,0))
 def test_four_required(self):
  with self.assertRaises(AdmissionError):validate_baseline_registry(BASE_MODELS[:-1],HORIZONS,0)
 def test_three_required(self):
  with self.assertRaises(AdmissionError):validate_baseline_registry(BASE_MODELS,(1,3),0)
 def test_shadow_weight(self):
  with self.assertRaises(AdmissionError):validate_baseline_registry(BASE_MODELS,HORIZONS,.2)
 def test_future_feature(self):
  x=copy.copy(GOOD);x['max_source_available_at']='2026-10-29T13:35:01Z'
  with self.assertRaises(AdmissionError):validate_forecast(x)
 def test_decision_before_cutoff(self):
  x=copy.copy(GOOD);x['decision_at']='2026-10-29T13:34:30Z'
  with self.assertRaises(AdmissionError):validate_forecast(x)
 def test_no_naive_times(self):
  x=copy.copy(GOOD);x['decision_at']='2026-10-29T13:36:00'
  with self.assertRaises(AdmissionError):validate_forecast(x)
 def test_invalid_probability(self):
  x=copy.copy(GOOD);x['p_up_calibrated']=1.01
  with self.assertRaises(AdmissionError):validate_forecast(x)
 def test_nan_probability(self):
  x=copy.copy(GOOD);x['p_up_calibrated']=float('nan')
  with self.assertRaises(AdmissionError):validate_forecast(x)
 def test_no_receipt(self):
  x=copy.copy(GOOD);x['source_receipt_sha256']='broken'
  with self.assertRaises(AdmissionError):validate_forecast(x)
 def test_unknown_horizon(self):
  x=copy.copy(GOOD);x['horizon_sessions']=4
  with self.assertRaises(AdmissionError):validate_forecast(x)
 def test_unknown_model(self):
  x=copy.copy(GOOD);x['model_id']='ppo'
  with self.assertRaises(AdmissionError):validate_forecast(x)
 def test_rift_shadow(self):
  x=copy.copy(GOOD);x['model_id']='rift135';x['admission_status']='SHADOW_ONLY'
  self.assertTrue(validate_forecast(x))
 def test_rift_not_approved(self):
  x=copy.copy(GOOD);x['model_id']='rift135';x['admission_status']='PRODUCTION'
  with self.assertRaises(AdmissionError):validate_forecast(x)
 def test_missing_field(self):
  x=copy.copy(GOOD);del x['calibrator_id']
  with self.assertRaises(AdmissionError):validate_forecast(x)

if __name__=='__main__':unittest.main()
