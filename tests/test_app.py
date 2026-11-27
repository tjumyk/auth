"""Bind the Flask app to a temporary database before ``app`` is imported.

``tests/__init__.py`` calls :func:`load_test_app` when the test package loads.
A test file run directly must import ``tests`` before it imports ``app``.
"""

from __future__ import annotations

import atexit
import os
import sys
import tempfile
import types

from flask import Flask
from flask.ctx import AppContext

from models import db

_PROTECTED_DATABASES: set[str] = set()
_PROTECTED_READY = False
_TEMP_DATABASE_PATH: str | None = None


def load_test_app() -> types.ModuleType:
    """Import ``app`` after pointing ``SQLALCHEMY_DATABASE_URI`` at a temp file.

    A URI already present in ``DB_URL`` or ``SQLALCHEMY_DATABASE_URI`` is left
    unchanged. The open engine must not be ``instance/auth.db``.
    """
    if 'app' in sys.modules:
        app_module = sys.modules['app']
        _remember_application_database(app_module.app)
        _require_temporary_database(app_module.app)
        return app_module

    _ensure_temp_database_env()
    import app as app_module

    _remember_application_database(app_module.app)
    _require_temporary_database(app_module.app)
    return app_module


def assert_test_database(app: Flask) -> None:
    """Raise when the open engine is the application database."""
    _remember_application_database(app)
    _require_temporary_database(app)


def drop_test_tables(app: Flask) -> None:
    """Drop model tables after confirming the engine is a test database."""
    assert_test_database(app)
    db.drop_all()


def is_application_database(database: str) -> bool:
    """Return whether ``database`` is the on-disk application database."""
    if not database or database == ':memory:':
        return False
    actual = os.path.realpath(database)
    if actual in _PROTECTED_DATABASES:
        return True
    return actual.endswith(f'{os.sep}instance{os.sep}auth.db')


def application_database_paths() -> set[str]:
    """Return the application database paths captured at import time."""
    return set(_PROTECTED_DATABASES)


class TestDatabase:
    """Create and drop tables on the test engine inside an app context."""

    def __init__(self, app: Flask) -> None:
        self.app = app
        self._ctx: AppContext | None = None
        self._ready = False

    def setup(self) -> None:
        self._ctx = self.app.app_context()
        self._ctx.push()
        try:
            assert_test_database(self.app)
            db.create_all()
            self._ready = True
        except Exception:
            self.teardown()
            raise

    def teardown(self) -> None:
        try:
            if self._ready:
                db.session.remove()
                drop_test_tables(self.app)
        finally:
            self._ready = False
            ctx = self._ctx
            self._ctx = None
            if ctx is not None:
                ctx.pop()


def _ensure_temp_database_env() -> None:
    global _TEMP_DATABASE_PATH
    if os.environ.get('DB_URL') or os.environ.get('SQLALCHEMY_DATABASE_URI'):
        return
    fd, path = tempfile.mkstemp(prefix='auth-test-', suffix='.db')
    os.close(fd)
    os.environ['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{path}'
    _TEMP_DATABASE_PATH = path
    atexit.register(_remove_temp_database, path)


def _remove_temp_database(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        return


def _remember_application_database(app: Flask) -> None:
    global _PROTECTED_READY
    if _PROTECTED_READY:
        return
    _PROTECTED_DATABASES.add(os.path.realpath(os.path.join(app.instance_path, 'auth.db')))
    _PROTECTED_READY = True


def _require_temporary_database(app: Flask) -> None:
    with app.app_context():
        database = db.engine.url.database or ''
    if is_application_database(database):
        raise RuntimeError(f'refusing to modify the application database at {database}')
