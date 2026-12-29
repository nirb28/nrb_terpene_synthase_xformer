import argparse
import csv
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import platform
import tempfile

import numpy as np
import pandas as pd
import pyarrow


PROJECT = Path(__file__).resolve().parents[1]
PROFILE = 'mechanistic_compact_v1'
ANNOTATIONS = 'Datasets/Pass6_Final_PASS_MARTS_with_batch_features.csv'
BASE = 'Datasets/Mechanistic Predictions/Pass6_PASS_MARTS_Mechanistic_Closures.csv'
LABEL_COLUMNS = ['ml_major_precursor', 'ml_major_first_closure', 'ml_major_joint_route']
BASE_METADATA = ['Species', 'Kingdom', 'Substrate_name', 'Uniprot_ID', 'Publication_doi', 'Aminoacid_sequence']
ANNOTATION_METADATA = ['Genbank_ID', 'Enzyme_name', 'Type', 'Class', 'Substrate_marts_ID', 'batch_qc_status']
BASE_LABEL_FIELDS = LABEL_COLUMNS + ['ml_five_route_eligible', 'label_basis', 'n_label_products']
REGIONAL = 'Local_Grid_Residue_Features/pass6_local_residue_7_v1'
ANGULAR = 'Local_Angular_Features/pass6_local_angular_v1'
CSV_BLOCKS = [
    ('sequence_global', 'Global_Sequence_Features/Results/sequence_global.csv', 27),
    ('sequence_dipeptides', 'Global_Sequence_Features/Results/sequence_dipeptides.csv', 400),
    ('esm2', 'Global_Sequence_Features/Results/sequence_esm2_35m.csv', 480),
    ('cavity_size', 'Global_Size+Shape_Features/Results/cavity_size.csv', 4),
    ('cavity_shape', 'Global_Size+Shape_Features/Results/cavity_shape.csv', 7),
    ('depth_electrostatics', 'Global_4DepthBand_Features/Electrostatics/Results/pass6_wall_electrostatics_by_depth.csv', 60),
    ('depth_chemistry', 'Global_4DepthBand_Features/Wall_Chemistry/Results/pass6_wall_chemistry_by_depth.csv', 80),
    ('potential_patches', 'Local_Grid_Electrostatic_Features/low_potential_patch_features.csv', 10),
    ('shape_profiles', 'Local_Grid_Sterics_Features/Results_ShapeProfiles/shape_profiles.csv', 1656),
]
NPZ_BLOCKS = [
    ('regional_composition', f'{REGIONAL}/Regional_and_contacts/regional_wall_residues.npz', 'X_composition', 'marts_ids', 640),
    ('ring_planes', 'Local_aromatics/aromatic_ring_planes_8_12A.npz', 'X', 'marts_id', 1728),
    ('angular_contrast', f'{ANGULAR}/angular_fingerprints.npz', 'contrast_full', 'marts_id', 612),
    ('angular_pose', f'{ANGULAR}/angular_orientation_8_12A.npz', 'ang_pose_deep', 'marts_id', 168),
]
EXCLUDED = {
    'raw_and_legacy_grids': 'Large alternative resolutions; preserve masks, axes and tensors in the original NPZ files for separate experiments.',
    'raw_contacts_and_native_indices': 'Categorical encoding and fold-local probe/pair selection require a separate modeling design; native indices are tracing keys.',
    'regional_top3_and_combined': 'Use composition only in this profile to avoid concatenating overlapping regional alternatives.',
    'angular_structure_and_component_arrays': 'Full contrasts already include structure channels; pose already contains its ring and direction components.',
    'experimental_shape_pinch_and_shape_across': 'Construction and validation are not yet verified; excluded from the initial documented profile.',
    'mesh_geometry': 'Provenance and geometry largely overlap with selected cavity descriptors.',
    'batch_descriptors_in_master': 'Use the dedicated feature tables rather than duplicating batch measurements from annotation tables.',
    'labels_identifiers_and_quality_metadata': 'Stored separately; not predictors.',
    'historical_model_outputs_and_checkpoints': 'Evaluation artifacts are not features; F129 folds are not assigned to the full cohort.',
}


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        columns = next(csv.reader(handle), [])
    if not columns or len(columns) != len(set(columns)):
        raise ValueError(f'{path}: empty header or duplicate column names')
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding='utf-8-sig')


def checked_ids(values):
    ids = pd.Index(values, name='marts_id')
    if len(ids) == 0 or any(not isinstance(value, str) or not value or value != value.strip() for value in ids):
        raise ValueError('IDs must be nonempty, unpadded strings')
    if ids.has_duplicates:
        raise ValueError('duplicate enzyme IDs')
    return ids


