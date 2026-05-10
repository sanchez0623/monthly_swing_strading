from __future__ import annotations

import json
import re


def parse_json_from_response(text: str) -> dict:
    """Robustly extract and parse a JSON object from an LLM response.

    Handles three common formats:
    1. Raw JSON: ``{ ... }``
    2. Fenced code block: ` ```json\\n{ ... }\\n``` `
    3. Fenced block without language tag: ` ```\\n{ ... }\\n``` `

    Returns an empty dict if no valid JSON is found.
    """
    # 1. Try fenced block first (most specific)
    for pattern in (r"```json\s*([\s\S]*?)```", r"```\s*([\s\S]*?)```"):
        match = re.search(pattern, text)
        if match:
            candidate = match.group(1).strip()
            try:
                result = json.loads(candidate)
                if isinstance(result, dict):
                    return result
            except json.JSONDecodeError:
                pass

    # 2. Try the entire text as JSON
    try:
        result = json.loads(text.strip())
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass

    # 3. Try to extract the outermost {...} block
    brace_match = re.search(r"\{[\s\S]*\}", text)
    if brace_match:
        try:
            result = json.loads(brace_match.group())
            if isinstance(result, dict):
                return result
        except json.JSONDecodeError:
            pass

    return {}
