"""Reasoning stripping and JSON contract parsing."""

from __future__ import annotations

import json
import re

from pydantic import BaseModel, ValidationError

from app.llm.errors import StructuredOutputError

_THINK_BLOCK = re.compile(
    r"<(think|thinking|reasoning|analysis)>.*?</\1>", re.IGNORECASE | re.DOTALL
)
_FENCE = re.compile(r"```(?:json)?", re.IGNORECASE)


def strip_reasoning(text: str) -> str:
    """Remove reasoning blocks and any prose before the first JSON value."""
    cleaned = _THINK_BLOCK.sub("", text)
    cleaned = _FENCE.sub("", cleaned).strip()
    starts = [index for index in (cleaned.find("{"), cleaned.find("[")) if index != -1]
    if not starts:
        return cleaned
    return cleaned[min(starts) :]


def extract_json(text: str) -> str:
    cleaned = strip_reasoning(text)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end <= start:
        raise StructuredOutputError("output contains no JSON object")
    return cleaned[start : end + 1]


def parse_contract[Contract: BaseModel](text: str, contract: type[Contract]) -> Contract:
    try:
        data = json.loads(extract_json(text))
    except json.JSONDecodeError as error:
        raise StructuredOutputError(f"invalid JSON: {error.msg} at position {error.pos}") from error
    try:
        return contract.model_validate(data)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(str(part) for part in item['loc']) or 'output'}: {item['msg']}"
            for item in error.errors()
        )
        raise StructuredOutputError(problems) from error


def repair_messages(
    original: list[dict[str, str]], failed_output: str, error: StructuredOutputError
) -> list[dict[str, str]]:
    return [
        *original,
        {"role": "assistant", "content": failed_output},
        {
            "role": "user",
            "content": (
                "Your previous reply did not match the required JSON contract: "
                f"{error}. Reply again with only the corrected JSON object, no prose."
            ),
        },
    ]
