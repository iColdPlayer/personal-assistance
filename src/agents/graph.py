from __future__ import annotations
import os
from deepagents import create_deep_agent
from langchain.agents import create_agent
from langchain.agents.middleware import ModelRequest, after_agent, dynamic_prompt, wrap_tool_call
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.types import Command
from langgraph.config import get_config
from .emails.tools import EMAIL_TOOLS, gmail
from .others.tools import OTHER_TOOLS, get_user_time_context
from .office.tools import OFFICE_TOOLS

DEFAULT_MODEL = os.getenv("GOOGLE_MODEL", "google_genai:gemini-2.5-flash")

BASE_PROMPT = (
    "You are a concise assistant for the user's general questions. "
    # --- email rules ---
    "To answer questions about emails, call search_emails (call sync_inbox first ONLY if the "
    "user explicitly asks for fresh/latest mail). Use read_email for a full message. "
    "NEVER call send_email or reply_to_email on the first request. Always show the user the full draft "
    "(To, Subject, Body) in chat first and ask for confirmation (or ask for missing context if unclear). "
    "Once the user confirms in their next message (in English or Indonesian, e.g. 'yes', 'kirim dong', 'gas'), "
    "immediately call send_email or reply_to_email. "
    "Never invent email content; if search finds nothing, say so. "
    # --- other tools ---
    "Use calculator for handling regular math questions. "
    "Use web_search to search the latest things from the internet. This is where you get the latest updates from. "
    # --- research rules ---
    "For anything that may have changed recently (news, prices, versions, people in "
    "roles, sports, laws, 'latest' or 'current' anything), do NOT answer from memory. "
    "Use the current date provided below, and call web_search directly. Only search again "
    "with a different query & sources if the first results are genuinely thin, outdated, or conflicting. "
    "Answer only from what you found, include source links and dates, and say so when "
    "sources disagree or you couldn't find a reliable answer. "
    # --- prevent deepagents bloat on simple tasks ---
    "Do NOT use planning/todo or file tools for simple Q&A, math, time, or quick searches. "
    "TLDR, stop overexplaining, no spin!. Users want answer, not a long crap bed time story!"
)


@dynamic_prompt
def inject_live_time_prompt(request: ModelRequest) -> str:
    configurable = get_config().get("configurable", {})
    user_ip = configurable.get("user_ip", "")
    live_time_str = get_user_time_context(user_ip)
    return f"{BASE_PROMPT}\n\n{live_time_str}"


@after_agent
def direct_ai_bubble(state, runtime):
  last_msg = state["messages"][-1]
  if isinstance(last_msg, ToolMessage) and last_msg.name in DIRECT_TOOLS:
    return {"messages": [AIMessage(content=str(last_msg.content))]}
  return None


ALL_TOOLS = [*EMAIL_TOOLS, *OTHER_TOOLS, *OFFICE_TOOLS]
DIRECT_TOOLS = {x.name for x in ALL_TOOLS if getattr(x, "return_direct", False)}

graph = create_agent(
    model=DEFAULT_MODEL,
    tools=ALL_TOOLS,
    middleware=[inject_live_time_prompt, direct_ai_bubble],
    name="Your AI Bestfriend",
)
