import base64
import re
from email.message import EmailMessage
from functools import lru_cache
from pathlib import Path

from google.auth.transport.requests import Request

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
]
CREDENTIALS_FILE = Path("credentials.json")
TOKEN_FILE = Path("token.json")


@lru_cache(maxsize=1)
def _service():
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def _decode(data: str) -> str:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")


def _extract_text(payload: dict) -> str:
    mime, data = payload.get("mimeType", ""), payload.get("body", {}).get("data")
    if mime == "text/plain" and data:
        return _decode(data)
    for part in payload.get("parts") or []:
        text = _extract_text(part)
        if text:
            return text
    if mime == "text/html" and data:
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _decode(data)))
    return ""


def _extract_attachments(payload: dict) -> list[str]:
    """List attachment filenames from metadata without downloading attachment bytes."""
    files = []
    for part in payload.get("parts") or []:
        filename = part.get("filename")
        if filename:
            files.append(filename)
        files.extend(_extract_attachments(part))
    return files


def get_email(msg_id: str) -> dict:
    msg = (
        _service()
        .users()
        .messages()
        .get(userId="me", id=msg_id, format="full")
        .execute()
    )
    h = {x["name"].lower(): x["value"] for x in msg["payload"]["headers"]}
    attachments = _extract_attachments(msg["payload"])
    body = _extract_text(msg["payload"]).strip()
    if attachments:
        body += f"\n\n[Attachments: {', '.join(attachments)}]"
    return {
        "id": msg["id"],
        "from": h.get("from", ""),
        "to": h.get("to", ""),
        "subject": h.get("subject", "(no subject)"),
        "date": h.get("date", ""),
        "reply_to": h.get("reply-to") or h.get("from", ""),
        "message_id": h.get("message-id", ""),
        "references": h.get("references", ""),
        "thread_id": msg["threadId"],
        "body": body,
    }


def list_emails(query: str = "in:inbox", max_results: int = 25) -> list[dict]:
    res = _service().users().messages().list(userId="me", q=query, maxResults=max_results).execute()
    return [get_email(m["id"]) for m in res.get("messages", [])]


def send_email(to: str, subject: str, body: str) -> str:
    msg = EmailMessage()
    msg["To"], msg["Subject"] = to, subject
    msg.set_content(body)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    return _service().users().messages().send(userId="me", body={"raw": raw}).execute()["id"]


def reply_email(msg_id: str, body: str) -> str:
    """Reply inside the original thread."""
    o = get_email(msg_id)
    subject = o["subject"] if o["subject"].lower().startswith("re:") else f"Re: {o['subject']}"
    msg = EmailMessage()
    msg["To"], msg["Subject"] = o["reply_to"], subject
    msg["In-Reply-To"] = o["message_id"]
    msg["References"] = f"{o['references']} {o['message_id']}".strip()
    msg.set_content(body)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    payload = {"raw": raw, "threadId": o["thread_id"]}
    return _service().users().messages().send(userId="me", body=payload).execute()["id"]


if __name__ == "__main__":
    _service()
    print("Logged in. token.json saved.")
