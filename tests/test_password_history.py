import os
import sys
import unittest

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
import tests  # Load package init before app so the engine binds to a temp database.

from passlib.hash import pbkdf2_sha256

from app import app as flask_app
from models import User, UserPasswordHistory, db
from services.password_history import check_password_not_reused, record_password_change
from services.user import UserService, UserServiceError
from tests.test_app import TestDatabase


class PasswordHistoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.database = TestDatabase(flask_app)
        self.database.setup()
        self.user = User(
            name='histuser',
            email='hist@example.com',
            password=pbkdf2_sha256.hash('FirstPass1'),
            is_email_confirmed=True,
        )
        db.session.add(self.user)
        db.session.commit()

    def tearDown(self) -> None:
        self.database.teardown()

    def test_rejects_current_password(self) -> None:
        with self.assertRaises(UserServiceError) as ctx:
            check_password_not_reused(self.user, 'FirstPass1')
        self.assertEqual(ctx.exception.msg, 'password recently used')

    def test_record_password_change_trims_to_three(self) -> None:
        passwords = ['FirstPass1', 'SecondPass2', 'ThirdPass3', 'FourthPass4', 'FifthPass5']
        for pwd in passwords[1:]:
            record_password_change(self.user)
            self.user.password = pbkdf2_sha256.hash(pwd)
        db.session.commit()

        rows = UserPasswordHistory.query.filter_by(user_id=self.user.id).order_by(
            UserPasswordHistory.created_at.desc(),
        ).all()
        self.assertLessEqual(len(rows), 3)
        with self.assertRaises(UserServiceError):
            check_password_not_reused(self.user, 'ThirdPass3')

    def test_force_set_password_enforces_history(self) -> None:
        UserService.force_set_password(self.user, 'SecondPass2')
        db.session.commit()
        with self.assertRaises(UserServiceError):
            UserService.force_set_password(self.user, 'FirstPass1')


if __name__ == '__main__':
    unittest.main()
