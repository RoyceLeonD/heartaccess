"""Match the versioned observation inventory to the source and ZIP registers."""
import json
import unittest
from datasets.lookups.repository import ROOT, inventory
from services.validation.research import verify


class ResearchCatalog(unittest.TestCase):
    def test_all_versions(self):
        for path in (ROOT/'releases').glob('*/manifest.json'):
            manifest = json.loads(path.read_text())
            with self.subTest(version=path.parent.name):
                self.assertEqual(path.parent.name, manifest['version'])
                self.assertEqual(manifest['inputs'], inventory(manifest['version'], manifest['has_grid']))

    def test_research_shards(self):
        self.assertEqual(verify('2026.12.23'), 1213)
        self.assertEqual(verify('2026.12.26'), 1215)

    def test_duckdb_joins(self):
        # DuckDB resolves each read_parquet as the same table name without aliases.
        sql = (ROOT/'datasets/access/views.sql').read_text()
        for line in sql.splitlines():
            if 'read_parquet(' in line:
                self.assertRegex(line, r'\) AS \w+$')
