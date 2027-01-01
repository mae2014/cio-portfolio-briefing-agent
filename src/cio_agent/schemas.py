"""Strict Pydantic provenance contract for all source inputs."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

Classification = Literal["SYNTHETIC", "CONFIDENTIAL", "RESTRICTED"]


class SourceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1)
    owner: str = Field(min_length=1)
    as_of: datetime | None = None
    classification: Classification
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    # EVI-000 F1: DECLARED by whoever supplied the file (the default, as in every manifest written before);
    # FILE when read from the file itself (portfolio.csv: its oldest valuation_asof);
    # NOT_DECLARED when nobody gave a date: as_of is then absent, the age is unknown, and under contract 3.0 the review
    # is exported marked, its inputs not cleared (section 3.4). GENERATED is never written in a manifest (section 3.2).
    as_of_basis: Literal["DECLARED", "FILE", "NOT_DECLARED"] = "DECLARED"

    @model_validator(mode="after")
    def dated_unless_not_declared(self) -> "SourceRecord":
        if (self.as_of is None) != (self.as_of_basis == "NOT_DECLARED"):
            raise ValueError("as_of is absent if and only if as_of_basis is NOT_DECLARED")
        return self


class DataManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: str = Field(min_length=1)
    classification: Classification
    files: dict[str, SourceRecord] = Field(min_length=1)


class DatasetMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")

    dataset_type: Literal["synthetic_demo", "client_unverified"]
    verified: StrictBool


class PortfolioRow(BaseModel):
    model_config = ConfigDict(extra="ignore")
    asset_class: str = Field(min_length=1)
    market_value: float = Field(ge=0)
    period_return_pct: float
    benchmark_return_pct: float
    valuation_asof: date


class PolicyRow(BaseModel):
    model_config = ConfigDict(extra="ignore")
    asset_class: str = Field(min_length=1)
    target_pct: float = Field(ge=0, le=100)
    min_pct: float = Field(ge=0, le=100)
    max_pct: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def ordered_ranges(self) -> "PolicyRow":
        if not self.min_pct <= self.target_pct <= self.max_pct:
            raise ValueError("min_pct <= target_pct <= max_pct required")
        return self


class LiquidityRow(BaseModel):
    model_config = ConfigDict(extra="ignore")
    period: date
    expected_inflows: float = Field(ge=0)
    expected_outflows: float = Field(ge=0)
    notes: str


class ManagerRow(BaseModel):
    model_config = ConfigDict(extra="ignore")
    manager: str = Field(min_length=1)
    asset_class: str = Field(min_length=1)
    status: str = Field(min_length=1)
    watchlist: Literal["yes", "no"]
    update: str
    action: str
    owner: str = Field(min_length=1)
    due_date: date


class ComplianceRow(BaseModel):
    model_config = ConfigDict(extra="ignore")
    exception_id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    description: str = Field(min_length=1)
    policy_limit: str = Field(min_length=1)
    observed_value: str = Field(min_length=1)
    materiality: Literal["High", "Medium", "Low"]
    status: Literal["Open", "Closed"]
    owner: str = Field(min_length=1)
    due_date: date
    source_ref: str = Field(min_length=1)


ROW_SCHEMAS = {
    "portfolio": PortfolioRow,
    "policy": PolicyRow,
    "liquidity": LiquidityRow,
    "managers": ManagerRow,
    "compliance": ComplianceRow,
}
