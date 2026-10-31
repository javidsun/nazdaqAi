"""Development-only economic revalidation of G3.1 altered forecasts."""
import json
from pathlib import Path
from nasdaq_ai.g3_2_economics import replay_g3_1_changed_signals
if __name__=='__main__':
    r=replay_g3_1_changed_signals(
        Path('reports/g3/run_20261017T212507_8119'),
        Path('reports/g3/g3_evaluation.json'),
        Path('reports/g3_1/prequential_calibration'),
        Path('reports/g3_2/economic_stress'),resamples=1500)
    print(json.dumps({'status':r['status'],'experiment_scenarios':r['run_count'],
                      'holdout_scored':r['holdout_scored']}))
