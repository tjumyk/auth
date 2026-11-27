import os
import sys
import unittest

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
import tests  # Load package init before app so the engine binds to a temp database.

from app import app as flask_app, init_db
from models import Group, User
from services.user import UserService
from tests.test_app import TestDatabase


class InitDbTests(unittest.TestCase):
    def setUp(self) -> None:
        self.database = TestDatabase(flask_app)
        self.database.setup()

    def tearDown(self) -> None:
        self.database.teardown()

    def test_init_db_is_idempotent(self) -> None:
        runner = flask_app.test_cli_runner()
        admin_config = flask_app.config['ADMIN']

        first = runner.invoke(init_db)
        self.assertEqual(first.exit_code, 0, first.output)
        user_count_after_first = User.query.count()
        group_count_after_first = Group.query.count()

        second = runner.invoke(init_db)
        self.assertEqual(second.exit_code, 0, second.output)
        self.assertEqual(User.query.count(), user_count_after_first)
        self.assertEqual(Group.query.count(), group_count_after_first)

        admin_user = UserService.get_by_name(admin_config['name'])
        self.assertIsNotNone(admin_user)
        admin_group = Group.query.filter_by(name='admin').one()
        self.assertIn(admin_group, admin_user.groups)
