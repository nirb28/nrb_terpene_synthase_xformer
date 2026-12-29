import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.build_merged_dataset import align_rows, clean_numeric, read_csv, validate_output


class AlignmentTests(unittest.TestCase):
    def setUp(self):
        self.ids = pd.Index(['enzyme_a', 'enzyme_b'], name='marts_id')

    def test_reorders_using_ids(self):
        frame = pd.DataFrame({'marts_ids': ['enzyme_b', 'enzyme_a'], 'value': [20, 10]})
        result = align_rows(frame, 'marts_ids', self.ids)
        self.assertEqual(result['value'].tolist(), [10, 20])
        self.assertEqual(result.index.tolist(), self.ids.tolist())

    def test_rejects_duplicate_ids(self):
        frame = pd.DataFrame({'id': ['enzyme_a', 'enzyme_a'], 'value': [1, 2]})
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            align_rows(frame, 'id', self.ids)

    def test_rejects_missing_and_extra_ids(self):
        frame = pd.DataFrame({'id': ['enzyme_a', 'enzyme_c']})
        with self.assertRaisesRegex(ValueError, 'ID mismatch'):
            align_rows(frame, 'id', self.ids)

    def test_rejects_blank_or_padded_ids(self):
        for invalid in ['', ' ', None, ' enzyme_b']:
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    align_rows(pd.DataFrame({'id': ['enzyme_a', invalid]}), 'id', self.ids)

    def test_rejects_duplicate_csv_headers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.csv'
            path.write_text('marts_id,value,value\na,1,2\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'duplicate column'):
                read_csv(path)


class NumericTests(unittest.TestCase):
    def test_preserves_nan_and_records_infinities(self):
        values = np.array([[0, np.inf], [np.nan, -np.inf]], dtype=np.float32)
        cleaned, stats = clean_numeric(values)
        self.assertEqual(cleaned.dtype, np.dtype('float32'))
        self.assertEqual(stats['infinities_replaced'], [0, 2])
        self.assertEqual(stats['missing_values'], [1, 2])
        self.assertEqual(cleaned[0, 0], 0)
        self.assertTrue(np.isnan(cleaned[:, 1]).all())
        self.assertTrue(np.isinf(values[0, 1]))

    def test_rejects_nonnumeric_and_nonmatrix_arrays(self):
        for values in [np.array([['a']]), np.zeros((2, 2, 2)), np.array([[1 + 2j]])]:
            with self.subTest(shape=values.shape):
                with self.assertRaises(ValueError):
                    clean_numeric(values)


class OutputSafetyTests(unittest.TestCase):
    def test_accepts_new_project_local_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            source = project / 'external'
            source.mkdir()
            output = project / 'data' / 'merged_dataset'
            self.assertEqual(validate_output(output, project, source), output.resolve())

    def test_rejects_external_source_and_existing_destinations(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / 'project'
            project.mkdir()
            source = project / 'external'
            source.mkdir()
            existing = project / 'existing'
            existing.mkdir()
            for output in [Path(directory) / 'outside', source / 'merged', existing]:
                with self.subTest(output=output):
                    with self.assertRaises(ValueError):
                        validate_output(output, project, source)


if __name__ == '__main__':
    unittest.main()
