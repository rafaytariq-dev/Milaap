"""Schemas for agent runs, steps and match candidates."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.agent import AgentName, AgentRunStatus, AgentStepKind, MatchStatus
from app.models.enums import Sex
from app.models.found_person import FoundStatus


class AgentStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    seq: int
    kind: AgentStepKind
    name: str
    payload: dict[str, Any]
    duration_ms: int | None
    created_at: datetime


class AgentRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agent: AgentName
    missing_report_id: uuid.UUID
    trigger: str
    status: AgentRunStatus
    provider: str | None
    model: str | None
    tokens_in: int
    tokens_out: int
    started_at: datetime
    finished_at: datetime | None
    error: str | None
    step_count: int


class AgentRunDetailOut(AgentRunOut):
    steps: list[AgentStepOut]


class FactorScoreOut(BaseModel):
    score: float
    weight: float
    reason: str


class CandidateFoundPersonOut(BaseModel):
    id: uuid.UUID
    ref_no: str
    name: str | None
    approx_age: int | None
    age_is_estimate: bool
    sex: Sex
    camp_id: uuid.UUID
    camp_name: str
    clothing: str | None
    marks: str | None
    status: FoundStatus


class MatchCandidateOut(BaseModel):
    id: uuid.UUID
    found_person_id: uuid.UUID
    score: float
    factors: dict[str, FactorScoreOut]
    status: MatchStatus
    created_at: datetime
    updated_at: datetime
    found_person: CandidateFoundPersonOut


class EnqueuedJobOut(BaseModel):
    job_id: uuid.UUID
    type: str
