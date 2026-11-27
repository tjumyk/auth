import os
import sys
import unittest
from unittest.mock import patch

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
import tests  # Load package init before app so the engine binds to a temp database.

from app import app as flask_app
from models import User, db
from passlib.hash import pbkdf2_sha256
from tests.test_app import TestDatabase


class IpCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        flask_app.config['IP_CHECK'] = {
            'url': 'http://gate.example',
            'secret': 'test-secret',
        }
        self.database = TestDatabase(flask_app)
        self.database.setup()
        self.client = flask_app.test_client()
        self.user = User(
            name='ipuser',
            email='ip@example.com',
            password=pbkdf2_sha256.hash('Pass123456'),
            is_email_confirmed=True,
        )
        db.session.add(self.user)
        db.session.commit()

    def tearDown(self) -> None:
        self.database.teardown()

    @patch('api_account.requests.get')
    def test_ip_check_returns_guarded_ports(self, mock_get) -> None:
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = {
            'check_pass': False,
            'guarded_ports': [443, 80],
        }

        with self.client.session_transaction() as sess:
            sess['user_id'] = self.user.id

        response = self.client.get('/api/account/ip-check')
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertFalse(payload['check_pass'])
        self.assertEqual(payload['guarded_ports'], [443, 80])


if __name__ == '__main__':
    unittest.main()
