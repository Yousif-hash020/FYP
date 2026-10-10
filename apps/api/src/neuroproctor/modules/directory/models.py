from __future__ import annotations

import unicodedata
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


Name = Annotated[str, Field(min_length=1, max_length=120)]
Reference = Annotated[str, Field(min_length=1, max_length=32, pattern=r"^[A-Z0-9][A-Z0-9_-]*$")]
Subject = Annotated[
    str, Field(min_length=1, max_length=255, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:@-]*$")
]


def safe_name(value: str) -> str:
    if any(unicodedata.category(c).startswith("C") for c in value) or value.startswith(
        ("=", "+", "@")
    ):
        raise ValueError("Control characters and spreadsheet formulas are not permitted")
    return value


class PersonKind(StrEnum):
    STUDENT = "student"
    STAFF = "staff"


class InstitutionWrite(StrictModel):
    code: Reference
    display_name: Name
    expected_revision: int = Field(ge=0, strict=True)

    _safe = field_validator("display_name")(safe_name)


class Institution(StrictModel):
    id: UUID
    code: str
    display_name: str
    revision: int


class PersonCreate(StrictModel):
    external_subject: Subject
    kind: PersonKind
    display_name: Name
    reference: Reference

    _safe = field_validator("display_name")(safe_name)


class PersonUpdate(StrictModel):
    display_name: Name
    reference: Reference
    expected_revision: int = Field(ge=1, strict=True)

    _safe = field_validator("display_name")(safe_name)


class Person(StrictModel):
    id: UUID
    institution_id: UUID
    kind: PersonKind
    display_name: str
    reference: str
    status: Literal["active", "archived"]
    revision: int


class PersonPage(StrictModel):
    items: list[Person]
    offset: int
    limit: int


class SupportWrite(StrictModel):
    requires_support: bool = Field(strict=True)
    supervised_alternative: bool = Field(strict=True)
    expected_revision: int = Field(ge=0, strict=True)


class Support(StrictModel):
    person_id: UUID
    requires_support: bool
    supervised_alternative: bool
    revision: int


class RosterCreate(StrictModel):
    name: Name

    _safe = field_validator("name")(safe_name)


class RosterUpdate(RosterCreate):
    expected_revision: int = Field(ge=1, strict=True)


class Roster(StrictModel):
    id: UUID
    institution_id: UUID
    name: str
    status: Literal["active", "archived"]
    revision: int


class RosterPage(StrictModel):
    items: list[Roster]
    offset: int
    limit: int


class MemberPage(StrictModel):
    person_ids: list[UUID]
    offset: int
    limit: int


class ImportRequest(StrictModel):
    idempotency_key: UUID
    csv_data: str = Field(min_length=1, max_length=48000)


class ImportResult(StrictModel):
    id: UUID
    person_ids: list[UUID]
    created_count: int
    replayed: bool


def now() -> datetime:
    return datetime.now(UTC)


class InstitutionRow(Base):
    __tablename__ = "directory_institutions"
    id: Mapped[UUID] = mapped_column(ForeignKey("authz_tenants.id"), primary_key=True)
    code: Mapped[str] = mapped_column(String(32))
    display_name: Mapped[str] = mapped_column(String(120))
    revision: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (CheckConstraint("revision > 0"),)


class PersonRow(Base):
    __tablename__ = "directory_people"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    kind: Mapped[str] = mapped_column(String(16))
    display_name: Mapped[str] = mapped_column(String(120))
    reference: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="active")
    revision: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "id"], ["authz_principals.institution_id", "authz_principals.id"]
        ),
        UniqueConstraint("institution_id", "id"),
        UniqueConstraint("institution_id", "reference"),
        CheckConstraint("kind IN ('student','staff')"),
        CheckConstraint("status IN ('active','archived')"),
        CheckConstraint("revision > 0"),
    )


class SupportRow(Base):
    __tablename__ = "directory_support"
    person_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(Uuid)
    requires_support: Mapped[bool] = mapped_column(Boolean)
    supervised_alternative: Mapped[bool] = mapped_column(Boolean)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "person_id"],
            ["directory_people.institution_id", "directory_people.id"],
        ),
        CheckConstraint("revision > 0"),
    )


class RosterRow(Base):
    __tablename__ = "directory_rosters"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(ForeignKey("authz_tenants.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(16), default="active")
    revision: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (
        UniqueConstraint("institution_id", "id"),
        CheckConstraint("status IN ('active','archived')"),
        CheckConstraint("revision > 0"),
    )


class MemberRow(Base):
    __tablename__ = "directory_roster_members"
    institution_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    roster_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    person_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "roster_id"],
            ["directory_rosters.institution_id", "directory_rosters.id"],
        ),
        ForeignKeyConstraint(
            ["institution_id", "person_id"],
            ["directory_people.institution_id", "directory_people.id"],
        ),
    )


class ImportRow(Base):
    __tablename__ = "directory_imports"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(ForeignKey("authz_tenants.id"))
    idempotency_key: Mapped[UUID] = mapped_column(Uuid)
    payload_sha256: Mapped[str] = mapped_column(String(64))
    person_ids: Mapped[list[str]] = mapped_column(JSONB)
    created_count: Mapped[int] = mapped_column(Integer)
    __table_args__ = (
        UniqueConstraint("institution_id", "idempotency_key"),
        CheckConstraint("created_count BETWEEN 1 AND 50"),
    )
