# NASDAQ AI

This project compares QQQ direction forecasts and checks which predictions can enter an ensemble.

## What it is

The question is whether a model can predict QQQ’s direction **1, 3 or 5 trading sessions** ahead using information available at decision time.
The [ensemble code](legacy/src/nasdaq_ai/ensemble_forward.py) compares Logistic Regression, XGBoost, LightGBM and Random Forest.
SUN v0.1 runs in shadow mode with **weight 0**. Its predictions can be inspected without changing the ensemble.
The independent SUN experiments live in [RIFT-135](https://github.com/javidsun/rift135-research).

## Architecture

```mermaid
flowchart TD
    A["QQQ bars and source checks"] --> B["Features and labels"]
    B --> C["Baseline and challenger models"]
    C --> D["Walk-forward validation"]
    D --> E["Ensemble and reward routing"]
    D --> F["Research and release gates"]
    E --> G["Forecast and evaluation reports"]
    F --> G
    S["SUN shadow forecasts"] --> H["Shadow checks"]
    H --> G
```

| Where to look | What you’ll find |
| --- | --- |
| [Core package](legacy/src/nasdaq_ai/) | Data checks, features, backtests, models, routing and metrics |
| [Configs](legacy/configs/) · [Scripts](legacy/scripts/) | Experiment protocols and command-line entry points |
| [Source tests](legacy/tests/) · [Repository tests](tests/) | Forecast contracts, validation and recovery checks |

## Engineering practices

- **Timing.** The [forecast contract](legacy/src/nasdaq_ai/architecture_contract_v19.py) rejects inputs that became available after the feature cutoff. The cutoff cannot follow the decision.
- **Evaluation.** The [frozen protocol](legacy/configs/g3_protocol.yml) specifies horizons and development folds. [Walk-forward evaluation](legacy/src/nasdaq_ai/real_research.py) trains on earlier observations and scores later ones.
- **Model admission.** The [shadow bridge](legacy/sun_stage40/shadow_bridge.py) rejects promotion of SUN. The [reward router](legacy/src/nasdaq_ai/reward_router.py) tracks forecasts and settlements. [G0](legacy/docs/G0_REAL_E2E_GATE.md) and [G1](legacy/docs/G1_RELEASE_GATE.md) document end-to-end and research release checks.

## Quality

**131 tests passed** in the [CI selection](.github/workflows/bootstrap-safety.yml). The [source runner](tools/run_source_tests.py) runs 97 tests covering data quality, backtests, metrics and shadow restrictions. Another 34 cover preservation and recovery. The runner already includes the shadow safety tests.

CI also [checks migrated files](tools/validate_migration.py) and [verifies a clean Git restore](tools/verify_clean_room_git_restore.py).

## Run offline checks

Use Python 3.12 and the [pinned CI dependencies](requirements-ci.txt). From the repository root, in a fresh virtual environment:

```bash
python -m pip install -r requirements-ci.txt
python tools/validate_migration.py
python tools/run_source_tests.py
python -m pytest -q tests --ignore=tests/test_shadow_safety.py
```

## Status and limitations

**Research project. No live trading. Results have not been independently validated.**

Raw market data is excluded because of licensing restrictions. Historical data availability at decision time remains unverified. See [scientific status](docs/SCIENTIFIC_STATUS.md).

## Documentation

[ADR register](legacy/docs/ADR_REGISTER.md) · [RFC index](legacy/docs/RFC_INDEX.md) · [Report index](legacy/docs/REPORT_INDEX.md) · [Development audit](legacy/docs/G3_3_FINAL_ECONOMIC_AND_STATISTICAL_AUDIT.md) · [Migration notes](docs/MIGRATION.md)

## Author and copyright

**Author** · [Javid Shamsi](https://github.com/javidsun)

Copyright © 2026 [Javid Shamsi](https://github.com/javidsun). All rights reserved.
