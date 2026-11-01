"""F4: preregistered XGBoost/LightGBM challenger experiment.

This code compares matching out-of-sample development predictions with F3.
It intentionally does NOT open/score the final holdout and does NOT optimize
model parameters or prove trading profitability. All target horizons are
trading sessions, not elapsed calendar days.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from importlib.metadata import version

import numpy as np
import pandas as pd
import yaml

from nasdaq_ai.baselines import (DEFAULT_CONFIG as F3_CONFIG, chronological_folds,
    read_config as read_f3_config, read_training_frame, score_probabilities)
from nasdaq_ai.features import DEFAULT_CATALOG, load_catalog, sha256

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / 'configs' / 'f4_challengers.yml'
MODEL_IDS = ('xgboost', 'lightgbm')
BASELINE_IDS = ('always_up', 'always_down', 'unconditional', 'logistic')


def read_config(path: Path = DEFAULT_CONFIG) -> dict:
    config = yaml.safe_load(path.read_text(encoding='utf-8'))
    m = config['metadata']
    if m['horizons_sessions'] != [1, 3, 5] or not all([
        m['research_only'], m['requires_matching_f3_artifact'],
        m['no_final_holdout_scoring'], m['hyperparameters_preregistered']
    ]):
        raise ValueError('F4 experiment policy violated')
    if config['reporting']['production_promotion_enabled'] is not False:
        raise ValueError('Production promotion forbidden at F4')
    if set(config['models']) != set(MODEL_IDS):
        raise ValueError('Only the two preregistered challengers are allowed')
    return config


def fit_model(name: str, params: dict, X_train: np.ndarray, y_train: np.ndarray,
              X_test: np.ndarray) -> tuple[np.ndarray, str]:
    if len(np.unique(y_train)) < 2:
        prior = (float(y_train.sum()) + 1.) / (len(y_train) + 2.)
        return np.full(len(X_test), prior), 'SINGLE_CLASS_PRIOR_FALLBACK'
    if name == 'xgboost':
        from xgboost import XGBClassifier
        model = XGBClassifier(**params)
    elif name == 'lightgbm':
        from lightgbm import LGBMClassifier
        model = LGBMClassifier(**params)
    else:
        raise ValueError('Unregistered model')
    columns = [f"feature_{j}" for j in range(X_train.shape[1])]
    model.fit(pd.DataFrame(X_train, columns=columns), y_train)
    probabilities = np.asarray(model.predict_proba(pd.DataFrame(X_test, columns=columns))[:, 1], dtype=float)
    if not np.isfinite(probabilities).all() or ((probabilities < 0) | (probabilities > 1)).any():
        raise ValueError('Model produced nonfinite or invalid probabilities')
    return probabilities, 'UNCALIBRATED_MODEL'


def _read_matching_f3(f3_dir: Path, f2_dir: Path, h: int,
                      source: Path, f3_config: Path, catalog_path: Path) -> pd.DataFrame:
    f3_report = json.loads((f3_dir/'f3_report.json').read_text(encoding='utf-8'))
    if (f3_report['source_f2_report_sha256'] != sha256(f2_dir/'f2_report.json')
        or f3_report['inputs_and_outputs_sha256'][f'h{h}']['input_csv_sha256'] != sha256(source)
        or f3_report['catalog_sha256'] != sha256(catalog_path)
        or f3_report['config_sha256'] != sha256(f3_config)
        or f3_report['final_holdout_scored'] is not False):
        raise ValueError('F3 provenance mismatch; refuse unsupported comparison')
    predictions = f3_dir/f'f3_dev_predictions_h{h}.csv'
    expected = f3_report['inputs_and_outputs_sha256'][f'h{h}']['predictions_sha256']
    if sha256(predictions) != expected:
        raise ValueError('F3 predictions checksum mismatch')
    df = pd.read_csv(predictions, dtype={'date':str, 'target_end_session':str})
    if len(df) < 1 or df['date'].duplicated().any() or df['date'].isna().any():
        raise ValueError('Invalid F3 prediction keys')
    if not set(['date','target_end_session','target','fold',*BASELINE_IDS]).issubset(df.columns):
        raise ValueError('Invalid F3 prediction schema')
    return df


def run(f2_dir: Path, f3_dir: Path, output: Path,
        config_path: Path = DEFAULT_CONFIG, catalog_path: Path = DEFAULT_CATALOG,
        f3_config_path: Path = F3_CONFIG) -> dict:
    conf = read_config(config_path)
    cat = load_catalog(catalog_path)
    names = [spec['id'] for spec in cat['features']]
    f2_report = json.loads((f2_dir/'f2_report.json').read_text(encoding='utf-8'))
    if f2_report['catalog_sha256'] != sha256(catalog_path) or f2_report['features'] != names:
        raise ValueError('F2 catalog mismatch')
    if f2_report['target_definition']['horizons_sessions'] != [1, 3, 5]:
        raise ValueError('Unexpected F2 horizons')
    f3_conf = read_f3_config(f3_config_path)
    output.mkdir(parents=True, exist_ok=True)
    comparison = {}
    output_hashes = {}
    for h in (1, 3, 5):
        source = f2_dir/f'training_h{h}.csv'
        frame = read_training_frame(source, h, names)
        f3_preds = _read_matching_f3(f3_dir, f2_dir, h, source, f3_config_path, catalog_path)
        folds, development_end = chronological_folds(frame, h, f3_conf)
        first_holdout_session = frame['date'].iloc[development_end]
        rows = []
        fold_report = []
        for fold in folds:
            train = frame.iloc[fold.train]
            raw_test = frame.iloc[fold.test]
            # The F3 dev region can contain labels ending INSIDE the reserved
            # holdout. Filter them here; otherwise holdout would be indirectly
            # used to choose challengers, despite no holdout row being trained.
            test = raw_test.loc[
                raw_test[f'target_end_session_{h}d'] < first_holdout_session
            ]
            if test.empty:
                continue
            if train[f'target_end_session_{h}d'].max() >= test['date'].min():
                raise ValueError('Training label crosses test fold start')
            Xtr, ytr = train[names].to_numpy(float), train[f'target_up_{h}d'].to_numpy(int)
            Xte = test[names].to_numpy(float)
            predictions = {}
            status = {}
            for model_name in MODEL_IDS:
                probabilities, model_status = fit_model(model_name, conf['models'][model_name], Xtr, ytr, Xte)
                predictions[model_name] = probabilities
                status[model_name] = model_status
            fold_report.append({'fold': fold.fold_id, 'train_rows': int(len(train)),
                'test_rows': int(len(test)), 'train_last_label_maturity': train[f'target_end_session_{h}d'].max(),
                'test_first': test.date.min(), 'test_last': test.date.max(), 'status': status})
            for i, (_, item) in enumerate(test.iterrows()):
                rows.append({'date': item.date, 'target_end_session': item[f'target_end_session_{h}d'],
                    'target': int(item[f'target_up_{h}d']), 'fold': fold.fold_id,
                    **{name: float(predictions[name][i]) for name in MODEL_IDS}})
        challenger = pd.DataFrame(rows)
        if challenger.empty or challenger['date'].duplicated().any():
            raise ValueError('No safe dev prediction rows produced')
        if not challenger['target_end_session'].lt(first_holdout_session).all():
            raise ValueError('Final holdout target date contamination')
        # F3 baselines and F4 challengers must have identical observation keys.
        matching = challenger.merge(f3_preds, how='left', on=['date','target_end_session','target','fold'],
                                    validate='one_to_one', indicator=True)
        if len(matching) != len(challenger) or not matching['_merge'].eq('both').all():
            raise ValueError('F3 and F4 evaluation rows differ')
        scores = {}
        y = matching['target'].to_numpy(int)
        for name in (*BASELINE_IDS, *MODEL_IDS):
            scores[name] = score_probabilities(y, matching[name].to_numpy(float))
        challenger.to_csv(output/f'f4_dev_predictions_h{h}.csv', index=False, float_format='%.17g')
        comparison[f'h{h}'] = {
            'first_holdout_session': first_holdout_session,
            'holdout_rows_unopened': int(len(frame)-development_end),
            'excluded_dev_rows_whose_labels_mature_in_holdout': int(sum(len(frame.iloc[f.test]) for f in folds)-len(challenger)),
            'safe_dev_test_rows': int(len(challenger)), 'folds': fold_report,
            'scores': scores, 'challenger_minus_logistic_brier': {
                m: float(scores[m]['brier']-scores['logistic']['brier']) for m in MODEL_IDS},
            'ranking_by_dev_brier_only': sorted(scores, key=lambda x: scores[x]['brier']),
            'promoted_model': None,
        }
        output_hashes[f'h{h}'] = sha256(output/f'f4_dev_predictions_h{h}.csv')
    source_kind = f2_report['price_basis']
    report = {
        'phase': 'F4',
        'status': 'OFFLINE_SYNTHETIC_CHALLENGERS_ONLY' if source_kind == 'synthetic' else 'UNVERIFIED_EXTERNAL_CSV_RESEARCH',
        'source_data_kind': source_kind, 'horizons_sessions': [1,3,5],
        'candidate_models': list(MODEL_IDS), 'reference_models': list(BASELINE_IDS),
        'comparison': comparison,
        'data_sha256': {f'h{h}': sha256(f2_dir/f'training_h{h}.csv') for h in (1,3,5)},
        'f2_report_sha256': sha256(f2_dir/'f2_report.json'),
        'f3_report_sha256': sha256(f3_dir/'f3_report.json'),
        'feature_catalog_sha256': sha256(catalog_path),
        'f3_config_sha256': sha256(f3_config_path),
        'f4_config_sha256': sha256(config_path),
        'prediction_sha256': output_hashes,
        'dependency_versions': {name: version(name) for name in ['xgboost','lightgbm','scikit-learn','pandas','numpy']},
        'holdout_scored': False, 'training_with_verified_market_data': False,
        'strategy_backtested': False, 'paper_traded': False, 'profitability_verified': False,
        'model_selection_allowed': False,
        'risk_note': ('This is a synthetic/software integration test. Ranking must not be used '
                      'to assert market predictive skill or profitability. No final holdout scored.'),
    }
    (output/'f4_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description='F4 boost challengers; research-only, never execute trades')
    parser.add_argument('--f2-dir', type=Path, required=True)
    parser.add_argument('--f3-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--config', type=Path, default=DEFAULT_CONFIG)
    parser.add_argument('--catalog', type=Path, default=DEFAULT_CATALOG)
    parser.add_argument('--f3-config', type=Path, default=F3_CONFIG)
    a = parser.parse_args()
    report = run(a.f2_dir,a.f3_dir,a.output,a.config,a.catalog,a.f3_config)
    print(json.dumps({'phase': report['phase'], 'status': report['status'],
                      'brier_by_horizon': {h: {m:s['brier'] for m,s in d['scores'].items()}
                                          for h,d in report['comparison'].items()}},indent=2))


if __name__=='__main__':
    main()
