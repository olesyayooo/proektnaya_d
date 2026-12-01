from __future__ import annotations
from uuid import UUID
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field, field_validator
from src.loans.schemas import LoanHistoryOut


class BookOut(BaseModel):
    id: UUID
    title: str
    author: str
    publication_year: int
    publisher: str
    isbn: str | None = None
    page_count: int | None = None
    available: bool
    total_copies: int = Field(ge=0)
    available_copies: int = Field(ge=0)
    written_off_copies: int = Field(ge=0)


class LibrarianBookOut(BookOut):
    active_loans: list[LoanHistoryOut]
    copies: list[BookCopyOut]


class WriteOffReason(str, Enum):
    lost = "lost"
    damaged = "damaged"
    outdated = "outdated"


class WriteOffRequest(BaseModel):
    copy_id: int = Field(gt=0, strict=True)
    reason: WriteOffReason


class BookCopyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    book_id: UUID
    is_written_off: bool
    written_off_at: datetime | None
    write_off_reason: WriteOffReason | None
    written_off_by: UUID | None


LibrarianBookOut.model_rebuild()


class CopyDetailsOut(BookCopyOut):
    book: BookOut
    active_loan: LoanHistoryOut | None = None


class BookEditionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=500)
    author: str = Field(min_length=1, max_length=300)
    publisher: str = Field(min_length=1, max_length=300)
    publication_year: int = Field(ge=1, le=9999, strict=True)
    isbn: str | None = Field(default=None, pattern=r"^(?:[0-9]{13}|[0-9]{9}[0-9X])$")
    page_count: int | None = Field(default=None, gt=0, strict=True)

    @field_validator("isbn", mode="before")
    @classmethod
    def normalize_isbn(cls, value):
        if isinstance(value, str):
            value = value.replace("-", "").replace(" ", "").upper()
            return value or None
        return value
