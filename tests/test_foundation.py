"""Tests that require dependencies but no running PostgreSQL server."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.config import get_database_settings
from app.database.connection import get_connection


ENV = {
    "DB_HOST": "localhost",
    "DB_PORT": "5432",
    "DB_NAME": "hatcherydb",
    "DB_USER": "hatchery_backend",
    "DB_PASSWORD": "secret-with-@-and-'",
}


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.environment = patch.dict(os.environ, ENV, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.root_patch = patch("app.config.REPOSITORY_ROOT", self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)

    def test_password_is_not_in_settings_representation(self):
        settings = get_database_settings()
        self.assertEqual(settings.password, ENV["DB_PASSWORD"])
        self.assertNotIn(ENV["DB_PASSWORD"], repr(settings))

    def test_missing_settings_fail_without_revealing_password(self):
        del os.environ["DB_USER"]
        with self.assertRaisesRegex(ValueError, "DB_USER") as result:
            get_database_settings()
        self.assertNotIn(ENV["DB_PASSWORD"], str(result.exception))

    def test_invalid_ports_fail(self):
        for port in ("abc", "0", "65536"):
            with self.subTest(port=port):
                os.environ["DB_PORT"] = port
                with self.assertRaisesRegex(ValueError, "DB_PORT"):
                    get_database_settings()

    def test_root_dotenv_and_process_environment_precedence(self):
        (self.root / ".env").write_text(
            "DB_HOST=from-file\nDB_NAME=from-file-db\n", encoding="utf-8"
        )
        del os.environ["DB_NAME"]
        settings = get_database_settings()
        self.assertEqual(settings.host, "localhost")
        self.assertEqual(settings.dbname, "from-file-db")

    @patch("app.database.connection.psycopg.connect")
    def test_connection_uses_separate_parameters_and_timeouts(self, connect):
        get_connection()
        self.assertEqual(connect.call_args.kwargs["password"], ENV["DB_PASSWORD"])
        self.assertEqual(connect.call_args.kwargs["connect_timeout"], 5)
        self.assertIn("timezone=UTC", connect.call_args.kwargs["options"])

if __name__ == "__main__":
    unittest.main()
