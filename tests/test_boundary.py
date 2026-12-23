"""Check the public tree before handling any deployment credentials."""
from pathlib import Path
import subprocess
import unittest


class PublicationBoundary(unittest.TestCase):
    def test_tracked_files(self):
        raw = subprocess.check_output(['git', 'ls-files', '-z']).decode().split('\0')
        files = [Path(name) for name in raw if name]
        self.assertIn(Path('CITATION.cff'), files)
        blocked = {'private', 'incoming', 'work', 'nat', 'block', 'build', 'raw', '.openai'}
        extensions = {'.parquet', '.pbf', '.zst', '.xy', '.routes', '.duckdb', '.pem', '.key', '.zip'}
        for path in files:
            self.assertFalse(path.is_symlink(), path)
            self.assertFalse(blocked.intersection(path.parts), path)
            self.assertFalse(path.name.startswith('.env') and path.name != '.env.example', path)
            self.assertNotIn(path.suffix.lower(), extensions, path)
            self.assertLess(path.stat().st_size, 25 * 1024 * 1024, path)