def align_rows(frame, key, ids):
    indexed = frame.drop(columns=key).copy()
    indexed.index = checked_ids(frame[key])
    if set(indexed.index) != set(ids):
        missing = sorted(set(ids) - set(indexed.index))[:5]
        extra = sorted(set(indexed.index) - set(ids))[:5]
        raise ValueError(f'ID mismatch: missing={missing}, extra={extra}')
    return indexed.loc[ids]


def clean_numeric(values):
    values = np.asarray(values)
    if values.ndim != 2 or values.dtype.kind not in 'biuf':
        raise ValueError('Features must be a two-dimensional real numeric matrix')
    cleaned = values.copy() if values.dtype.kind == 'f' else values.astype(np.float64)
    infinities = np.isinf(cleaned)
    cleaned[infinities] = np.nan
    return cleaned, {
        'infinities_replaced': infinities.sum(axis=0).tolist(),
        'missing_values': np.isnan(cleaned).sum(axis=0).tolist(),
    }


def validate_output(output, project, source):
    output, project, source = output.resolve(), project.resolve(), source.resolve()
    if not output.is_relative_to(project) or output.is_relative_to(source):
        raise ValueError('Output must be inside the project and outside the external data root')
    if output.exists():
        raise ValueError(f'Output already exists; choose a new version directory: {output}')
    return output


