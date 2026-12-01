from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Query, Path
from src.auth.dependencies import OptionalAuthDep, LibrarianDep
from src.books.dependencies import BooksServiceDep
from src.books.schemas import BookEditionUpdate, BookOut, LibrarianBookOut, WriteOffRequest, BookCopyOut, CopyDetailsOut
from src.common.schemas import ResponseSchema, PaginatedResponseSchema
from src.database import SessionDep

books_router = APIRouter(prefix="/books", tags=["books"])


@books_router.get("", response_model=PaginatedResponseSchema[list[BookOut]])
async def catalog(
    optional_user: OptionalAuthDep,
    session: SessionDep,
    books_service: BooksServiceDep,
    search: Annotated[str | None, Query(max_length=300)] = None,
    available: bool | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await books_service.catalog(session, search, available, skip, limit)


@books_router.get("/manage", response_model=PaginatedResponseSchema[list[BookOut]])
async def manage_catalog(
    current_user: LibrarianDep,
    session: SessionDep,
    books_service: BooksServiceDep,
    isbn: Annotated[str | None, Query(min_length=1, max_length=32)] = None,
    search: Annotated[str | None, Query(max_length=300)] = None,
    written_off: bool | None = None,
    available: bool | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await books_service.catalog(session, search, available, skip, limit,
                                       include_written_off=True, isbn=isbn, written_off=written_off)


@books_router.get("/copies/{copy_id}", response_model=ResponseSchema[CopyDetailsOut])
async def find_copy(
    copy_id: Annotated[int, Path(gt=0)],
    current_user: LibrarianDep,
    session: SessionDep,
    books_service: BooksServiceDep,
):
    return await books_service.get_copy(copy_id, session)


@books_router.get("/{book_id}", response_model=ResponseSchema[LibrarianBookOut | BookOut])
async def get_book(
    book_id: UUID,
    optional_user: OptionalAuthDep,
    session: SessionDep,
    books_service: BooksServiceDep,
):
    return await books_service.get_book(book_id, optional_user, session)


@books_router.post("/{book_id}/write-off", response_model=ResponseSchema[BookCopyOut])
async def write_off_book(
    book_id: UUID,
    data: WriteOffRequest,
    current_user: LibrarianDep,
    session: SessionDep,
    books_service: BooksServiceDep,
):
    return await books_service.write_off(book_id, data, current_user, session)


@books_router.patch("/{book_id}/edition", response_model=ResponseSchema[LibrarianBookOut])
async def update_edition(book_id: UUID, data: BookEditionUpdate, current_user: LibrarianDep,
                         session: SessionDep, books_service: BooksServiceDep):
    return await books_service.update_edition(book_id, data, current_user, session)
