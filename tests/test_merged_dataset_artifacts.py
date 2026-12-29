import json
import os
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

from scripts.build_merged_dataset import CSV_BLOCKS, NPZ_BLOCKS, PROFILE, PROJECT, read_csv, sha256


@unittest.skipUnless((PROJECT / 'data/merged_dataset_v2/manifest.json').is_file(), 'Build merged_dataset_v2 to run artifact checks')
class ArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = PROJECT / 'data/merged_dataset_v2'
        cls.features = pd.read_parquet(cls.root / 'features.parquet').set_index('marts_id')
        cls.dictionary = read_csv(cls.root / 'feature_dictionary.csv')
        cls.manifest = json.loads((cls.root / 'manifest.json').read_text(encoding='utf-8'))
        cls.report = json.loads((cls.root / 'validation_report.json').read_text(encoding='utf-8'))

    def test_shape_ids_numeric_types_and_dictionary_order(self):
        self.assertEqual(self.features.shape, (731, 5872))
        self.assertFalse(self.features.index.has_duplicates)
        self.assertFalse(self.features.columns.has_duplicates)
        self.assertEqual(self.dictionary['feature'].tolist(), self.features.columns.tolist())
        self.assertTrue(all(dtype.kind in 'biuf' for dtype in self.features.dtypes))
        self.assertFalse(np.isinf(self.features.to_numpy()).any())
        self.assertEqual(len(self.manifest['blocks']), 13)
        self.assertEqual(self.manifest['profile'], PROFILE)
        self.assertEqual(self.manifest['primary_table'], 'Datasets/Mechanistic Predictions/Pass6_PASS_MARTS_Mechanistic_Closures.csv')
        self.assertNotIn('major_product', self.manifest['primary_table'])

    def test_annotations_are_separate_and_aligned(self):
        for name in ['labels', 'metadata']:
            table = read_csv(self.root / f'{name}.csv').set_index('marts_id')
            self.assertEqual(table.index.tolist(), self.features.index.tolist())
        labels = read_csv(self.root / 'labels.csv')
        self.assertEqual(int(labels['ml_five_route_eligible'].eq('1').sum()), 352)
        self.assertEqual(int(labels['ml_major_joint_route'].ne('').sum()), 352)
        self.assertFalse(any('ml_major_' in column for column in self.features.columns))
        self.assertFalse(any(column in self.features.columns for column in ['ml_five_route_eligible', 'label_basis', 'n_label_products']))
        metadata = read_csv(self.root / 'metadata.csv')
        self.assertEqual(metadata['batch_qc_status'].tolist(), ['PASS'] * 731)
        self.assertEqual(metadata['Aminoacid_sequence'].str.len().min(), 295)

    def test_missingness_matches_dictionary_and_report(self):
        counts = self.features.isna().sum()
        self.assertEqual(int(counts.sum()), self.report['missing_values'])
        self.assertEqual(counts.tolist(), self.dictionary['missing_values'].astype(int).tolist())
        self.assertEqual(self.report['infinities_replaced'], 0)
        self.assertEqual(int(self.features.nunique(dropna=True).eq(1).sum()), self.report['constant_finite_columns'])

    def test_artifact_and_builder_hashes(self):
        for name, identity in self.manifest['artifacts'].items():
            with self.subTest(name=name):
                self.assertEqual(sha256(self.root / name), identity['sha256'])
                self.assertEqual((self.root / name).stat().st_size, identity['bytes'])
        self.assertEqual(sha256(PROJECT / self.manifest['builder']['path']), self.manifest['builder']['sha256'])

    @unittest.skipUnless(os.environ.get('NRB_DATA_ROOT'), 'Set NRB_DATA_ROOT to check source provenance')
    def test_source_hashes(self):
        root = Path(os.environ['NRB_DATA_ROOT'])
        for relative, identity in self.manifest['sources'].items():
            with self.subTest(source=relative):
                self.assertEqual(sha256(root / relative), identity['sha256'])

    @unittest.skipUnless(os.environ.get('NRB_DATA_ROOT'), 'Set NRB_DATA_ROOT to compare source feature values')
    def test_representative_rows_match_each_source_block_exactly(self):
        root = Path(os.environ['NRB_DATA_ROOT'])
        sample_ids = self.features.index[[0, len(self.features) // 2, len(self.features) - 1]]
        for block, relative, _ in CSV_BLOCKS:
            with self.subTest(block=block):
                source = read_csv(root / relative).set_index('marts_id').loc[sample_ids]
                expected = source.replace('', np.nan).apply(pd.to_numeric, errors='raise').to_numpy(dtype=np.float64)
                expected[np.isinf(expected)] = np.nan
                columns = self.dictionary.loc[self.dictionary['block'].eq(block), 'feature']
                np.testing.assert_allclose(self.features.loc[sample_ids, columns].to_numpy(), expected, rtol=0, atol=0, equal_nan=True)
        for block, relative, array, key, _ in NPZ_BLOCKS:
            with self.subTest(block=block), np.load(root / relative, allow_pickle=False) as archive:
                source_ids = archive[key].tolist()
                positions = [source_ids.index(value) for value in sample_ids]
                expected = archive[array][positions].copy()
                expected[np.isinf(expected)] = np.nan
                columns = self.dictionary.loc[self.dictionary['block'].eq(block), 'feature']
                np.testing.assert_allclose(self.features.loc[sample_ids, columns].to_numpy(), expected, rtol=0, atol=0, equal_nan=True)


if __name__ == '__main__':
    unittest.main()