class Builder:
    def __init__(self, root):
        self.root = root.resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError('NRB_DATA_ROOT must be an existing directory')
        self.sources = {}
        self.parts = []
        self.dictionary = []
        self.blocks = []
        base = read_csv(self.source(BASE))
        self.ids = checked_ids(base['f'])
        self.base = align_rows(base, 'f', self.ids)
        if len(self.ids) != 731:
            raise ValueError(f'{PROFILE} requires 731 enzymes, got {len(self.ids)}')
        self.annotations_table = self.table(ANNOTATIONS, 'f')
        for column in ['Species', 'Kingdom', 'Substrate_name', 'Uniprot_ID', 'Publication_doi', 'Aminoacid_sequence']:
            left = self.base[column].replace('null', '').reset_index(drop=True)
            right = self.annotations_table[column].replace('null', '').reset_index(drop=True)
            if not left.equals(right):
                raise ValueError(f'Base and annotation file disagree on {column}')
        if 'batch_qc_status' not in self.annotations_table.columns or not self.annotations_table['batch_qc_status'].eq('PASS').all():
            raise ValueError('Annotation batch QC is not PASS for all rows')

    def source(self, relative):
        path = (self.root / relative).resolve(strict=True)
        if not path.is_relative_to(self.root) or not path.is_file():
            raise ValueError(f'Invalid source file: {relative}')
        if relative not in self.sources:
            self.sources[relative] = {'sha256': sha256(path), 'bytes': path.stat().st_size}
        return path

    def table(self, relative, key='marts_id'):
        return align_rows(read_csv(self.source(relative)), key, self.ids)

    def add(self, block, relative, array, values, descriptors, expected):
        cleaned, stats = clean_numeric(values)
        if cleaned.shape != (len(self.ids), expected) or len(descriptors) != expected:
            raise ValueError(f'{block}: unexpected feature schema {cleaned.shape}')
        columns = []
        for index, descriptor in enumerate(descriptors):
            name = f'{block}__{descriptor.get("source_column", f"{array}__{index:04d}")}'
            columns.append(name)
            self.dictionary.append({
                'feature': name, 'block': block, 'source_file': relative,
                'source_array': array, 'source_flat_index': index,
                'source_shape': json.dumps(list(cleaned.shape)),
                'dtype': str(cleaned.dtype), 'units': '', **descriptor,
                'missing_values': stats['missing_values'][index],
                'infinities_replaced': stats['infinities_replaced'][index],
            })
        frame = pd.DataFrame(cleaned, index=self.ids, columns=columns)
        self.parts.append(frame)
        self.blocks.append({
            'block': block, 'source_file': relative, 'source_array': array,
            'columns': expected, 'missing_values': sum(stats['missing_values']),
            'infinities_replaced': sum(stats['infinities_replaced']),
            'all_missing_columns': int(np.isnan(cleaned).all(axis=0).sum()),
            'constant_finite_columns': int(sum(np.unique(column[np.isfinite(column)]).size == 1 for column in cleaned.T)),
            'zero_rows_without_missing': int((np.isfinite(cleaned).all(axis=1) & (cleaned == 0).all(axis=1)).sum()),
        })
        print(f'{block}: {expected} columns, {self.blocks[-1]["missing_values"]} missing values')

    def features(self):
        for block, relative, expected in CSV_BLOCKS:
            frame = self.table(relative)
            values = frame.replace('', np.nan).apply(pd.to_numeric, errors='raise').to_numpy(dtype=np.float64)
            self.add(block, relative, '', values, [{'source_column': column} for column in frame.columns], expected)
        angular_columns = read_csv(self.source(f'{ANGULAR}/feature_columns.csv'))
        for block, relative, array, key, expected in NPZ_BLOCKS:
            with np.load(self.source(relative), allow_pickle=False) as archive:
                source_ids = checked_ids(archive[key].tolist())
                order = align_rows(pd.DataFrame({key: source_ids, 'position': np.arange(len(source_ids))}), key, self.ids)['position'].to_numpy()
                values = archive[array][order]
                if block == 'regional_composition':
                    names = archive['feature_names'][:expected].tolist()
                    descriptors = [{'source_column': str(name)} for name in names]
                elif block == 'ring_planes':
                    channels = archive['channels'].tolist()
                    axes = [archive[key].tolist() for key in ('x_A', 'y_A', 'z_A')]
                    if tuple(map(len, axes)) != (12, 12, 2) or len(channels) != 6:
                        raise ValueError('Unexpected ring-plane axes')
                    descriptors = []
                    for index in range(expected):
                        channel, x, y, z = np.unravel_index(index, (6, 12, 12, 2))
                        descriptors.append({
                            'channel': channels[channel], 'x_A': axes[0][x], 'y_A': axes[1][y], 'z_A': axes[2][z],
                            'source_indices': json.dumps([int(i) for i in (channel, x, y, z)]),
                            'flatten_order': 'C; channel,x,y,z',
                        })
                else:
                    selected = angular_columns.loc[angular_columns['block'] == array].copy()
                    selected['column_0based'] = pd.to_numeric(selected['column_0based'], errors='raise')
                    selected = selected.sort_values('column_0based')
                    if selected['column_0based'].tolist() != list(range(expected)):
                        raise ValueError(f'{array}: invalid feature dictionary indices')
                    descriptors = selected.drop(columns=['block', 'column_0based']).to_dict('records')
                self.add(block, relative, array, values, descriptors, expected)
        features = pd.concat(self.parts, axis=1)
        if features.columns.has_duplicates:
            raise ValueError('Duplicate merged feature names')
        if len(features.columns) != 5872:
            raise ValueError('Unexpected compact_v1 feature count')
        return features

    def annotations(self):
        labels = self.base[BASE_LABEL_FIELDS].copy()
        for column in ['major_product', 'major_product_yield', 'major_product_mechanism', 'all_products_mechanism', 'major_product_selection_basis', 'n_products', 'n_major_products']:
            labels[f'annotation__{column}'] = self.annotations_table[column]
        if not labels['ml_five_route_eligible'].isin(['0', '1']).all():
            raise ValueError('Unexpected eligibility flags')
        if not labels['ml_five_route_eligible'].eq('1').equals(labels['ml_major_joint_route'].ne('')):
            raise ValueError('Joint-route labels and eligibility disagree')
        metadata = self.base[BASE_METADATA].copy()
        metadata = metadata.join(self.annotations_table[ANNOTATION_METADATA])
        residue = self.table(f'{REGIONAL}/Other/enzyme_index.csv').drop(columns='row_index')
        angular = self.table(f'{ANGULAR}/metadata.csv').drop(columns='row_0based')
        metadata = pd.concat([metadata, residue.add_prefix('residue__'), angular.add_prefix('angular__')], axis=1)
        return labels, metadata

    def write(self, output, csv_export=False):
        output = validate_output(output, PROJECT, self.root)
        features = self.features()
        labels, metadata = self.annotations()
        dictionary = pd.DataFrame(self.dictionary).fillna('')
        report = {
            'rows': len(self.ids), 'feature_columns': len(features.columns),
            'unique_ids': True, 'exact_id_alignment': True,
            'blocks': self.blocks, 'missing_values': sum(block['missing_values'] for block in self.blocks),
            'infinities_replaced': sum(block['infinities_replaced'] for block in self.blocks),
            'all_missing_columns': sum(block['all_missing_columns'] for block in self.blocks),
            'constant_finite_columns': sum(block['constant_finite_columns'] for block in self.blocks),
            'label_counts': {column: labels[column].value_counts(dropna=False).to_dict() for column in ['ml_major_precursor', 'ml_major_first_closure', 'ml_major_joint_route', 'ml_five_route_eligible']},
            'quality_counts': {column: metadata[column].value_counts(dropna=False).to_dict() for column in ['batch_qc_status', 'residue__frame_confident', 'residue__strict_anchor_present', 'angular__has_deep_ring_signal', 'angular__has_deep_direction_signal']},
        }
        temp_root = PROJECT / 'tmp'
        temp_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='merged-', dir=temp_root) as directory:
            stage = Path(directory) / 'dataset'
            stage.mkdir()
            features.reset_index().to_parquet(stage / 'features.parquet', engine='pyarrow', compression='zstd', index=False)
            labels.to_csv(stage / 'labels.csv', index=True, encoding='utf-8', lineterminator='\n')
            metadata.to_csv(stage / 'metadata.csv', index=True, encoding='utf-8', lineterminator='\n')
            dictionary.to_csv(stage / 'feature_dictionary.csv', index=False, encoding='utf-8', lineterminator='\n')
            if csv_export:
                features.to_csv(stage / 'features.csv', index=True, encoding='utf-8', lineterminator='\n')
            restored = pd.read_parquet(stage / 'features.parquet').set_index('marts_id')
            pd.testing.assert_frame_equal(features, restored, check_exact=True)
            for name, frame in [('labels', labels), ('metadata', metadata)]:
                restored = read_csv(stage / f'{name}.csv').set_index('marts_id')
                pd.testing.assert_frame_equal(frame, restored, check_exact=True)
            restored_dictionary = read_csv(stage / 'feature_dictionary.csv')
            if restored_dictionary['feature'].tolist() != features.columns.tolist():
                raise ValueError('Feature dictionary does not match serialized feature order')
            report['parquet_roundtrip_exact'] = True
            report['annotation_csv_roundtrip_exact'] = True
            report['dictionary_order_verified'] = True
            for relative, identity in self.sources.items():
                if sha256(self.root / relative) != identity['sha256']:
                    raise ValueError(f'Source changed during export: {relative}')
            (stage / 'validation_report.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
            artifacts = {path.name: {'sha256': sha256(path), 'bytes': path.stat().st_size} for path in sorted(stage.iterdir())}
            manifest = {
                'profile': PROFILE, 'schema_version': 2,
                'created_utc': datetime.now(timezone.utc).isoformat(),
                'rows': len(self.ids), 'feature_columns': len(features.columns),
                'source_root_env': 'NRB_DATA_ROOT', 'primary_table': BASE, 'row_order': f'{BASE}: f',
                'id_column': 'marts_id', 'blocks': self.blocks, 'sources': self.sources,
                'excluded': EXCLUDED, 'artifacts': artifacts,
                'builder': {'path': Path(__file__).relative_to(PROJECT).as_posix(), 'sha256': sha256(Path(__file__))},
                'environment': {'python': platform.python_version(), 'numpy': np.__version__, 'pandas': pd.__version__, 'pyarrow': pyarrow.__version__},
                'rebuild': {'command': 'python scripts/build_merged_dataset.py', 'csv_export': csv_export, 'output': output.relative_to(PROJECT).as_posix()},
                'transformations': ['Explicit one-to-one ID alignment to master order', 'Prefix feature names with block', 'Preserve NPZ float dtypes; parse numeric CSV predictors as float64', 'Replace positive/negative infinity with NaN and report per feature; preserve existing missingness', 'No learned scaling, imputation, feature selection, dimensionality reduction, or row filtering'],
                'training_cautions': ['marts_id is an identifier, not a predictor', 'Use labels and eligibility for the selected task; metadata is not a predictor table', 'Choose feature blocks and fit preprocessing inside training folds', 'Overlapping representations remain; inclusion is not evidence of predictive value', 'CSV annotations and dictionary are text data, not spreadsheet-safe presentation exports', 'No train/test split is created; historical F129 folds apply to a separate subset'],
            }
            (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2, allow_nan=False) + '\n', encoding='utf-8')
            output.parent.mkdir(parents=True, exist_ok=True)
            stage.rename(output)
        print(f'Created {output}: {len(self.ids)} enzymes, {len(features.columns)} predictors, {len(self.blocks)} blocks')
        return report


def main():
    parser = argparse.ArgumentParser(description=f'Build the ID-aligned {PROFILE} feature dataset without modifying source data.')
    parser.add_argument('--output', type=Path, default=PROJECT / 'data' / 'merged_dataset_v2')
    parser.add_argument('--csv', action='store_true', help='Also export the wide numeric feature table as CSV')
    args = parser.parse_args()
    root = os.environ.get('NRB_DATA_ROOT')
    if not root:
        parser.error('Set NRB_DATA_ROOT to the existing external data directory')
    try:
        source = Path(root).resolve(strict=True)
        output = validate_output(args.output, PROJECT, source)
        Builder(source).write(output, csv_export=args.csv)
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f'Export failed: {error}\n')


if __name__ == '__main__':
    main()
