import os
import sys
import unittest
from datetime import datetime, timedelta

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
import tests  # Load package init before app so the engine binds to a temp database.

from sqlalchemy import inspect

from app import app as flask_app
from models import LoginRecord, User, db
from services.login_record import LoginRecordService, LoginRecordServiceError
from tests.test_app import TestDatabase


class LoginRecordFailureCountTests(unittest.TestCase):
    def setUp(self) -> None:
        self.database = TestDatabase(flask_app)
        self.database.setup()
        self.now = datetime.utcnow()
        self.user = self._user('lockuser', 'lock@example.com')
        self.other = self._user('otheruser', 'other@example.com')

    def tearDown(self) -> None:
        self.database.teardown()

    def _user(self, name: str, email: str) -> User:
        user = User(name=name, email=email, password='hash', is_email_confirmed=True)
        db.session.add(user)
        db.session.commit()
        return user

    def _record(self, user: User, success: bool, when: datetime, ip: str = '1.2.3.4') -> None:
        db.session.add(LoginRecord(user_id=user.id, ip=ip, success=success, time=when))
        db.session.commit()

    def test_indexes_cover_user_and_ip_lookups(self) -> None:
        names = {index['name'] for index in inspect(db.engine).get_indexes('login_record')}
        self.assertIn('ix_login_record_user_id_id', names)
        self.assertIn('ix_login_record_ip_id', names)
        user_index = next(index for index in inspect(db.engine).get_indexes('login_record')
                          if index['name'] == 'ix_login_record_user_id_id')
        ip_index = next(index for index in inspect(db.engine).get_indexes('login_record')
                        if index['name'] == 'ix_login_record_ip_id')
        self.assertEqual(user_index['column_names'], ['user_id', 'id'])
        self.assertEqual(ip_index['column_names'], ['ip', 'id'])

    def test_counts_consecutive_failures_after_latest_success(self) -> None:
        window = timedelta(hours=1)
        self._record(self.user, False, self.now - timedelta(minutes=40))
        self._record(self.user, True, self.now - timedelta(minutes=30))
        self._record(self.user, False, self.now - timedelta(minutes=20))
        self._record(self.user, False, self.now - timedelta(minutes=10))

        self.assertEqual(LoginRecordService.count_recent_failures_for_user(self.user, window), 2)

    def test_success_outside_window_does_not_end_the_streak(self) -> None:
        window = timedelta(hours=1)
        self._record(self.user, True, self.now - timedelta(hours=3))
        self._record(self.user, False, self.now - timedelta(minutes=20))
        self._record(self.user, False, self.now - timedelta(minutes=5))

        self.assertEqual(LoginRecordService.count_recent_failures_for_user(self.user, window), 2)

    def test_newest_success_counts_as_zero(self) -> None:
        self._record(self.user, False, self.now - timedelta(minutes=20))
        self._record(self.user, True, self.now - timedelta(minutes=5))

        self.assertEqual(
            LoginRecordService.count_recent_failures_for_user(self.user, timedelta(hours=1)),
            0,
        )

    def test_ignores_other_users_and_other_ips(self) -> None:
        window = timedelta(hours=1)
        self._record(self.user, False, self.now - timedelta(minutes=10), ip='1.2.3.4')
        self._record(self.other, False, self.now - timedelta(minutes=9), ip='9.9.9.9')
        self._record(self.user, False, self.now - timedelta(minutes=8), ip='9.9.9.9')

        self.assertEqual(LoginRecordService.count_recent_failures_for_user(self.user, window), 2)
        self.assertEqual(LoginRecordService.count_recent_failures_for_ip('1.2.3.4', window), 1)
        self.assertEqual(LoginRecordService.count_recent_failures_for_ip('9.9.9.9', window), 2)

    def test_requires_user_and_ip(self) -> None:
        with self.assertRaises(LoginRecordServiceError):
            LoginRecordService.count_recent_failures_for_user(None, timedelta(minutes=5))
        with self.assertRaises(LoginRecordServiceError):
            LoginRecordService.count_recent_failures_for_ip(None, timedelta(minutes=5))


if __name__ == '__main__':
    unittest.main()
