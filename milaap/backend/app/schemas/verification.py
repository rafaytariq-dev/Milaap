"""Schemas for verification timelines, coordinator approvals and reunifications."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.agent import AgentName, AgentRunStatus, MatchStatus
from app.models.enums import Sex
from app.models.found_person import FoundStatus
from app.models.missing_report import CaseSource, CaseStatus
from app.models.verification import ApprovalDecision, ReunificationStatus, VerificationResult


class ApprovalQueueItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_id: uuid.UUID
    case_no: str
    reported_name: str | None
    reported_age: int | None
    found_person_id: uuid.UUID
    found_person_ref_no: str
    found_person_name: str | None
    camp_id: uuid.UUID
    camp_name: str
    score: float
    verification_grade: VerificationResult | None
    verification_summary: str | None
    needs_second_approval: bool
    approvals_count: int
    waiting_since: datetime


class VerificationTimelineItemOut(BaseModel):
    id: uuid.UUID
    match_candidate_id: uuid.UUID
    private_fact_id: uuid.UUID
    topic: str
    question_text: str
    reply_text: str | None
    claimed_value: str | None
    result: VerificationResult
    asked_at: datetime
    graded_at: datetime | None
    expires_at: datetime


class ApprovalRecordOut(BaseModel):
    id: uuid.UUID
    decided_by: uuid.UUID
    decided_by_name: str
    decision: ApprovalDecision
    note: str | None
    meet_at: datetime | None
    created_at: datetime


class MatchCardCaseOut(BaseModel):
    id: uuid.UUID
    case_no: str
    status: CaseStatus
    source: CaseSource
    name: str | None
    age_years: int | None
    sex: Sex
    origin_village: str | None
    origin_district: str | None
    last_seen_place: str | None
    clothing: str | None
    marks: str | None
    phone_masked: str


class MatchCardPersonOut(BaseModel):
    id: uuid.UUID
    ref_no: str
    name: str | None
    approx_age: int | None
    age_is_estimate: bool
    sex: Sex
    camp_id: uuid.UUID
    camp_name: str
    stated_village: str | None
    stated_district: str | None
    clothing: str | None
    marks: str | None
    status: FoundStatus


class MatchCardRunOut(BaseModel):
    id: uuid.UUID
    agent: AgentName
    trigger: str
    status: AgentRunStatus
    started_at: datetime
    finished_at: datetime | None


class ReunificationSummaryOut(BaseModel):
    id: uuid.UUID
    match_candidate_id: uuid.UUID
    case_id: uuid.UUID
    case_no: str
    case_name: str | None
    found_person_id: uuid.UUID
    found_person_ref_no: str
    found_person_name: str | None
    camp_id: uuid.UUID
    camp_name: str
    meet_at: datetime
    failed_code_attempts: int
    status: ReunificationStatus
    completed_at: datetime | None


class MatchCardOut(BaseModel):
    id: uuid.UUID
    status: MatchStatus
    score: float
    factors: dict[str, Any]
    case: MatchCardCaseOut
    found_person: MatchCardPersonOut
    verifications: list[VerificationTimelineItemOut]
    remaining_facts_count: int
    needs_second_approval: bool
    approvals: list[ApprovalRecordOut]
    runs: list[MatchCardRunOut]
    reunification: ReunificationSummaryOut | None


class MatchDecisionIn(BaseModel):
    decision: ApprovalDecision
    note: str | None = Field(default=None, max_length=1000)
    meet_at: datetime | None = None


class MatchDecisionOut(BaseModel):
    candidate_id: uuid.UUID
    candidate_status: MatchStatus
    case_status: CaseStatus
    awaiting_second_approval: bool
    approvals_count: int
    reunification_id: uuid.UUID | None = None


class HandoverCompleteIn(BaseModel):
    pickup_code: str = Field(min_length=1, max_length=20)


class ReunificationCancelIn(BaseModel):
    note: str = Field(min_length=1, max_length=1000)


class ReunificationActionOut(BaseModel):
    id: uuid.UUID
    status: ReunificationStatus
    failed_code_attempts: int
    completed_at: datetime | None = None
