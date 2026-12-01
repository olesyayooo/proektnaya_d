import re
from sqlalchemy import select, exists, func, case, or_
from src.books.models import BooksModel, BookCopiesModel
from src.loans.models import LoansModel


def active_loan():
    return exists(select(LoansModel.id).where(
        LoansModel.copy_id == BookCopiesModel.id,
        LoansModel.returned_at.is_(None), LoansModel.lost_at.is_(None)
    )).correlate(BookCopiesModel)


def copy_count(*conditions):
    return select(func.count()).select_from(BookCopiesModel).where(
        BookCopiesModel.book_id == BooksModel.id, *conditions
    ).correlate(BooksModel).scalar_subquery()


def book_counts():
    total = copy_count(BookCopiesModel.is_written_off.is_(False))
    available = copy_count(BookCopiesModel.is_written_off.is_(False), ~active_loan())
    written_off = copy_count(BookCopiesModel.is_written_off.is_(True))
    return total, available, written_off


class BooksRepository:
    async def catalog(self, session, search, available, skip, limit, include_written_off=False,
                      isbn=None, written_off=None):
        total_copies, free_copies, off_copies = book_counts()
        conditions = []
        if not include_written_off:
            conditions.append(total_copies > 0)
        if written_off is True:
            conditions.extend([total_copies == 0, off_copies > 0])
        elif written_off is False:
            conditions.append(total_copies > 0)
        if isbn is not None:
            conditions.append(BooksModel.isbn == isbn.replace('-', '').replace(' ', '').upper())
        tokens = re.findall(r'\w+', (search or '').lower(), flags=re.UNICODE)
        for token in tokens:
            conditions.append(or_(BooksModel.title.icontains(token, autoescape=True),
                                  BooksModel.author.icontains(token, autoescape=True)))
        if available is not None:
            conditions.append(free_copies > 0 if available else free_copies == 0)
        total = await session.scalar(select(func.count()).select_from(BooksModel).where(*conditions))
        query = select(BooksModel, total_copies, free_copies, off_copies).where(*conditions)
        if tokens:
            phrase = ' '.join(tokens)
            query = query.order_by(case((func.lower(BooksModel.title) == phrase, 0),
                                       (func.lower(BooksModel.author) == phrase, 1), else_=2))
        result = await session.execute(query.order_by(BooksModel.title, BooksModel.id).offset(skip).limit(limit))
        return result.all(), total

    async def get_book(self, book_id, session):
        result = await session.execute(select(BooksModel, *book_counts()).where(BooksModel.id == book_id))
        return result.one_or_none()

    async def get_copies(self, book_id, session):
        return (await session.scalars(select(BookCopiesModel).where(
            BookCopiesModel.book_id == book_id).order_by(BookCopiesModel.id))).all()

    async def lock_copy(self, book_id, copy_id, session):
        return await session.scalar(select(BookCopiesModel).where(
            BookCopiesModel.id == copy_id, BookCopiesModel.book_id == book_id
        ).with_for_update().execution_options(populate_existing=True))

    async def lock_active_loan(self, copy_id, session):
        return await session.scalar(select(LoansModel).where(
            LoansModel.copy_id == copy_id, LoansModel.returned_at.is_(None), LoansModel.lost_at.is_(None)
        ).with_for_update().execution_options(populate_existing=True))


    async def find_copy(self, copy_id, session):
        return await session.scalar(select(BookCopiesModel).where(BookCopiesModel.id == copy_id))


    async def lock_book(self, book_id, session):
        return await session.scalar(select(BooksModel).where(BooksModel.id == book_id)
                                    .with_for_update().execution_options(populate_existing=True))
