from datetime import date, datetime
from typing import Generic, TypeVar
from src.common.schemas import PaginatedResponseSchema
from src.books.schemas import WriteOffReason
from src.loans.schemas import LoanHistoryOut
from enum import Enum
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator, field_validator


class PurchasedBook(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=500)
    author: str = Field(min_length=1, max_length=300)
    publication_year: int = Field(ge=1, le=9999)
    publisher: str = Field(min_length=1, max_length=300)
    isbn: str | None = Field(default=None, pattern=r"^(?:[0-9]{13}|[0-9]{9}[0-9X])$")
    page_count: int | None = Field(default=None, gt=0, strict=True)

    @field_validator("isbn", mode="before")
    @classmethod
    def normalize_isbn(cls, value):
        if isinstance(value, str):
            return value.replace("-", "").replace(" ", "").upper()
        return value

    quantity: int = Field(ge=1, le=1000, strict=True)


class PurchaseImport(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    document_id: str = Field(min_length=1, max_length=200)
    books: list[PurchasedBook] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def limit_copies(self):
        if sum(book.quantity for book in self.books) > 5000:
            raise ValueError("Не более 5000 экземпляров в одном документе")
        return self


class ImportedBook(BaseModel):
    book_id: UUID
    quantity: int


class PurchaseImportOut(BaseModel):
    document_id: str
    already_imported: bool
    created_books: int
    created_copies: int
    books: list[ImportedBook]


class OverdueReportStatus(str, Enum):
    active = "active"
    returned = "returned"
    lost = "lost"
    all = "all"


ReportItem = TypeVar("ReportItem")


class PeriodReportOut(PaginatedResponseSchema[list[ReportItem]], Generic[ReportItem]):
    date_from: date
    date_to: date


class WriteOffReportItem(BaseModel):
    copy_id: UUID
    book_id: UUID
    title: str
    author: str
    isbn: str | None
    written_off_at: datetime
    write_off_reason: WriteOffReason
    written_off_by: UUID | None


class OverdueReportOut(PaginatedResponseSchema[list[LoanHistoryOut]]):
    date_from: date | None = None
    date_to: date | None = None
