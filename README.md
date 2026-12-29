# nrb_terpene_synthase_xformer

Code workspace for the terpene synthase transformer project. Source datasets and existing external artifacts live separately and must remain unchanged.

## Current status

A reproducible `mechanistic_compact_v1` exporter creates a merged dataset of 731 enzymes and 5,872 numeric predictors across 13 feature blocks. It uses `Datasets/Mechanistic Predictions/Pass6_PASS_MARTS_Mechanistic_Closures.csv` as the primary table. Labels, supplementary annotations, identity/quality metadata, and feature lineage are stored separately. No model-training implementation or train/test split has been created yet.

## Workspace layout

- `.devin/rules/project.md`: automatically loaded Devin instructions and data safety boundaries.
- `scripts/build_merged_dataset.py`: read-only source ingestion, ID alignment, export, and validation.
- `requirements.txt`: pinned exporter dependencies.
- `tests/`: unit tests plus checks of generated artifacts and optional source comparisons.
- `docs/DATA.md`: external data inventory, schemas, compact profile, and caveats.
- `data/merged_dataset_v2/`: current generated `mechanistic_compact_v1` dataset; ignored by Git. The older `data/merged_dataset/` remains a legacy `compact_v1` export. Versioned `data/merged_dataset_*` siblings are ignored too.
- `outputs/`: other generated results; ignored by Git.
- `.cache/` and `tmp/`: local cache and staging directories; ignored by Git.

## Environment setup

Tested on Windows with Python 3.13.7. In PowerShell from the project root, create a local environment if it does not already exist, then install the pinned dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The commands below use this environment directly; activation is not required. On POSIX systems its interpreter path is `.venv/bin/python`.

## Configure external data access

Set `NRB_DATA_ROOT` in the shell used to launch code. For this machine, in PowerShell:

```powershell
$env:NRB_DATA_ROOT = 'D:\ds\sync\gdrive_ds\.shortcut-targets-by-id\1Pooav0zQcAGcGLmfYpIINxeyiE2zuBrV\Seventh Pass (Regeneration)'
Test-Path -LiteralPath $env:NRB_DATA_ROOT -PathType Container
```

The check should return `True`. This variable applies to the current PowerShell process and subsequently launched child processes, not already-running terminals or notebook kernels. A `.env` file is not loaded automatically.

## Build the merged dataset

For the current export, when `data/merged_dataset_v2/` does not already exist:

```powershell
.\.venv\Scripts\python.exe -B scripts/build_merged_dataset.py
```

The exporter refuses to overwrite existing destinations. To rebuild, use a new project-local version directory:

```powershell
.\.venv\Scripts\python.exe -B scripts/build_merged_dataset.py --output data/merged_dataset_v3
```

Add `--csv` when creating a new export if a wide `features.csv` is also needed. Parquet is the default because it preserves numeric types and is substantially more practical for wide tables.

### Generated artifacts

| File | Purpose |
| --- | --- |
| `features.parquet` | `marts_id` plus 5,872 numeric predictor columns; 731 rows |
| `labels.csv` | Mechanistic targets/eligibility from the primary CSV plus `annotation__` supplementary annotations |
| `metadata.csv` | Enzyme identity, sequence, taxonomy, substrate context, and quality/support flags; not a predictor table |
| `feature_dictionary.csv` | Ordered mapping of predictor names to source files/arrays/indices and available channel/coordinate descriptors |
| `manifest.json` | Profile/version, input and output hashes, environment, transformations, exclusions, and builder identity |
| `validation_report.json` | Alignment, missingness, constant-column, label/quality counts, and serialization checks |

No rows are filtered. No learned scaling, imputation, feature selection, or dimensionality reduction is performed. Source numeric values are preserved except that infinities, if present, become missing values and are counted. The current export had no infinities, 2,520 missing values in depth-band electrostatics, and two constant shape-profile columns. Missing values and constant columns remain in the export.

### Load one task for modeling

Run with the project environment from the repository root:

```python
from pathlib import Path
import pandas as pd

root = Path('data/merged_dataset_v2')
features = pd.read_parquet(root / 'features.parquet').set_index('marts_id')
labels = pd.read_csv(root / 'labels.csv', dtype=str, keep_default_na=False).set_index('marts_id')
eligible_ids = labels.index[labels['ml_five_route_eligible'].eq('1')]
X = features.loc[eligible_ids]
y = labels.loc[eligible_ids, 'ml_major_joint_route']
```

This selects 352 labeled examples; it does not train a model. Use sequence-aware held-out splits. Fit missing-value imputation, scaling, selection, and dimensionality reduction inside training folds, not on the whole table. The smallest five-route class has only four examples. The full predictor table is still wide relative to the sample size: start with block-wise baselines and compare combinations rather than assuming all columns improve a model.

The profile excludes large raw/legacy grids, raw contact probes and categorical codes, overlapping regional/angular alternatives, unverified experimental shape blocks, historical model outputs, and duplicate batch descriptors. See [the data guide](docs/DATA.md) and generated manifest for details. The compact profile is not an export of every stored array.

## Verification

With `NRB_DATA_ROOT` configured:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
```

Artifact checks skip if `data/merged_dataset_v2/` has not been built. Source provenance and sample-value checks additionally require `NRB_DATA_ROOT`. The exporter verifies unique and exact source ID sets, uses explicit ID alignment, checks shapes and numeric types, verifies Parquet values/dtypes and annotation CSVs after writing, checks dictionary order, and verifies selected input hashes remained unchanged during export. Hashes establish file identity, not scientific correctness.

## Data safety

Keep all code changes, generated data, logs, caches, and temporary files inside this repository. The exporter stages new files under `tmp/`, publishes only after validation, rejects output paths outside the project or inside the source tree, and never overwrites an existing export. Do not execute external notebooks or scripts without reviewing their write locations. Existing external results are inputs, not writable output destinations.

Markdown rules and `.gitignore` do not enforce read-only access. For a hard boundary, arrange read-only filesystem access or a read-only copy/snapshot. No filesystem permissions have been changed by this setup.
