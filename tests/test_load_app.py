import os
import sys
import unittest

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
import tests  # Load package init before app so the engine binds to a temp database.

from app import app
from models import db
from tests.test_app import application_database_paths, assert_test_database, is_application_database


class LoadTestAppTests(unittest.TestCase):
    def test_engine_is_a_temporary_database(self) -> None:
        with app.app_context():
            assert_test_database(app)
            database = os.path.realpath(db.engine.url.database or '')

        self.assertTrue(database.endswith('.db'))
        self.assertNotIn(database, application_database_paths())
        self.assertFalse(is_application_database(database))

    def test_application_database_is_protected(self) -> None:
        protected = application_database_paths()
        self.assertTrue(protected)
        for path in protected:
            self.assertTrue(is_application_database(path))
            self.assertTrue(path.endswith(f'{os.sep}instance{os.sep}auth.db'))
