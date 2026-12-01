from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PipelineStage = Literal["New", "Contacted", "Qualified", "Proposal", "Won", "Lost"]
CurrencyCode = Literal["USD", "INR", "EUR", "GBP"]
ActivityType = Literal["call", "email", "message", "meeting", "note", "stage_change"]


class LeadCreate(BaseModel):
    source_id: int = Field(..., gt=0)
    name: str = Field(..., min_length=1, max_length=120)
    company: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=30)
    stage: PipelineStage = "New"
    value: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    currency: CurrencyCode = "USD"
    notes: str | None = None


class LeadUpdate(BaseModel):
    source_id: int | None = Field(default=None, gt=0)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    company: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=30)
    stage: PipelineStage | None = None
    value: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    currency: CurrencyCode | None = None
    notes: str | None = None


class LeadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_id: int
    name: str
    company: str | None
    email: str | None
    phone: str | None
    stage: str
    value: Decimal
    currency: str
    value_usd: Decimal
    score: int
    notes: str | None
    created_at: datetime
    updated_at: datetime


class SourceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=255)


class SourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    created_at: datetime


class ActivityCreate(BaseModel):
    type: ActivityType
    summary: str = Field(..., min_length=1)
    occurred_at: datetime | None = None


class ActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    type: str
    summary: str
    occurred_at: datetime


class FollowUpCreate(BaseModel):
    lead_id: int = Field(..., gt=0)
    due_date: datetime
    note: str = Field(..., min_length=1, max_length=255)


class FollowUpResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    due_date: datetime
    note: str
    status: str
    completed_at: datetime | None
    created_at: datetime


class CsvImportResponse(BaseModel):
    imported_count: int
    errors: list[str]