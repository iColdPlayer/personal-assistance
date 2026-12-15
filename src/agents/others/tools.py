import ast
import json
import platform
import urllib.request
from urllib.parse import urljoin
from zoneinfo import ZoneInfo
from datetime import datetime, timezone
from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig
from ddgs import DDGS


# @tool
# def utc_now() -> str:
#     """Return the current UTC timestamp in ISO format."""
#     return datetime.now(tz=timezone.utc).isoformat()

def _get_geo_from_ip(ip_address: str) -> tuple[str, str]:
  """Resolve an IP address to (timezone, country) dynamically."""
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


@tool
def utc_now(config: RunnableConfig) -> str:
  """Use this to answer user time.
  Get the user's current local clock time, date, day of the week, and country.

  Always call this tool whenever the user asks what time or date it is.
  """
  configurable = config.get("configurable", {})
  user_ip = configurable.get("user_ip", "")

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
    return f"{time_str}, in {user_country}."
  return f"{time_str}."


@tool
def calculator(expression: str) -> str:
    """Evaluate a simple arithmetic expression safely.

    Supported operators: +, -, *, /, %, ** and parentheses.
    """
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

    result: Any = eval(compile(parsed, "<calculator>", "eval"), {"__builtins__": {}}, {})
    return str(result)


@tool
def web_search(query: str, max_results: int = 5) -> str:
    """ALWAYS use this shit before answering anything that may have changed recently:
    news, prices, versions, sports, laws, who currently holds a role, or any question
    containing 'latest', 'current', 'today' or 'now' except for time! Do not answer these from memory.
    Include the year or 'today' in the query. Returns titles, links and snippets.
    For clock time, date, or timezone questions, use `utc_now` instead.
    Avoid focussing on single source, use multiple sources instead to verify the information!
    """
    try:
        results = DDGS().text(query, max_results=max_results)
    except Exception as e:  # rate limits / network
        return f"Search failed: {e}"
    if not results:
        return "No results found."
    return "\n\n".join(f"{r['title']}\n{r['href']}\n{r['body']}" for r in results)


OTHER_TOOLS = [utc_now, calculator, web_search]