from langchain_core.tools import tool
from langgraph.types import interrupt

from agents import rag
from agents.emails import gmail


@tool
def sync_inbox(query: str = "in:inbox", max_emails: int = 25) -> str:
    """Download recent emails matching a Gmail search query and index them for search."""
    return f"Indexed {rag.index_emails(query, max_emails)} emails."


@tool
def search_emails(question: str) -> str:
    """Semantic search over indexed emails. Returns relevant excerpts with email ids."""
    docs = rag.search(question)
    if not docs:
        return "No matching emails found. Try sync_inbox first."
    return "\n\n---\n\n".join(
        f"[id={d.metadata['id']}] {d.metadata['subject']} | {d.metadata['from']} | "
        f"{d.metadata['date']}\n{d.page_content}"
        for d in docs
    )


@tool
def read_email(email_id: str) -> str:
    """Read the full text of one email by its id."""
    e = gmail.get_email(email_id)
    return f"From: {e['from']}\nTo: {e['to']}\nSubject: {e['subject']}\n\n{e['body'][:6000]}"


@tool
def send_email(to: str, subject: str, body: str) -> str:
    """Send an email from the user's Gmail. Requires the user's approval."""
    approved = interrupt({"to": to, "subject": subject, "body": body})  # pauses
    if not approved:
        return "User rejected. Email NOT sent."
    return f"Email sent (id={gmail.send_email(to, subject, body)})."


@tool
def reply_to_email(email_id: str, body: str) -> str:
    """Reply to an existing email (same thread) by its id. Requires the user's approval."""
    o = gmail.get_email(email_id)
    subject = o["subject"] if o["subject"].lower().startswith("re:") else f"Re: {o['subject']}"
    approved = interrupt({"to": o["reply_to"], "subject": subject, "body": body})
    if not approved:
        return "User rejected. Reply NOT sent."
    return f"Reply sent (id={gmail.reply_email(email_id, body)})."


EMAIL_TOOLS = [sync_inbox, search_emails, read_email, send_email, reply_to_email]