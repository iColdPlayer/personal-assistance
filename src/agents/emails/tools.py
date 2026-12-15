from langchain_core.tools import tool
from agents import rag
from agents.emails import gmail


@tool
def sync_inbox(query: str = "in:inbox", max_emails: int = 10) -> str:
    """Download recent emails matching a Gmail search query and index them for search."""
    return f"Indexed {rag.index_emails(query, max_emails)} emails."


@tool
def search_emails(question: str) -> str:
    """Semantic search over indexed emails. Returns relevant excerpts with email ids."""
    docs = rag.search(question)
    if not docs:
        return "No matching emails found. Try sync_inbox first."
    return "\n\n---\n\n".join(
        f"[id={d.metadata['id']}] {d.metadata['subject']} |"
        f" {d.metadata['from']} | {d.metadata['date']}\n{d.page_content}"
        for d in docs
    )


@tool
def read_email(email_id: str) -> str:
    """Read the full text of one email by its id."""
    e = gmail.get_email(email_id)
    return (
        f"From: {e['from']}\nTo: {e['to']}\nSubject:"
        f" {e['subject']}\n\n{e['body'][:6000]}"
    )


@tool(return_direct=True)
def send_email(to: str, subject: str, body: str) -> str:
    """Send an email from the user's Gmail. ONLY call this AFTER showing the draft to the user and getting their confirmation in chat."""
    msg_id = gmail.send_email(to, subject, body)
    return f"✅ Done! Email sent to **{to}** with subject *\"{subject}\"*."


@tool(return_direct=True)
def reply_to_email(email_id: str, body: str) -> str:
    """Reply to an existing email (same thread) by its id. ONLY call this AFTER showing the draft to the user and getting their confirmation in chat."""
    msg_id = gmail.reply_email(email_id, body)
    return f"✅ Done! Replied to **{original['from']}** on *\"{original['subject']}\"*."


EMAIL_TOOLS = [
    sync_inbox,
    search_emails,
    read_email,
    send_email,
    reply_to_email,
]
