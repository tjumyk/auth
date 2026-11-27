import os
import sys
import tempfile
import unittest

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
import tests  # Load package init before app so the engine binds to a temp database.

from app import app
from utils.database_url import resolve_database_uri


class TestDatabaseUrl(unittest.TestCase):
    def test_sqlite_relative_uses_instance_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app.root_path = tmp
            app.instance_path = os.path.join(tmp, 'instance')
            with app.app_context():
                resolved = resolve_database_uri('sqlite:///auth.db', app)
            self.assertTrue(resolved.startswith('sqlite:///'))
            self.assertIn('instance', resolved)
            self.assertTrue(resolved.endswith('auth.db') or 'auth.db' in resolved)

    def test_sqlite_absolute_unchanged(self) -> None:
        uri = 'sqlite:////tmp/abs.db'
        with app.app_context():
            self.assertEqual(resolve_database_uri(uri, app), uri)

    def test_postgresql_unchanged(self) -> None:
        uri = 'postgresql://u:p@localhost/db'
        with app.app_context():
            self.assertEqual(resolve_database_uri(uri, app), uri)


if __name__ == '__main__':
    unittest.main()
