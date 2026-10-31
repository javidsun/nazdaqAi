"""F3: out-of-sample chronological baselines, NOT a trading or profit model.

Inputs: F2 matured-label CSVs and its report. No model accesses held-out
labels for training; each fold purges training labels that mature inside test.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import sklearn
import yaml

from nasdaq_ai.features import DEFAULT_CATALOG, load_catalog, sha256

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / 'configs' / 'f3_baselines.yml'


def read_config(path: Path = DEFAULT_CONFIG) -> dict:
    config = yaml.safe_load(path.read_text(encoding='utf-8'))
    if config['metadata']['horizons_sessions'] != [1, 3, 5]:
        raise ValueError('F3 scope must be exactly 1,3,5 sessions')
    v = config['validation']
    if not 0 < v['holdout_fraction'] < 0.5:
        raise ValueError('holdout_fraction outside acceptable range')
    if min(v['min_initial_train'], v['test_window_sessions'], v['step_sessions']) < 1:
        raise ValueError('Invalid walk-forward window')
    if config['calibration']['strategy'] not in ('none', 'temporal_platt'):
        raise ValueError('Unknown calibration policy')
    if config['calibration']['minimum_calibration_rows'] < 2:
        raise ValueError('Calibration split too small')
    if not 0 < config['calibration']['train_fraction_for_calibrator'] < 0.5:
        raise ValueError('Calibration tail fraction invalid')
    return config


def read_training_frame(file: Path, h: int, feature_names: list[str]) -> pd.DataFrame:
    frame = pd.read_csv(file, dtype={'date': str, f'target_end_session_{h}d': str})
    names = ['date', *feature_names, f'target_up_{h}d', f'future_return_{h}d',
             f'target_end_session_{h}d']
    if set(frame.columns) != set(names) or len(frame.columns) != len(names):
        raise ValueError(f'Unexpected F2 columns, refusing possible target leakage in {file}')
    if len(frame) < 15:
        raise ValueError('Insufficient observations for baseline experiment')
    for col in ['date', f'target_end_session_{h}d']:
        parsed = pd.to_datetime(frame[col], format='%Y-%m-%d', errors='raise')
        if parsed.isna().any() or parsed.dt.strftime('%Y-%m-%d').ne(frame[col]).any():
            raise ValueError('Noncanonical trading session dates')
    if (frame['date'].duplicated().any() or not frame['date'].is_monotonic_increasing):
        raise ValueError('Duplicate or unsorted trading sessions')
    numeric = frame[[*feature_names, f'target_up_{h}d', f'future_return_{h}d']]
    if numeric.isna().any().any() or not np.isfinite(numeric.to_numpy(dtype=float)).all():
        raise ValueError('Missing or nonfinite input')
    target = frame[f'target_up_{h}d']
    if not target.isin([0, 1]).all():
        raise ValueError('Targets must be binary')
    if (target.astype(int) != (frame[f'future_return_{h}d'] > 0).astype(int)).any():
        raise ValueError('Target and future return contradict')
    if not (frame[f'target_end_session_{h}d'] > frame['date']).all():
        raise ValueError('Label maturity precedes or equals feature time')
    return frame


@dataclass(frozen=True)
class Fold:
    fold_id: int
    train: np.ndarray
    test: np.ndarray
    purge_gap: int


def chronological_folds(frame: pd.DataFrame, h: int, config: dict) -> tuple[list[Fold], int]:
    """Reserve last 20% as UNTOUCHED holdout; train labels mature before test.

    Split in complete, labeled, chronological rows. Test observations may have
    overlapping target windows, but their labels are never used for fitting.
    """
    val = config['validation']
    n = len(frame)
    dev_end = n - int(np.ceil(n * val['holdout_fraction']))
    folds = []
    for start in range(val['min_initial_train'], dev_end, val['step_sessions']):
        test = np.arange(start, min(start + val['test_window_sessions'], dev_end))
        if not len(test):
            continue
        # A training record at position i has label maturity i+h, so the last
        # available train feature index must be <= start-h-1.
        eligible = np.where(frame.loc[:start - 1, f'target_end_session_{h}d'].to_numpy() < frame.iloc[start]['date'])[0]
        # Additionally enforce a conservative h-row purge for contiguous F2 rows.
        eligible = eligible[eligible < start - h]
        if len(eligible) < val['min_initial_train'] - h:
            continue
        if len(eligible) and eligible[-1] != start - h - 1:
            # No silent acceptance of missing sessions or unexpectedly irregular labels.
            raise ValueError('Unexpected label maturity gap / broken contiguous training frame')
        folds.append(Fold(len(folds) + 1, eligible, test, start - len(eligible)))
    if not folds:
        raise ValueError('Not enough chronological samples for any walk-forward fold')
    return folds, dev_end


def smoothed_prior(y: np.ndarray, alpha: float) -> float:
    return float((y.sum() + alpha) / (len(y) + 2 * alpha))


def logistic_classifier(X: np.ndarray, y: np.ndarray, config: dict):
    if len(np.unique(y)) < 2:
        return None
    m = config['model']
    model = make_pipeline(StandardScaler(), LogisticRegression(
        C=m['C'], max_iter=m['max_iter'], random_state=m['seed']))
    model.fit(X, y)
    return model


def logistic_probabilities(X_train: np.ndarray, y_train: np.ndarray, X_test: np.ndarray,
                           h: int, config: dict) -> tuple[np.ndarray, dict]:
    """Optional Platt calibration uses an INNER time-ordered split with h purge."""
    prior = smoothed_prior(y_train, config['model']['prior_smoothing_alpha'])
    policy = config['calibration']['strategy']
    model = logistic_classifier(X_train, y_train, config)
    if model is None:
        return np.full(len(X_test), prior), {'status': 'FALLBACK_SINGLE_CLASS_TRAIN'}
    if policy == 'none':
        return model.predict_proba(X_test)[:, 1], {'status': 'RAW_LOGISTIC_NOT_CALIBRATED'}
    cal = config['calibration']
    cal_rows = max(cal['minimum_calibration_rows'], int(np.ceil(len(y_train) * cal['train_fraction_for_calibrator'])))
    cal_start = len(y_train) - cal_rows
    base_end = cal_start - h
    if base_end < cal['minimum_base_training_rows'] or len(np.unique(y_train[:base_end])) < 2 or len(np.unique(y_train[cal_start:])) < 2:
        return model.predict_proba(X_test)[:, 1], {'status': 'CALIBRATION_SKIPPED_INSUFFICIENT_DATA'}
    base_model = logistic_classifier(X_train[:base_end], y_train[:base_end], config)
    assert base_model is not None
    inner_proba = np.clip(base_model.predict_proba(X_train[cal_start:])[:, 1], 1e-6, 1-1e-6)
    log_odds = np.log(inner_proba / (1-inner_proba)).reshape(-1, 1)
    calibration_model = LogisticRegression(random_state=config['model']['seed'])
    calibration_model.fit(log_odds, y_train[cal_start:])
    p = np.clip(base_model.predict_proba(X_test)[:, 1], 1e-6, 1-1e-6)
    out = calibration_model.predict_proba(np.log(p/(1-p)).reshape(-1, 1))[:, 1]
    return out, {'status': 'TEMPORAL_PLATT_CALIBRATED', 'base_train_rows': base_end,
                 'calibration_rows': cal_rows, 'inner_purge_gap': h}


def score_probabilities(y: np.ndarray, p: np.ndarray) -> dict:
    p = np.asarray(p, dtype=float)
    if np.any(~np.isfinite(p)) or np.any((p < 0) | (p > 1)):
        raise ValueError('Invalid model probability')
    metrics = {'samples': int(len(y)), 'accuracy': float(accuracy_score(y, p >= .5)),
               'brier': float(brier_score_loss(y, p)),
               'log_loss': float(log_loss(y, np.clip(p, 1e-12, 1-1e-12), labels=[0, 1])),
               'roc_auc': float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else None,
               'positive_rate': float(np.mean(y))}
    return metrics


def reliability_bins(y: np.ndarray, p: np.ndarray, bins: int) -> list[dict]:
    edges = np.linspace(0, 1, bins + 1)
    indices = np.minimum((p * bins).astype(int), bins - 1)
    rows = []
    for i in range(bins):
        mask = indices == i
        if mask.any():
            rows.append({'bin': i, 'lower': float(edges[i]), 'upper': float(edges[i+1]),
                         'count': int(mask.sum()), 'mean_prediction': float(p[mask].mean()),
                         'observed_frequency': float(y[mask].mean())})
    return rows


def reliability_svg(points: list[dict], path: Path, title: str) -> None:
    """Small standalone SVG chart, without plot dependencies."""
    coords = lambda a,b: f'{45 + 280*a:.1f},{320 - 280*b:.1f}'
    circle = ''.join(
        f'<circle cx="{45 + 280*r["mean_prediction"]:.1f}" cy="{320-280*r["observed_frequency"]:.1f}" r="5" fill="#2577ab"/>'
        for r in points)
    safe_title = ''.join(c for c in title if c.isalnum() or c in ' -_')
    chart = (f'<svg xmlns="http://www.w3.org/2000/svg" width="370" height="365" viewBox="0 0 370 365">'
             f'<rect width="370" height="365" fill="white"/><text x="45" y="19" font-size="13">{safe_title}</text>'
             f'<line x1="45" y1="320" x2="325" y2="320" stroke="black"/>'
             f'<line x1="45" y1="320" x2="45" y2="40" stroke="black"/>'
             f'<line x1="45" y1="320" x2="325" y2="40" stroke="#888" stroke-dasharray="5,4"/>'
             f'{circle}<text x="116" y="354" font-size="12">Predicted probability</text>'
             f'<text x="50" y="36" font-size="10">Observed positive rate</text></svg>')
    path.write_text(chart, encoding='utf-8')


def run(f2_dir: Path, output: Path, config_path: Path = DEFAULT_CONFIG,
        catalog_path: Path = DEFAULT_CATALOG) -> dict:
    config = read_config(config_path)
    cat = load_catalog(catalog_path)
    feature_names = [entry['id'] for entry in cat['features']]
    f2_report = json.loads((f2_dir / 'f2_report.json').read_text(encoding='utf-8'))
    if f2_report['catalog_sha256'] != sha256(catalog_path):
        raise ValueError('Input F2 catalog checksum mismatch')
    if f2_report['features'] != feature_names:
        raise ValueError('F2 feature list mismatch')
    if f2_report['target_definition']['horizons_sessions'] != [1,3,5]:
        raise ValueError('F2 target horizons mismatch')
    if f2_report['price_basis'] not in ('synthetic', 'adjusted', 'unadjusted'):
        raise ValueError('Unknown F2 price basis')
    output.mkdir(parents=True, exist_ok=True)
    all_metrics = {}
    all_outputs = {}
    for h in (1, 3, 5):
        source = f2_dir / f'training_h{h}.csv'
        frame = read_training_frame(source, h, feature_names)
        if len(frame) != f2_report['complete_training_rows'][f'h{h}']:
            raise ValueError('F2 row-count mismatch')
        folds, dev_end = chronological_folds(frame, h, config)
        rows = []
        fold_meta = []
        for fold in folds:
            tr = frame.iloc[fold.train]
            # Reserve final holdout by LABEL MATURITY, not only feature date.
            # Development labels that mature on/after first holdout session
            # must never influence baseline selection or evaluation.
            te = frame.iloc[fold.test]
            te = te.loc[te[f'target_end_session_{h}d'] < frame.iloc[dev_end]['date']]
            if te.empty:
                continue
            assert tr[f'target_end_session_{h}d'].max() < te['date'].min()
            X_train = tr[feature_names].to_numpy(float)
            y_train = tr[f'target_up_{h}d'].to_numpy(int)
            X_test = te[feature_names].to_numpy(float)
            prior = smoothed_prior(y_train, config['model']['prior_smoothing_alpha'])
            probs, cal_info = logistic_probabilities(X_train, y_train, X_test, h, config)
            fold_meta.append({'fold': fold.fold_id, 'train_first': tr['date'].iloc[0],
                              'train_last': tr['date'].iloc[-1],
                              'last_train_label_matures': tr[f'target_end_session_{h}d'].iloc[-1],
                              'test_first': te['date'].iloc[0], 'test_last': te['date'].iloc[-1],
                              'train_count': len(tr), 'test_count': len(te),
                              'purge_gap_rows': fold.purge_gap, 'calibration': cal_info})
            for k, (_, item) in enumerate(te.iterrows()):
                rows.append({'date': item['date'], 'target_end_session': item[f'target_end_session_{h}d'],
                             'target': int(item[f'target_up_{h}d']), 'fold': fold.fold_id,
                             'always_up': 1.0, 'always_down': 0.0,
                             'unconditional': prior, 'logistic': float(probs[k])})
        preds = pd.DataFrame(rows)
        if preds.empty or preds['date'].duplicated().any():
            raise ValueError('No test predictions or overlapping test windows')
        preds.to_csv(output / f'f3_dev_predictions_h{h}.csv', index=False, float_format='%.17g')
        truth = preds['target'].to_numpy(int)
        model_metrics = {}
        bin_report = {}
        for name in ['always_up', 'always_down', 'unconditional', 'logistic']:
            p = preds[name].to_numpy(float)
            model_metrics[name] = score_probabilities(truth, p)
            bin_report[name] = reliability_bins(truth, p, config['reporting']['reliability_bins'])
        reliability_svg(bin_report['logistic'], output / f'f3_reliability_h{h}.svg', f'F3 logistic horizon {h} - SYNTHETIC')
        all_metrics[f'h{h}'] = {'development_rows': dev_end, 'final_holdout_rows': len(frame)-dev_end,
                               'first_holdout_session': frame.iloc[dev_end]['date'],
                               'dev_test_rows_excluded_by_label_maturity': sum(len(frame.iloc[f.test]) for f in folds)-len(preds),
                               'folds': fold_meta, 'pooled_development_only': model_metrics,
                               'reliability_bins': bin_report,
                               'logistic_minus_unconditional_brier': (model_metrics['logistic']['brier'] - model_metrics['unconditional']['brier'])}
        all_outputs[f'h{h}'] = {'input_csv_sha256': sha256(source),
                               'predictions_sha256': sha256(output/f'f3_dev_predictions_h{h}.csv'),
                               'reliability_sha256': sha256(output/f'f3_reliability_h{h}.svg')}
    is_synthetic = f2_report['price_basis'] == 'synthetic'
    report = {'phase': 'F3', 'status': 'OFFLINE_SYNTHETIC_BASELINES_ONLY' if is_synthetic else 'OFFLINE_EXTERNAL_CSV_BASELINES_UNVERIFIED',
              'source_data_kind': f2_report['price_basis'],
              'horizons_sessions': [1,3,5], 'baseline_models': ['always_up','always_down','unconditional','logistic'],
              'metrics': all_metrics, 'inputs_and_outputs_sha256': all_outputs,
              'catalog_sha256': sha256(catalog_path), 'config_sha256': sha256(config_path),
              'source_f2_report_sha256': sha256(f2_dir/'f2_report.json'),
              'dependencies': {'numpy': np.__version__, 'pandas': pd.__version__, 'scikit_learn': sklearn.__version__},
              'trained_on_real_QQQ': False, 'final_holdout_scored': False, 'strategy_backtested': False,
              'economic_profitability_verified': False,
              'assessment': 'Synthetic demonstration only: metrics cannot support claims about markets or profits.' if is_synthetic else 'F1 market provenance and adjusted price verification remain required.'}
    (output/'f3_report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description='F3 walk-forward baseline research; not for trading')
    parser.add_argument('--f2-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--config', type=Path, default=DEFAULT_CONFIG)
    parser.add_argument('--catalog', type=Path, default=DEFAULT_CATALOG)
    a = parser.parse_args()
    report = run(a.f2_dir, a.output, a.config, a.catalog)
    print(json.dumps({'phase': report['phase'], 'status': report['status'],
                      'metrics': {h: {m: v['brier'] for m, v in d['pooled_development_only'].items()}
                                  for h, d in report['metrics'].items()}}, indent=2))


if __name__ == '__main__':
    main()
