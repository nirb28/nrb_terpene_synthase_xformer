# External data guide

## Access contract

The external data tree is a read-only input source, including all existing results, scripts, and notebooks. Keep this guide and all new artifacts in the code repository. Do not add configuration or agent rules to the data directory.

- Configuration variable: `NRB_DATA_ROOT`.
- Current machine location: `D:\ds\sync\gdrive_ds\.shortcut-targets-by-id\1Pooav0zQcAGcGLmfYpIINxeyiE2zuBrV\Seventh Pass (Regeneration)`.
- Configuration example: see the repository [README](../README.md#configure-external-data-access).
- Merged dataset exports: repository-local `data/merged_dataset/` or a new versioned sibling; other new results: repository-local `outputs/`, never external `Results_*` directories.
- New caches and temporary files: repository-local `.cache/` and `tmp/`.

The location is under a Google Drive shortcut path. The inspected inputs were readable, but this does not establish offline availability for every file. Instructions are not filesystem write protection.

## Inspection scope

Inspected on 2026-12-26 using directory listings, CSV parsing, selected READMEs/manifests, and NPZ array headers. Small fixed-width ID arrays were read to check alignment. The structure archive directory was listed without extraction. No external scripts/notebooks were executed, no pickle data was loaded, and external files were not modified.

The initial inventory did not scan numerical arrays. The later `compact_v1` export scanned its selected numeric blocks for missing values, infinities, constant columns, and zero rows, and computed selected source hashes. Other arrays, outliers, source-generating calculations, and historical model performance remain unvalidated. Documentation claims are distinguished below from directly inspected counts and shapes.

## Primary training table and labels

### Authoritative base file

**Use `Datasets/Mechanistic Predictions/Pass6_PASS_MARTS_Mechanistic_Closures.csv` as the primary table for mechanistic prediction.** This is the user-designated source of enzyme rows, prediction targets, and task eligibility. The other feature files listed below are additional inputs joined to this table, not alternative sources of mechanistic labels. All source paths in this guide are relative to `NRB_DATA_ROOT`.

The base file has 731 rows and 25 columns with 731 unique enzyme IDs in `f`. It includes the amino-acid sequence, species/taxonomy, substrate name, UniProt/publication information, stored batch descriptors, and these target/label fields:

| Field | Role | Nonempty values / counts |
| --- | --- | --- |
| `ml_major_precursor` | Precursor prediction target | farnesyl 208; nerolidyl 145; blank 378 |
| `ml_major_first_closure` | First-closure prediction target | 1,10: 220; 1,11: 90; 1,6: 56; blank 365 |
| `ml_major_joint_route` | Joint-route prediction target | farnesyl_1,10: 122; farnesyl_1,11: 85; nerolidyl_1,10: 85; nerolidyl_1,6: 56; nerolidyl_1,11: 4; blank 379 |
| `ml_five_route_eligible` | Five-route task eligibility, not a predictor | 1: 352; 0: 379 |
| `label_basis` | Label provenance, not a predictor | explicit_major_label 498; max_numeric_yield 195; all_reported_products 38 |
| `n_label_products` | Label-construction metadata, not a predictor | Retain for traceability |

These are stored label assignments, not independently verified mechanisms. Choose the target explicitly, then apply its eligibility/nonmissing-label criteria. Do not train on missing labels or use another target column as an input for the same mechanistic-prediction experiment. Feature availability for 731 enzymes does not imply that all 731 are labeled for every task.

### How additional features are joined

1. Start with the mechanistic base table and normalize its `f` column to `marts_id` in derived outputs.
2. Join CSV feature tables using their `marts_id` column. For NPZ files, use the stored `marts_id` or `marts_ids` array, not implicit row positions.
3. Require unique IDs and verify ID coverage before joining. Reorder each block explicitly to the base table's enzyme order; do not silently drop enzymes with an inner join.
4. Keep targets/eligibility/provenance separate from predictor columns. Use the dedicated feature exports rather than automatically treating every numeric column in the base table as a predictor or duplicating its batch measurements.
5. Use the CSV and NPZ input registers below. Notebooks, scripts, manifests, checkpoints, and saved model results are not additional training rows or target sources.

### Supplementary annotations and raw structures

`Datasets/Pass6_Final_PASS_MARTS_with_batch_features.csv` is a supplementary annotation/provenance file, **not the primary training or mechanistic-label table**. It has 731 rows, 46 columns, and unique `f` IDs whose set and order match the mechanistic base file. It supplies extra product structures, yields, mechanism references, and annotations when explicitly needed. Product/mechanism-derived fields must not become automatic predictors.

- All 731 rows have `batch_qc_status = PASS` and `Class = 1`.
- There are 731 distinct amino-acid sequences, lengths 295–979 residues.
- Types: 433 sesquiterpene (`sesq`), 163 monoterpene (`mono`), 125 diterpene (`di`), 7 sesterterpene (`sester`), and 3 hemiterpene (`hemi`).
- Product and mechanism fields can contain multiple semicolon-separated entries. Some yields are text such as `major`, not numeric percentages.

`Datasets/Pass6_Residue_Inputs_731.zip` is a raw structure archive, not a feature table required to load already-generated feature exports. It contains 1,464 files: 731 PDB structures, 731 per-enzyme NPZ files named `*_active_site_watertight_electrostatic_data.npz`, one CSV, and one JSON. Total uncompressed size from archive metadata is about 313 MB. Per-enzyme contents were not validated; no extraction is needed to inspect archive metadata.

**Dataset versions:** the earlier `data/merged_dataset/` export remains as the initial `compact_v1` artifact and used the supplementary annotation file for row order/annotations. The current exporter uses this primary-table convention and creates `data/merged_dataset_v2/` by default. During export it also checks that shared ID, sequence, taxonomy, substrate, UniProt, and publication metadata agree between the two tables, treating the literal `null` in annotations as missing. The older export is retained, not overwritten.

## CSV feature files to use

These nine files are additional predictor sources, all included in the current `mechanistic_compact_v1` merged dataset. Each has 731 rows and a `marts_id` column; dimensions below exclude the ID. Use the specific final CSVs listed here, usually under `Results/`, rather than ingesting every CSV indiscriminately.

| Relative file path | Feature columns | Feature group |
| --- | ---: | --- |
| `Global_Sequence_Features/Results/sequence_global.csv` | 27 | Length, amino-acid fractions, grouped residue fractions, mean hydropathy |
| `Global_Sequence_Features/Results/sequence_dipeptides.csv` | 400 | Dipeptide fractions |
| `Global_Sequence_Features/Results/sequence_esm2_35m.csv` | 480 | ESM-2 embedding columns |
| `Global_Size+Shape_Features/Results/cavity_size.csv` | 4 | Volume, surface area, physical wall area, area/volume ratio |
| `Global_Size+Shape_Features/Results/cavity_shape.csv` | 7 | Sphericity, hull solidity, surface/hull ratios, wall spread ratios |
| `Global_4DepthBand_Features/Electrostatics/Results/pass6_wall_electrostatics_by_depth.csv` | 60 | Total, protein, and Mg/PPi potentials: five statistics across four depth bands |
| `Global_4DepthBand_Features/Wall_Chemistry/Results/pass6_wall_chemistry_by_depth.csv` | 80 | Twenty amino-acid channels across four depth bands |
| `Local_Grid_Electrostatic_Features/low_potential_patch_features.csv` | 10 | Potential/depth statistics and low-potential patch descriptors |
| `Local_Grid_Sterics_Features/Results_ShapeProfiles/shape_profiles.csv` | 1,656 | Section widths, offsets, spans, and asymmetries |

Their unique IDs and inspected stored order match the primary mechanistic table. `Global_Size+Shape_Features/Results/mesh_geometry.csv` is a supplementary 731-row, 12-column provenance/geometry table using `id`, not selected for `compact_v1`; its ID correspondence was not checked by the initial alignment pass.

Depth column labels include `z_lt4`, `z_4_8`, `z_8_12`, and `z_ge12`. Consult each generating workflow for exact endpoint conventions; the regional residue documentation uses explicitly stated, potentially different inequalities.

## NPZ feature files and selected arrays

These are the 15 identified final NPZ feature files, not checkpoint chunks. All carry 731 unique IDs whose inspected set and order match the primary mechanistic table. Most use `marts_id`; the three regional/contact files use `marts_ids`. Join explicitly by IDs regardless of the observed matching order. Load with `allow_pickle=False` and select named arrays rather than treating every stored array as a predictor.

**Compact** means the named array is already used in `mechanistic_compact_v1`. **Additional** means the file is an available feature source for a separately specified spatial/contact experiment, not included in the current merged table. **Deferred** means construction/validation still needs verification. Additional/deferred files are not silently added by this documentation change.

| Relative file path | Predictor arrays / interpretation | Current selection |
| --- | --- | --- |
| `Local_Grid_Sterics_Features/Results_Occupancy/occupancy.npz` | Occupancy grids; retain corresponding axes/frame metadata | Additional |
| `Local_Grid_Sterics_Features/Results_Clearance/clearance.npz` | Clearance/margin grids; retain support and sign conventions | Additional |
| `Local_Grid_Electrostatic_Features/interior_potential_1A.npz` | `potential_kT_e` with `cavity_mask` | Additional |
| `Local_Grid_Electrostatic_Features/interior_potential_3A.npz` | `mean_potential_kT_e` and benchmark/support arrays | Additional |
| `Local_Grid_Residue_Features/pass6_local_residue_7_v1/Grid/residue_identity.npz` | `wall_AA_s2_g1.5`, with support/area grids | Additional |
| `Local_Grid_Residue_Features/pass6_local_residue_7_v1/Grid/aromatic_identity.npz` | `wall_aromatic_AA` | Additional |
| `Local_Grid_Residue_Features/pass6_local_residue_7_v1/Grid/chemical_properties.npz` | `wall_chemical_properties` | Additional |
| `Local_Grid_Residue_Features/pass6_local_residue_7_v1/Grid/sidechain_direction.npz` | `sidechain_direction` | Additional |
| `Local_Grid_Residue_Features/pass6_local_residue_7_v1/Regional_and_contacts/regional_wall_residues.npz` | `X_composition`; `X_top3`/`X_area_and_rank` are alternative representations | Compact: `X_composition` only |
| `Local_Grid_Residue_Features/pass6_local_residue_7_v1/Regional_and_contacts/native_contact_probes.npz` | Categorical contact quartets with geometric/missingness context | Additional; fold-local probe selection required |
| `Local_Grid_Residue_Features/pass6_local_residue_7_v1/Regional_and_contacts/region_pairs.npz` | Categorical anchor/partner quartets | Additional; fold-local pair selection required |
| `Local_aromatics/aromatic_ring_planes_8_12A.npz` | `X` | Compact |
| `Local_Angular_Features/pass6_local_angular_v1/angular_fingerprints.npz` | `contrast_full`; other arrays are alternate/component representations | Compact: `contrast_full` only |
| `Local_Angular_Features/pass6_local_angular_v1/angular_orientation_8_12A.npz` | `ang_pose_deep`; ring/direction arrays are its components | Compact: `ang_pose_deep` only |
| `Local_Experimental_Features/Pass6_Local_Experimental_v1.npz` | `shape_pinch`, `shape_across` | Deferred; not in current merged table |

### Supporting files, not standalone predictor tables

- `Local_Grid_Residue_Features/pass6_local_residue_7_v1/Other/enzyme_index.csv`: ID/row mapping, frame and anchor flags; retained as quality metadata.
- `Local_Grid_Residue_Features/pass6_local_residue_7_v1/Grid/Other/metadata.csv`: frame transforms, support/provenance, and quality information.
- `Local_Grid_Residue_Features/pass6_local_residue_7_v1/Regional_and_contacts/Other/README_features.txt`: regional/contact data dictionary.
- `Local_Angular_Features/pass6_local_angular_v1/feature_columns.csv`: angular feature-column definitions, not enzyme rows.
- `Local_Angular_Features/pass6_local_angular_v1/metadata.csv`: angular support and signal-availability flags.
- Manifests and READMEs define schemas/provenance; `_checkpoints/` directories and `Model_Training/` outputs are not predictor inputs.

## Local feature interpretation

### Sterics

- `Local_Grid_Sterics_Features/Results_Occupancy/occupancy.npz`: `inside_1A` has shape `(731, 32, 32, 32)`; `occupancy_2A` and `occupancy_smoothed_2A` have shape `(731, 16, 16, 16)`. Also contains legacy grids, coordinate axes, per-enzyme origins/rotations, and aligned Mg/PPi coordinates. Do not mix legacy and wide grids solely by array size.
- `Local_Grid_Sterics_Features/Results_Clearance/clearance.npz`: boundary, wall, cap, and protein clearance/margin/support arrays. Fine grids have shape `(731, 32, 32, 32)` and coarse grids `(731, 16, 16, 16)`. Most measurements are float32; `protein_support_1A` is boolean. Exact sign/masking conventions require checking the generating notebook before use.
- `Local_Grid_Sterics_Features/Results_ShapeProfiles/shape_profiles.csv`: 731 rows, ID plus 1,656 columns describing sections, widths, offsets, spans, and asymmetries.

### Electrostatics

- `Local_Grid_Electrostatic_Features/interior_potential_1A.npz`: `potential_kT_e` and `cavity_mask`, each `(731, 24, 24, 24)`.
- `Local_Grid_Electrostatic_Features/interior_potential_3A.npz`: mean potential, support/count arrays, and a benchmark feature, each `(731, 8, 8, 8)`.
- `Local_Grid_Electrostatic_Features/low_potential_patch_features.csv`: ID plus 10 columns summarizing depth-band potential and low-potential patch size, count, depth, and fractions.

Keep masks/support alongside potential values. A zero or unsupported cell should not automatically be interpreted as a physical zero potential.

### Residue grids

Location: `Local_Grid_Residue_Features/pass6_local_residue_7_v1/Grid/`.

| File | Main array | Shape |
| --- | --- | --- |
| `residue_identity.npz` | `wall_AA_s2_g1.5` | `(731, 20, 12, 12, 8)` |
| `aromatic_identity.npz` | `wall_aromatic_AA` | `(731, 4, 12, 12, 8)` |
| `chemical_properties.npz` | `wall_chemical_properties` | `(731, 10, 12, 12, 8)` |
| `sidechain_direction.npz` | `sidechain_direction` | `(731, 4, 12, 12, 8)` |

According to `Grid/Other/manifest.json`, axes are enzyme, channel, x, y, inward z; spacing is 2 Å with Gaussian width 1.5 Å. x/y centers run from -11 to 11 Å and z centers from 1 to 15 Å. The origin is the centroid of three Mg ions, with Mg/PPi-based orientation. Artificial wall caps are excluded from residue assignment.

The aromatic channels are F/Y/W/H. Chemical properties are a fixed projection of residue identity, so these are related representations, not independent measurements. Side-chain channels contain x/y/z direction and a wall-ownership fraction.

`Other/enzyme_index.csv` and `Grid/Other/metadata.csv` verify 628 confident frames and 103 non-confident frames, despite all 731 rows having batch PASS status. The residue manifest/README reports 720 enzymes with a fully exposed triplet anchor; all rows are retained.

### Regional residues and contacts

Location: `Local_Grid_Residue_Features/pass6_local_residue_7_v1/Regional_and_contacts/`.

- `regional_wall_residues.npz`: 32 regions, documented as four depth bands by eight angular directions. Includes areas, residue fractions, ranked contributors, and neighbor identities. Ready-made matrices: `X_composition` `(731, 640)`, `X_top3` `(731, 1920)`, `X_area_and_rank` `(731, 2560)`.
- `native_contact_probes.npz`: 340 candidate offsets; `aa_codes` `(731, 340, 4)` represents preceding/central/following/partner residue categories.
- `region_pairs.npz`: `aa_codes` `(731, 65, 32, 4)` represents 65 anchor definitions against 32 partner regions.
- The dictionary is in `Regional_and_contacts/Other/README_features.txt`. Residue codes 0–19 index `ACDEFGHIKLMNPQRSTVWY`; -1 means missing. Native indices are tracing keys, not quantitative predictors. Missing partner distances may be infinite by design.
- Offset/pair selection and learned dimensionality reduction must happen within training folds.

### Aromatic ring planes

`Local_aromatics/aromatic_ring_planes_8_12A.npz`: `X` `(731, 1728)`, reshapeable to `(731, 6, 12, 12, 2)` per the accompanying README. Describes pooled aromatic plane orientations at 8–12 Å depth, not which aromatic amino acid supplied each ring.

The compact export independently confirmed that `X` has finite values and no all-zero enzyme rows. Historical verification on 129 benchmark rows is reported in the source README but was not independently recomputed. Ring planes alone do not establish carbocation interactions or interaction energies.

### Angular features

Location: `Local_Angular_Features/pass6_local_angular_v1/`.

- `angular_fingerprints.npz`: `fingerprint` `(731, 6, 12, 17)`, `contrast_structure` `(731, 432)`, `contrast_full` `(731, 612)`, and support arrays.
- `angular_orientation_8_12A.npz`: `ring_xyz_deep` `(731, 72)`, `ang_dir_deep` `(731, 96)`, and combined `ang_pose_deep` `(731, 168)`.
- The manifest describes opposite-wedge contrasts in the Mg/PPi frame; structure-only versus full channels distinguish geometry/orientation from added chemistry/potential channels.
- The manifest flags missing deep-ring signal for `marts_E01051` and `marts_E01092`. This is specific to the angular representation, not proof that the separate ring-plane block is missing those rows.
- `feature_columns.csv` documents 1,212 columns across the three named contrast/pose blocks; `metadata.csv` records support and signal availability per enzyme.

### Experimental features

`Local_Experimental_Features/Pass6_Local_Experimental_v1.npz`: `shape_pinch` `(731, 576)` and `shape_across` `(731, 4320)`, both float32. Exact feature construction and validation remain unverified. The folder name does not establish that these are experimental laboratory measurements.

## Existing model artifacts

`Model_Training/` holds Stage 1 and Stage 2 notebooks plus saved results. The inspected results are under `standard/F129/Compact/`, not a 731-enzyme evaluation.

- Stage 1's inspected block manifest describes single-block signal for C1–C10 versus C1–C11 and a 129-row cohort.
- Stage 2's `design.json` records protocol S2.1, frozen 60% GraphPart grouping, five outer folds, four grouped inner folds, and Ridge/RBF SVM/XGBoost candidates.
- Stage 2's `planned_rows.csv` lists 14 combinations covering sequence, global geometry, depth features, sterics, electrostatics, and residue representations.
- Frozen folds, identity tables, split audits, comparison artifacts, and per-block/combination results are present. Their performance and leakage controls have not been independently audited.
- Do not equate 731 feature rows, 352 five-route-eligible labels, and the F129 historical benchmark. The exact historical subset-selection rule still needs verification before reproducing that benchmark.

## Compact merged dataset: `mechanistic_compact_v1`

The current generated dataset is `data/merged_dataset_v2/`. It contains 731 rows and 5,872 predictors plus the `marts_id` key in `features.parquet`. It is a selected compact profile using the mechanistic-closures CSV as the primary table, not a concatenation of every stored array. Its 13 blocks are unchanged from the first export:

| Block | Columns |
| --- | ---: |
| Global sequence properties | 27 |
| Sequence dipeptides | 400 |
| ESM-2 embedding | 480 |
| Cavity size | 4 |
| Cavity shape | 7 |
| Depth-band electrostatics | 60 |
| Depth-band chemistry | 80 |
| Low-potential patches | 10 |
| Shape profiles | 1,656 |
| Regional `X_composition` | 640 |
| Ring-plane `X` | 1,728 |
| Angular `contrast_full` | 612 |
| Angular `ang_pose_deep` | 168 |

Large raw/legacy grids, raw categorical contact/probe arrays, native indices, regional top3/combined alternatives, duplicate angular component blocks, unverified experimental shape blocks, mesh provenance, duplicate master batch descriptors, and model artifacts are excluded. Some selected representations still overlap; block inclusion is not evidence of independent signal or improved prediction.

Labels and product/selection annotations are in `labels.csv`; identity, sequence, taxonomy, substrate context, and quality/support flags are in `metadata.csv`. Neither file is a predictor table. Every output uses the primary mechanistic table's ID order, with one-to-one alignment checked explicitly for each selected input. No rows are filtered, including non-confident frames and missing anchors.

`feature_dictionary.csv` contains ordered names, source files/arrays/column indices, dtypes, missing/infinity counts, and available ring/angular geometry descriptors. Blank units mean no independent unit annotation was assigned; consult the source column/channel definitions. Ring-plane flattened indices use C order on `(channel, x, y, z)` with shape `(6, 12, 12, 2)`. The selected NPZ training matrices were already two-dimensional; raw grids were not flattened.

The `merged_dataset_v2` build found 2,520 missing predictor values, all in depth-band electrostatics, no infinite values, no all-missing columns, and two constant shape-profile columns. Missingness is preserved. No selected block has an entirely zero, fully observed enzyme row. No learned preprocessing or constant-column removal was applied. Existing normalization in source representations remains unchanged.

`metadata.csv` in v2 draws shared identity fields from the primary mechanistic table and supplementary-only fields from the annotation table. `labels.csv` retains target/provenance fields and prefixes supplementary product/selection annotations with `annotation__`. The previous `data/merged_dataset/` remains a `compact_v1` artifact; use `data/merged_dataset_v2/` unless intentionally comparing versions.

The manifest records selected input/output hashes, block selection/exclusions, environment, builder identity, and transformations. The validation report records counts and exact Parquet/annotation round trips. Tests additionally check artifact integrity and, when `NRB_DATA_ROOT` is set, source hashes and representative rows from every block. The exporter stages files in project-local `tmp/`, publishes only after checks, and refuses to overwrite any existing destination. Generated dataset folders are ignored by Git.

See the repository [README](../README.md) for installation, export/rebuild commands, tests, and a five-route task loading example. `--csv` optionally adds a wide feature CSV to a new export. No training split or model is created by the exporter.

## Practical cautions and remaining checks

1. Use `Datasets/Mechanistic Predictions/Pass6_PASS_MARTS_Mechanistic_Closures.csv` as the primary training table. Join its `f` to feature `marts_id`/`marts_ids` and validate one-to-one correspondence. If supplementary `mesh_geometry.csv` is used, check its `id` separately.
2. Apply task-specific eligibility and report class counts. One joint-route class has only four rows.
3. Inspect masks, support, missing anchors, and low-confidence frames before modeling; batch PASS is not a universal guarantee.
4. Preserve grid axes, coordinate frames, resolutions, and depth conventions. Not every local block uses the same grid.
5. Some residue READMEs/manifests refer to metadata paths before its organization into `Other/` directories. Resolve actual paths rather than trusting old relative locations verbatim.
6. `_checkpoints/` folders contain intermediate chunks; do not concatenate them with final exports as extra enzymes.
7. Use sequence-aware held-out splits and fit feature selection, scaling, and projections within training folds. Avoid target-derived predictors.
8. Before training, validate numeric finiteness/missingness and masks for the selected block, verify source versions, and inspect the relevant generating notebook without executing it in the external tree.
9. For new results, record input identity, commands, parameters, random seeds, environment, and repository-local output location. Do not hash or load the entire collection without a task-specific need.
