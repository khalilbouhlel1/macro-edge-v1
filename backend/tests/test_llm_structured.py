from __future__ import annotations

import pytest
from pydantic import BaseModel, ConfigDict

from app.llm.errors import StructuredOutputError
from app.llm.structured import extract_json, parse_contract, repair_messages, strip_reasoning


class Ok(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ok: bool


def test_strip_reasoning_removes_think_blocks() -> None:
    text = '<think>I should answer true.</think>{"ok": true}'
    assert strip_reasoning(text) == '{"ok": true}'


def test_strip_reasoning_drops_prose_before_json() -> None:
    text = 'Sure, here is the answer:\n```json\n{"ok": true}\n```'
    assert strip_reasoning(text).startswith('{"ok": true}')


def test_extract_json_keeps_only_the_object() -> None:
    assert extract_json('prefix {"ok": true} suffix') == '{"ok": true}'


def test_extract_json_without_object_raises() -> None:
    with pytest.raises(StructuredOutputError, match="no JSON object"):
        extract_json("no json here")


def test_parse_contract_validates_fields() -> None:
    with pytest.raises(StructuredOutputError, match="ok"):
        parse_contract('{"ok": "not-a-bool", "extra": 1}', Ok)


def test_parse_contract_accepts_valid_output() -> None:
    assert parse_contract('reasoning first\n{"ok": true}', Ok).ok is True


def test_repair_messages_include_failed_output_and_error() -> None:
    original = [{"role": "user", "content": "reply"}]
    repaired = repair_messages(original, "garbage", StructuredOutputError("invalid JSON"))
    assert repaired[0] == original[0]
    assert repaired[1] == {"role": "assistant", "content": "garbage"}
    assert "invalid JSON" in repaired[2]["content"]
