"""Optional LLM fallback for files the deterministic reader cannot map.

Off by default. It is only reached when no header row can be found at all, and
it never touches the numbers: it returns rows of cells, which then go through
exactly the same extraction, normalisation and landed-cost code as everything
else. If the call fails for any reason the original error is raised instead.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from quote_parser.config import load_llm_settings

PROMPT = (
    "You are reading a supplier quotation. Return ONLY JSON of the form "
    '{"columns": ["..."], "rows": [["...", "..."]]} using the column names you find '
    "in the document, keeping the original language and the original cell text. "
    "Do not translate, do not convert numbers, do not invent rows."
)


def available() -> bool:
    settings = load_llm_settings()
    return bool(settings["enabled"] and settings["api_key"])


def parse_payload(payload: str) -> list[list[str]]:
    """Turn the model's answer into a grid. Raises ValueError if it is unusable."""
    text = payload.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    data = json.loads(text)
    columns = [str(cell) for cell in data.get("columns", [])]
    rows = [[str(cell) for cell in row] for row in data.get("rows", [])]
    if not columns or not rows:
        raise ValueError("the model returned no columns or no rows")
    return [columns] + rows


def grid_from_text(text: str) -> list[list[str]] | None:
    """Ask the model for a grid, or return None if anything goes wrong."""
    settings = load_llm_settings()
    if not available():
        return None
    body = json.dumps(
        {
            "model": settings["model"],
            "temperature": 0,
            "messages": [
                {"role": "system", "content": PROMPT},
                {"role": "user", "content": text[:12000]},
            ],
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{settings['base_url']}/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {settings['api_key']}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
        content = payload["choices"][0]["message"]["content"]
        return parse_payload(content)
    except (urllib.error.URLError, KeyError, IndexError, ValueError, json.JSONDecodeError):
        return None
