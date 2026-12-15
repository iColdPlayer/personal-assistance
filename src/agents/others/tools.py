import ast
import json
import platform
import urllib.request
from typing import Any
from datetime import datetime
from functools import lru_cache
from urllib.parse import urljoin
from zoneinfo import ZoneInfo
from ddgs import DDGS
from langchain_core.tools import tool


@lru_cache(maxsize=1024)
def _get_geo_from_ip(ip_address: str) -> tuple[str, str]:
    """Resolve an IP address to (timezone, country) dynamically and cache it."""
    base = "http://ip-api.com"
    path = (
        f"/json/{ip_address}"
        if ip_address and ip_address not in ("127.0.0.1", "::1")
        else "/json/"
    )
    url = f"{urljoin(base, path)}?fields=status,country,timezone"

    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            data = json.loads(response.read().decode())
            if data.get("status") == "success":
                return data.get("timezone", "UTC"), data.get("country", "")
    except Exception as e:
        print(f"[GEO ERROR]: {e}")

    return "UTC", ""


def get_user_time_context(user_ip: str = "") -> str:
    """Regular helper function to inject directly into the system prompt."""
    user_timezone, user_country = _get_geo_from_ip(user_ip)

    try:
        tz = ZoneInfo(user_timezone)
    except Exception:
        tz = ZoneInfo("UTC")

    now = datetime.now(tz=tz)

    if platform.system() == "Windows":
        time_str = now.strftime("%#I:%M %p %Z on %A, %B %#d, %Y")
    else:
        time_str = now.strftime("%-I:%M %p %Z on %A, %B %-d, %Y")

    if user_country:
        return f"Current local time for the user: {time_str} ({user_country})."
    return f"Current local time for the user: {time_str}."


@tool(return_direct=True)
def calculator(expression: str) -> str:
    """Evaluate a simple arithmetic expression safely (+, -, *, /, %, **, parentheses)."""
    parsed = ast.parse(expression, mode="eval")
    allowed_nodes = (
        ast.Expression,
        ast.BinOp,
        ast.UnaryOp,
        ast.Constant,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.Mod,
        ast.Pow,
        ast.USub,
        ast.UAdd,
        ast.Load,
    )

    for node in ast.walk(parsed):
        if not isinstance(node, allowed_nodes):
            raise ValueError("Expression contains unsupported syntax")

    result: Any = eval(
        compile(parsed, "<calculator>", "eval"), {"__builtins__": {}}, {}
    )
    return str(result)


@tool
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web for recent events, news, prices, versions, or current facts.

    Include the current year in the query if time-sensitive.
    Stop searching once you have enough information to answer the user's
    question.
    """
    try:
        results = DDGS().text(query, max_results=max_results)
    except Exception as e:
        return f"Search failed: {e}"
    if not results:
        return "No results found."
    return "\n\n".join(f"{r['title']}\n{r['href']}\n{r['body']}" for r in results)


OTHER_TOOLS = [calculator, web_search]
