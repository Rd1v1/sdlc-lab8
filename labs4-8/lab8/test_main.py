"""Offline checks for the current PostgreSQL notes application."""

import unittest
from unittest.mock import patch

import psycopg

from main import app


class NotesTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.origin = {"Origin": "http://localhost"}
        mock_db = patch("main.connect")
        self.connect = mock_db.start()
        self.addCleanup(mock_db.stop)
        self.db = self.connect.return_value.__enter__.return_value

    def test_invalid_requests_do_not_reach_the_database(self):
        for text, origin, status in [
            ("hello", {}, 403),
            ("hello", {"Origin": "http://other.invalid"}, 403),
            ("  ", self.origin, 400),
            ("x" * 241, self.origin, 400),
            ("x" * 5000, self.origin, 413),
        ]:
            with self.subTest(length=len(text), origin=origin):
                response = self.client.post("/notes", data={"body": text}, headers=origin)
                self.assertEqual(response.status_code, status)
        self.connect.assert_not_called()

    def test_text_is_passed_as_a_parameter(self):
        text = "O'Brien " + "я" * 232
        response = self.client.post("/notes", data={"body": text}, headers=self.origin)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["Location"], "/")
        self.db.execute.assert_called_once_with("INSERT INTO notes(body) VALUES (%s)", (text,))

    def test_template_escapes_notes_and_sends_security_headers(self):
        self.db.execute.return_value.fetchall.return_value = [{"body": "<b>text</b>"}]
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"&lt;b&gt;text&lt;/b&gt;", response.data)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])

    def test_health_check_reports_database_outage_without_details(self):
        self.connect.side_effect = psycopg.OperationalError("test database detail")
        with self.assertLogs(app.logger, "ERROR"):
            response = self.client.get("/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json, {"error": "Database unavailable."})


if __name__ == "__main__":
    unittest.main()
