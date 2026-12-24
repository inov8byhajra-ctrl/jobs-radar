"""A failed email must turn the run red, not pass silently."""

import smtplib
import sqlite3

import pytest

import main
from deliver import email_digest
from deliver.email_digest import DeliveryError


@pytest.fixture
def offline_pipeline(monkeypatch, tmp_path):
    """main.main() with no network, no .env and no real database."""
    monkeypatch.setattr(main, "load_dotenv", lambda: None)
    monkeypatch.setattr(main, "setup_logging", lambda: None)
    monkeypatch.setattr(main, "get_connection",
                        lambda: sqlite3.connect(tmp_path / "test.db"))
    monkeypatch.setattr(main, "SOURCES", {"remotive": lambda: []})
    monkeypatch.setattr(main, "run_gold", lambda conn: None)
    monkeypatch.setenv("EMAIL_ADDRESS", "me@example.com")
    monkeypatch.setenv("EMAIL_APP_PASSWORD", "fake")


def fail_to_send(conn):
    raise DeliveryError("Gmail said no")


def test_failed_email_gives_exit_code_1(offline_pipeline, monkeypatch):
    monkeypatch.setattr(main, "send_top_jobs", fail_to_send)
    assert main.main() == 1


def test_sent_email_gives_exit_code_0(offline_pipeline, monkeypatch):
    monkeypatch.setattr(main, "send_top_jobs", lambda conn: 0)
    assert main.main() == 0


def test_missing_email_settings_is_a_skip_not_a_failure(offline_pipeline, monkeypatch):
    monkeypatch.delenv("EMAIL_APP_PASSWORD")
    monkeypatch.setattr(main, "send_top_jobs", fail_to_send)  # must not be called
    assert main.main() == 0


def test_closed_connection_error_mentions_app_password(monkeypatch):
    def hang_up(*args, **kwargs):
        raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")

    monkeypatch.setattr(email_digest.smtplib, "SMTP_SSL", hang_up)
    message = email_digest.build_email([], "me@example.com", "me@example.com")
    with pytest.raises(DeliveryError, match="App Password"):
        email_digest.send_email(message)


class FakeGmail(smtplib.SMTP):
    """Rejects the first login, then hangs up, like the real Gmail."""

    def __init__(self, *args, **kwargs):
        self.commands = []
        self.esmtp_features = {"auth": "PLAIN LOGIN"}

    def ehlo(self, name=""):
        return 250, b"ok"

    def docmd(self, cmd, args=""):
        self.commands.append(cmd)
        if len(self.commands) > 1:
            raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
        return 535, b"5.7.8 Username and Password not accepted https://google.test/?me"

    def close(self):
        pass

    def __exit__(self, *args):
        pass


def test_gmail_answer_is_shown_but_never_the_password(monkeypatch):
    monkeypatch.setattr(email_digest.smtplib, "SMTP_SSL", FakeGmail)
    monkeypatch.setenv("EMAIL_ADDRESS", "me@example.com")
    monkeypatch.setenv("EMAIL_APP_PASSWORD", "my normal password1")
    message = email_digest.build_email([], "me@example.com", "me@example.com")

    with pytest.raises(DeliveryError) as caught:
        email_digest.send_email(message)

    text = str(caught.value)
    assert "535 5.7.8 Username and Password not accepted" in text
    assert "does NOT look like an App Password" in text
    assert "password1" not in text and "google.test" not in text


def test_app_password_shape_is_recognised():
    assert "16 letters" in email_digest.password_hint("abcdefghijklmnop")
