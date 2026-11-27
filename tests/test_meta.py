import os
import sys
import unittest

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
import tests  # Load package init before app so the engine binds to a temp database.

from app import app as flask_app


class MetaTimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = flask_app.test_client()

    def test_meta_time_returns_unix_timestamp(self) -> None:
        response = self.client.get('/api/meta/time')
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertIsInstance(payload, dict)
        self.assertIn('unix_time', payload)
        self.assertIsInstance(payload['unix_time'], float)
        self.assertGreater(payload['unix_time'], 0)
