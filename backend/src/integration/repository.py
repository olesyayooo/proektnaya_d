from sqlalchemy import select, text, func, case
from src.books.models import BooksModel, BookCopiesModel
from src.integration.models import PurchaseImportModel
from src.loans.models import LoansModel
from src.auth.models import UsersModel
from src.loans.repository import MoscowDate


class IntegrationRepository:
    async def lock_imports(self, session):
        # Serialize local imports, also preventing duplicate catalog rows from
        # different purchase documents arriving concurrently.
        if session.get_bind().dialect.name == "postgresql":
            await session.execute(text("SELECT pg_advisory_xact_lock(847231901)"))

    async def get_document(self, document_id, session):
        return await session.scalar(select(PurchaseImportModel).where(
            PurchaseImportModel.document_id == document_id
        ))

    async def find_book(self, data, session):
        return await session.scalar(select(BooksModel).where(
            BooksModel.title == data.title,
            BooksModel.author == data.author,
            BooksModel.publication_year == data.publication_year,
            BooksModel.publisher == data.publisher,
            BooksModel.isbn == data.isbn,
            BooksModel.page_count == data.page_count,
        ).order_by(BooksModel.id).limit(1))

    async def create_book(self, data, session):
        book = BooksModel(**data.model_dump(exclude={"quantity"}))
        session.add(book)
        await session.flush()
        return book

    async def add_copies(self, book_id, quantity, session):
        for _ in range(quantity):
            session.add(BookCopiesModel(book_id=book_id))
        await session.flush()

    async def save_document(self, document_id, payload_hash, result, session):
        session.add(PurchaseImportModel(document_id=document_id, payload_hash=payload_hash, result=result))
        await session.flush()


    async def write_off_report(self, start, end, skip, limit, session):
        conditions = [BookCopiesModel.is_written_off.is_(True),
                      BookCopiesModel.written_off_at >= start, BookCopiesModel.written_off_at < end]
        total = await session.scalar(select(func.count()).select_from(BookCopiesModel).where(*conditions))
        rows = await session.execute(
            select(BookCopiesModel, BooksModel)
            .join(BooksModel, BookCopiesModel.book_id == BooksModel.id).where(*conditions)
            .order_by(BookCopiesModel.written_off_at, BookCopiesModel.id).offset(skip).limit(limit)
        )
        return rows.all(), total


    async def overdue_period_report(self, date_from, date_to, end, loan_status, skip, limit, session):
        closed_at = func.coalesce(LoansModel.lost_at, LoansModel.returned_at)
        state = case(
            ((LoansModel.lost_at.is_not(None)) & (LoansModel.lost_at < end), "lost"),
            ((LoansModel.returned_at.is_not(None)) & (LoansModel.returned_at < end), "returned"),
            else_="active",
        )
        overdue_end = case((closed_at < end, MoscowDate(closed_at)), else_=date_to)
        conditions = [LoansModel.issued_at < end,
                      LoansModel.due_date < date_to,
                      overdue_end > LoansModel.due_date,
                      overdue_end >= date_from]
        if loan_status is not None:
            conditions.append(state == loan_status.value)
        total = await session.scalar(select(func.count()).select_from(LoansModel).where(*conditions))
        rows = await session.execute(
            select(LoansModel, BooksModel, UsersModel)
            .join(BookCopiesModel, LoansModel.copy_id == BookCopiesModel.id)
            .join(BooksModel, BookCopiesModel.book_id == BooksModel.id)
            .join(UsersModel, LoansModel.reader_id == UsersModel.id)
            .where(*conditions).order_by(LoansModel.issued_at, LoansModel.id)
            .offset(skip).limit(limit)
        )
        return rows.all(), total
