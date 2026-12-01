from fastapi import HTTPException, status
from datetime import datetime, timezone
from src.auth.schemas import UserRole
from src.books.repository import BooksRepository
from src.books.schemas import BookOut, LibrarianBookOut, BookCopyOut, WriteOffReason, CopyDetailsOut
from src.loans.repository import LoansRepository
from src.loans.service import loan_details


def book_data(book, total_copies, available_copies, written_off_copies):
    return {"id": book.id, "title": book.title, "author": book.author,
            "publication_year": book.publication_year, "publisher": book.publisher,
            "isbn": book.isbn, "page_count": book.page_count,
            "available": available_copies > 0, "total_copies": total_copies,
            "available_copies": available_copies, "written_off_copies": written_off_copies}


class BooksService:
    def __init__(self, books_repo: BooksRepository, loans_repo: LoansRepository):
        self.books_repo = books_repo
        self.loans_repo = loans_repo

    async def catalog(self, session, search, available, skip, limit, include_written_off=False, isbn=None, written_off=None):
        rows, total = await self.books_repo.catalog(session, search, available, skip, limit, include_written_off, isbn, written_off)
        return {"success": True, "data": [BookOut(**book_data(*row)) for row in rows],
                "total": total, "skip": skip, "limit": limit}

    async def get_book(self, book_id, current_user, session):
        row = await self.books_repo.get_book(book_id, session)
        is_librarian = current_user is not None and current_user.role == UserRole.librarian
        if row is None or (not is_librarian and row[1] == 0):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "success": False,
                    "message": "Книга не найдена",
                    "error": "BOOK_NOT_FOUND"
                }
            )
        data = book_data(*row)
        if is_librarian:
            loans = await self.loans_repo.get_active_for_book(book_id, session)
            copies = await self.books_repo.get_copies(book_id, session)
            book = LibrarianBookOut(**data, active_loans=[loan_details(*loan) for loan in loans],
                                    copies=[BookCopyOut.model_validate(copy) for copy in copies])
        else:
            book = BookOut(**data)
        return {"success": True, "data": book}


    async def write_off(self, book_id, data, current_user, session):
        try:
            copy = await self.books_repo.lock_copy(book_id, data.copy_id, session)
            if copy is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={
                    "success": False, "message": "Экземпляр книги не найден", "error": "COPY_NOT_FOUND"})
            if copy.is_written_off:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={
                    "success": False, "message": "Экземпляр уже списан", "error": "COPY_ALREADY_WRITTEN_OFF"})
            loan = await self.books_repo.lock_active_loan(copy.id, session)
            if loan is not None and data.reason != WriteOffReason.lost:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={
                    "success": False, "message": "Сначала оформите возврат книги", "error": "COPY_ON_LOAN"})
            now = datetime.now(timezone.utc)
            if loan is not None:
                loan.lost_at = now
            copy.is_written_off = True
            copy.written_off_at = now
            copy.write_off_reason = data.reason.value
            copy.written_off_by = current_user.id
            await session.flush()
            result = BookCopyOut.model_validate(copy)
            await session.commit()
            return {"success": True, "data": result}
        except Exception:
            await session.rollback()
            raise


    async def get_copy(self, copy_id, session):
        copy = await self.books_repo.find_copy(copy_id, session)
        if copy is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={
                "success": False, "message": "Экземпляр не найден", "error": "COPY_NOT_FOUND"})
        book = await self.books_repo.get_book(copy.book_id, session)
        loans = await self.loans_repo.get_active_for_book(copy.book_id, session)
        active = next((loan_details(*row) for row in loans if row[0].copy_id == copy_id), None)
        result = CopyDetailsOut(**BookCopyOut.model_validate(copy).model_dump(),
                                book=BookOut(**book_data(*book)), active_loan=active)
        return {"success": True, "data": result}


    async def update_edition(self, book_id, data, current_user, session):
        try:
            book = await self.books_repo.lock_book(book_id, session)
            if book is None:
                raise HTTPException(status_code=404, detail={"message": "Книга не найдена", "error": "BOOK_NOT_FOUND"})
            for field, value in data.model_dump().items():
                setattr(book, field, value)
            await session.flush()
            result = await self.get_book(book_id, current_user, session)
            await session.commit()
            return result
        except Exception:
            await session.rollback()
            raise
