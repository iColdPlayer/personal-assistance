from __future__ import annotations
import os
from langchain.agents import create_agent
from deepagents import create_deep_agent
from langchain_core.tools import tool

from .emails.tools import gmail, EMAIL_TOOLS
from .others.tools import OTHER_TOOLS

# DEFAULT_MODEL = os.getenv("CLAUDE_MODEL", "anthropic:claude-opus-x")
DEFAULT_MODEL = os.getenv("GOOGLE_MODEL", "google_genai:gemini-2.5-flash")


graph = create_deep_agent(
    model=DEFAULT_MODEL,
    tools=[*EMAIL_TOOLS, *OTHER_TOOLS],
    system_prompt=(
        "You are a concise assistant for the user's general questions. "
        # --- email rules ---
        "To answer questions about emails, call search_emails (call sync_inbox first if the "
        "user wants fresh mail). Use read_email for a full message. "
        "To answer an existing email use reply_to_email with its id; use send_email only "
        "for brand-new emails. Only send when the user clearly asks. "
        # other tools
        "Use utc_now for date-relative requests like 'last week'. "
        "Use calculator for handling regular math questions'. "
        "Never invent email content; if search finds nothing, say so."
        "Use web_search to search the latest things from the internet. This is where you get the latest updates from."
        # --- research rules ---
        "For anything that may have changed recently (news, prices, versions, people in "
        "roles, sports, laws, 'latest' or 'current' anything), do NOT answer from memory. "
        "First call utc_now to know today's date, then call web_search. If results are thin, "
        "outdated or conflicting, search again with a different query & sources. "
        "Answer only from what you found, include source links and dates, and say so when "
        "sources disagree or you couldn't find a reliable answer. "
        "TLDR, stop overexplaining, no spin!. Users want answer, not a long crap bed time story!"
    ),
    name="Your AI Bestfriend",
)