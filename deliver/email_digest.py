"""Email the best unsent Gold jobs to me (via Gmail), then mark them as sent."""

import html
import json
import logging
import os
import smtplib
import sqlite3
from datetime import datetime, timezone
from email.message import EmailMessage

from config import MIN_SCORE_TO_SEND, SEND_EMPTY_DIGEST, TOP_N_TO_SEND

logger = logging.getLogger(__name__)

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465            # SSL from the first byte
TIMEOUT_SECONDS = 30

SOURCE_NAMES = {"remotive": "Remotive", "remoteok": "RemoteOK", "arbeitnow": "Arbeitnow"}

UNSENT_SQL = """
    SELECT g.job_id, g.match_score, s.title, s.company, s.source, s.url,
           g.seniority, g.pakistan_eligible, g.matched_skills, g.summary
    FROM gold_jobs AS g
    JOIN silver_jobs AS s ON s.job_id = g.job_id
    WHERE g.sent_at IS NULL AND g.match_score >= ?
    ORDER BY g.match_score DESC
    LIMIT ?
"""


class DeliveryError(Exception):
    """Sending the email failed. The message never contains the password."""


def _job_fields(row: tuple) -> dict:
    (_, score, title, company, source, url,
     seniority, eligible, matched_json, summary) = row
    return {
        "score": score, "title": title, "company": company, "url": url,
        "seniority": seniority, "eligible": eligible, "summary": summary,
        "source": SOURCE_NAMES.get(source, source),
        "matched": ", ".join(json.loads(matched_json)) or "none",
    }


def build_text(rows: list[tuple], today: str) -> str:
    """Plain-text version, for mail apps that do not show HTML."""
    if not rows:
        return f"Jobs Radar {today}: no new matches today."
    lines = [f"Jobs Radar {today}: top {len(rows)} new matches", ""]
    for i, row in enumerate(rows, start=1):
        j = _job_fields(row)
        lines += [
            f"{i}. {j['title']} ({j['score']}/100)",
            f"   {j['company']} | {j['seniority']} | Pakistan: {j['eligible']}",
            f"   My skills: {j['matched']}",
            f"   {j['summary']}",
            f"   Apply on {j['source']}: {j['url']}",
            "",
        ]
    return "\n".join(lines)


def build_html(rows: list[tuple], today: str) -> str:
    e = html.escape  # job text may contain < > & which would break the HTML
    if not rows:
        return f"<p>📭 <b>Jobs Radar {today}</b>: no new matches today.</p>"
    blocks = [f"<h2>🎯 Jobs Radar, {today}: top {len(rows)} new matches</h2>"]
    for i, row in enumerate(rows, start=1):
        j = _job_fields(row)
        blocks.append(
            '<div style="margin:0 0 18px;padding:12px;border:1px solid #ddd;border-radius:8px">'
            f"<b>{i}. {e(j['title'])}</b> &nbsp;<b>{j['score']}/100</b><br>"
            f"🏢 {e(j['company'])} · {e(j['seniority'])} · Pakistan: {e(j['eligible'])}<br>"
            f"✅ My skills: {e(j['matched'])}<br>"
            f"📝 {e(j['summary'])}<br>"
            f'🔗 <a href="{e(j["url"], quote=True)}">Apply on {e(j["source"])}</a>'
            "</div>"
        )
    return "\n".join(blocks)


def build_email(rows: list[tuple], sender: str, to: str) -> EmailMessage:
    today = datetime.now(timezone.utc).strftime("%d %b %Y")
    message = EmailMessage()
    count = f"{len(rows)} new match" + ("" if len(rows) == 1 else "es")
    message["Subject"] = (f"Jobs Radar: {count} ({today})" if rows
                          else f"Jobs Radar: no new matches ({today})")
    message["From"] = sender
    message["To"] = to
    message.set_content(build_text(rows, today))          # plain text part
    message.add_alternative(build_html(rows, today), subtype="html")  # nicer part
    return message


def send_email(message: EmailMessage) -> None:
    sender = os.getenv("EMAIL_ADDRESS", "")
    password = os.getenv("EMAIL_APP_PASSWORD", "")
    try:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=TIMEOUT_SECONDS) as server:
            server.login(sender, password)
            server.send_message(message)
    except smtplib.SMTPAuthenticationError:
        raise DeliveryError("Gmail rejected the login: check EMAIL_ADDRESS and "
                            "EMAIL_APP_PASSWORD (an App Password, not your normal one)") from None
    except smtplib.SMTPServerDisconnected as error:
        # Gmail can hang up on a bad login instead of answering "wrong password".
        raise DeliveryError(f"Gmail closed the connection ({error}). If this repeats, "
                            "create a new App Password: changing your Google password "
                            "cancels the old ones") from None
    except (smtplib.SMTPException, OSError) as error:
        raise DeliveryError(f"could not send email: {error}") from None


def send_top_jobs(conn: sqlite3.Connection) -> int:
    """Email unsent jobs and mark them. Returns how many jobs were sent."""
    rows = conn.execute(UNSENT_SQL, (MIN_SCORE_TO_SEND, TOP_N_TO_SEND)).fetchall()
    if not rows and not SEND_EMPTY_DIGEST:
        logger.info("no new jobs to send")
        return 0

    sender = os.getenv("EMAIL_ADDRESS", "")
    to = os.getenv("EMAIL_TO") or sender  # default: email myself
    send_email(build_email(rows, sender, to))

    # Mark AFTER a successful send. If marking fails, the same jobs come again
    # tomorrow (a duplicate email), which is better than never sending them.
    sent_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with conn:
        conn.executemany("UPDATE gold_jobs SET sent_at = ? WHERE job_id = ?",
                         [(sent_at, row[0]) for row in rows])
    logger.info("emailed %d jobs", len(rows))
    return len(rows)
