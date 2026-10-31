"""Architecture input validator: research-only, not evidence of market authenticity."""
from __future__ import annotations
from datetime import datetime
import re

BASE_MODELS=('logistic_regression','xgboost','lightgbm','random_forest')
HORIZONS=(1,3,5)
HEX64=re.compile(r'^[0-9a-f]{64}$')

class AdmissionError(ValueError):
    pass

def _time(v,field):
    if not isinstance(v,str):
        raise AdmissionError(field+' missing')
    try:
        dt=datetime.fromisoformat(v.replace('Z','+00:00'))
    except ValueError:
        raise AdmissionError(field+' invalid') from None
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise AdmissionError(field+' has no UTC offset')
    return dt

def validate_forecast(record):
    """Verify structure and temporal ordering; vendor signatures checked elsewhere."""
    required=('forecast_id','model_id','model_version_sha256','symbol','horizon_sessions','origin_session','decision_at','feature_cutoff_at','max_source_available_at','p_up_raw','calibrator_id','p_up_calibrated','source_receipt_sha256','experiment_id')
    if not isinstance(record,dict) or any(k not in record for k in required):
        raise AdmissionError('required fields missing')
    if record['model_id'] not in BASE_MODELS+('rift135',):
        raise AdmissionError('unknown model')
    if record['horizon_sessions'] not in HORIZONS:
        raise AdmissionError('invalid horizon')
    for field in ('model_version_sha256','source_receipt_sha256'):
        if not isinstance(record[field],str) or not HEX64.fullmatch(record[field]):
            raise AdmissionError(field+' invalid')
    for field in ('p_up_raw','p_up_calibrated'):
        p=record[field]
        if type(p) not in (float,int) or not 0<=p<=1:
            raise AdmissionError(field+' invalid probability')
    for field in ('forecast_id','symbol','origin_session','calibrator_id','experiment_id'):
        if not isinstance(record[field],str) or not record[field].strip():
            raise AdmissionError(field+' empty')
    a=_time(record['max_source_available_at'],'max_source_available_at')
    b=_time(record['feature_cutoff_at'],'feature_cutoff_at')
    c=_time(record['decision_at'],'decision_at')
    if not a<=b<=c:
        raise AdmissionError('PIT availability order violated')
    if record['model_id']=='rift135' and record.get('admission_status','SHADOW_ONLY')!='SHADOW_ONLY':
        raise AdmissionError('RIFT requires external independent promotion governance')
    return True

def validate_baseline_registry(families,horizons,rift_weight):
    if set(families)!=set(BASE_MODELS) or len(families)!=4:
        raise AdmissionError('Four base families required')
    if tuple(sorted(horizons))!=HORIZONS or len(horizons)!=3:
        raise AdmissionError('Three horizons required')
    if rift_weight!=0:
        raise AdmissionError('RIFT shadow weight must be zero before qualification')
    return True
