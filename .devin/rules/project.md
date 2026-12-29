---
trigger: always_on
---

# Project instructions

## Workspace boundaries
- Make changes only inside this project repository.
- Treat the external `Seventh Pass (Regeneration)` directory and all descendants as read-only, even when open as another workspace folder.
- Never create, edit, rename, move, or delete files there; do not write documentation, configuration, caches, indexes, logs, temporary files, or results there.
- Do not run external scripts or notebooks in place without checking for writes and redirecting their outputs into this repository.
- Write merged dataset exports under `data/merged_dataset/` (or a new versioned sibling), other generated results under `outputs/`, caches under `.cache/`, and temporary files under `tmp/` in this repository. Create directories only when needed.
- If a task requires modifying external data, stop and request explicit approval.
- These instructions are not filesystem access controls. Do not claim the data is technically write-protected.

## Data access
- Read `docs/DATA.md` before working with external datasets.
- Use the `NRB_DATA_ROOT` environment variable for the external data root; do not hardcode the local absolute path in reusable code.
- Do not silently fall back to another data root or create a missing input directory.
- Inspect targeted listings, metadata, shapes, and small samples before loading large datasets. Avoid recursive scans of the entire data root.
- Do not infer array meanings, units, sample ordering, or identifier alignment from filenames alone.
- Record verified schemas and provenance in `docs/DATA.md`; distinguish observations from assumptions.

## Development
- Read `README.md` for current setup and project status.
- Follow existing code and dependency conventions; do not assume a framework or package manager has been selected.
- Keep reusable logic in source modules rather than duplicating it across notebooks.
- Record input versions, commands, parameters, random seeds, and output locations for reproducible experiments.
- Use Python 3.11–3.13 with `requirements.txt`; the validated local environment is `.venv/`. Run `python -B -m unittest discover -s tests -v` with that environment's Python. See README.md for the exporter command.
- Run relevant available checks after changes and report checks that could not be run.
- Keep these rules short. Add workflow documentation or `.devin/skills/` only when concrete workflows exist.
