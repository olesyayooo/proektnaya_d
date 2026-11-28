from uuid import UUID, uuid4
from datetime import datetime
from sqlalchemy import ForeignKey, String, Integer, CheckConstraint, Boolean, DateTime, Identity
from sqlalchemy.orm import Mapped, mapped_column
from src.database import Base


class BooksModel(Base):
    __tablename__ = "books"
    __table_args__ = (CheckConstraint("page_count IS NULL OR page_count > 0", name="ck_books_page_count"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(500))
    author: Mapped[str] = mapped_column(String(300))
    publication_year: Mapped[int] = mapped_column(Integer)
    publisher: Mapped[str] = mapped_column(String(300))
    isbn: Mapped[str | None] = mapped_column(String(13), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)


class BookCopiesModel(Base):
    __tablename__ = "book_copies"
    id: Mapped[int] = mapped_column(Integer, Identity(start=100001), primary_key=True)
    book_id: Mapped[UUID] = mapped_column(ForeignKey("books.id"), index=True)
    is_written_off: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    written_off_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    write_off_reason: Mapped[str | None] = mapped_column(String(20), nullable=True)
    written_off_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
