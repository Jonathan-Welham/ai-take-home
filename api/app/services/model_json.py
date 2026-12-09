"""
Parsing of JSON objects out of model replies.

The models are asked for a bare JSON object, but in practice they often wrap it
in a Markdown code fence or put a sentence of preamble in front of it. This
module is the single place that knows how to recover the object from those
replies. Callers get a dict or a ModelResponseError, never a silent default.
"""

import json
import re

# Matches a fenced block with an optional json tag, e.g. ```json ... ``` or ``` ... ```.
_FENCE_PATTERN = re.compile(r"```[ \t]*(?:json)?[ \t]*\n?(.*?)```", re.DOTALL | re.IGNORECASE)


class ModelResponseError(ValueError):
    """The model reply did not contain a JSON object."""


def parse_json_object(raw: str) -> dict:
    """Return the first JSON object found in a model reply.

    Tries, in order: the whole reply as JSON, the contents of a fenced block,
    then each '{' in the reply as the start of an object.

    Raises:
        ModelResponseError: if no JSON object can be found. The message never
            includes the reply text, so it is safe to log.
    """
    text = raw.strip()

    try:
        return _as_object(json.loads(text))
    except json.JSONDecodeError:
        pass

    fence = _FENCE_PATTERN.search(text)
    if fence:
        try:
            return _as_object(json.loads(fence.group(1).strip()))
        except json.JSONDecodeError:
            pass

    found = _scan_for_object(text)
    if found is None:
        raise ModelResponseError("no JSON object found in model reply")
    return found


def _as_object(value) -> dict:
    if not isinstance(value, dict):
        raise ModelResponseError("model reply is JSON but not an object")
    return value


def _scan_for_object(text: str) -> dict | None:
    decoder = json.JSONDecoder()
    for start, char in enumerate(text):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text, start)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return None
