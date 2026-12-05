"""Structural guards, argument validation and payload sanitization for agent runs."""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ValidationError

from app.models.missing_report import CaseStatus

if TYPE_CHECKING:
    from app.agents.runtime import AgentContext, AgentSpec, Tool

MAX_STEP_PAYLOAD_BYTES = 8192
_PHONE_RE = re.compile(r"(?:\+?92\s?3\d{2}[\s-]?\d{7}|03\d{2}[\s-]?\d{7})")


@dataclass
class RunGuardState:
    """Mutable per-run tracking used by guards and tools."""

    has_plan: bool = False
    followups_sent_this_run: int = 0
    asked_question_keys: set[str] = field(default_factory=set)
    actions_taken: int = 0
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class GuardDecision:
    allowed: bool
    reason: str | None = None
    parsed_args: BaseModel | None = None


def _redact_value(value: Any, secrets: Sequence[str]) -> Any:
    if isinstance(value, str):
        redacted = _PHONE_RE.sub("[REDACTED_PHONE]", value)
        for secret in secrets:
            if secret and len(secret) >= 6 and secret in redacted:
                redacted = redacted.replace(secret, "[REDACTED_SECRET]")
        return redacted
    if isinstance(value, list):
        return [_redact_value(item, secrets) for item in value]
    if isinstance(value, dict):
        return {str(k): _redact_value(v, secrets) for k, v in value.items()}
    return value


def sanitize_payload(
    payload: dict[str, Any],
    *,
    secrets: Sequence[str] = (),
    max_bytes: int = MAX_STEP_PAYLOAD_BYTES,
) -> dict[str, Any]:
    """Redact sensitive values (phones, secrets) and cap JSONB payload at 8 KB."""
    cleaned = _redact_value(payload, secrets)
    encoded = json.dumps(cleaned, default=str, ensure_ascii=False)
    if len(encoded.encode("utf-8")) <= max_bytes:
        return cleaned if isinstance(cleaned, dict) else {"value": cleaned}
    preview_chars = max(200, max_bytes // 2)
    return {
        "_truncated": True,
        "preview": encoded[:preview_chars] + "... [truncated]",
    }


def check_tool_call(
    spec: "AgentSpec",
    ctx: "AgentContext",
    state: RunGuardState,
    tool_name: str,
    arguments_json: str,
    *,
    current_status: CaseStatus,
) -> tuple[GuardDecision, "Tool | None"]:
    """Validate tool existence, JSON args, plan-first rule, case status and run limits."""
    tool = spec.tool_map.get(tool_name)
    if tool is None:
        return (
            GuardDecision(
                allowed=False,
                reason=f"unknown_tool: '{tool_name}' is not available to this agent.",
            ),
            None,
        )

    try:
        raw_args = json.loads(arguments_json) if arguments_json.strip() else {}
    except json.JSONDecodeError as exc:
        return (
            GuardDecision(
                allowed=False,
                reason=f"invalid_json: {exc.msg}",
            ),
            tool,
        )

    if not isinstance(raw_args, dict):
        return (
            GuardDecision(
                allowed=False,
                reason="invalid_arguments: tool arguments must be a JSON object.",
            ),
            tool,
        )

    try:
        parsed = tool.args_model.model_validate(raw_args)
    except ValidationError as exc:
        errors = "; ".join(
            f"{'.'.join(str(p) for p in err['loc']) or 'args'}: {err['msg']}"
            for err in exc.errors()
        )
        return (
            GuardDecision(
                allowed=False,
                reason=f"validation_error: {errors}",
            ),
            tool,
        )

    if not state.has_plan and tool.name != "record_plan":
        return (
            GuardDecision(
                allowed=False,
                reason="plan_required: you must call record_plan first before any other tool.",
            ),
            tool,
        )

    if state.has_plan and tool.name == "record_plan":
        return (
            GuardDecision(
                allowed=False,
                reason="plan_already_recorded: record_plan may only be called once per run.",
            ),
            tool,
        )

    if (
        tool.name not in spec.terminal_tools
        and spec.allowed_statuses
        and current_status not in spec.allowed_statuses
    ):
        return (
            GuardDecision(
                allowed=False,
                reason=(
                    f"invalid_case_status: case is '{current_status.value}', "
                    f"which '{spec.name.value}' cannot act on."
                ),
            ),
            tool,
        )

    if tool.sends_message and ctx.contact_opted_out:
        return (
            GuardDecision(
                allowed=False,
                reason="contact_opted_out: this contact opted out of SMS; do not send messages.",
            ),
            tool,
        )

    return GuardDecision(allowed=True, parsed_args=parsed), tool
