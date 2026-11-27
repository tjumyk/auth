"""Configure the temporary database before any test module imports the app."""

from tests.test_app import load_test_app

load_test_app()
