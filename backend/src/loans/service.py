from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from src.loans.models import LoansModel
from zoneinfo import ZoneInfo
from src.loans.repository import LoansRepository
from src.loans.schemas import LoanOut, LoanBookOut, LoanHistoryOut, LoanReaderOut, LoanStatus


def loan_details(loan, book, reader, today=None, *, as_of=False):
    today = today or datetime.now(ZoneInfo("Europe/Moscow")).date()
    data = LoanOut.model_validate(loan).model_dump()
    zone = ZoneInfo("Europe/Moscow")

    def local_date(value):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(zone).date()

    if as_of:
        for field in ("returned_at", "lost_at"):
            if data[field] is not None and local_date(data[field]) > today:
                data[field] = None
    closed_at = data["lost_at"] or data["returned_at"]
    end_date = local_date(closed_at) if closed_at is not None else today
    overdue_days = max(0, (end_date - loan.due_date).days)
    return LoanHistoryOut(
        **data,
        status=LoanStatus.lost if data["lost_at"] is not None else (
            LoanStatus.returned if data["returned_at"] is not None else LoanStatus.active),
        overdue=overdue_days > 0, overdue_days=overdue_days,
        book=LoanBookOut.model_validate(book), reader=LoanReaderOut.model_validate(reader)
    )


class LoansService:
    def __init__(self, loans_repo: LoansRepository):
        self.loans_repo = loans_repo

    async def get_reader_loans(self, reader_id, session, loan_status, skip, limit, overdue=None):
        return await self.get_history(session, loan_status, overdue, skip, limit, reader_id)

    async def get_history(self, session, loan_status, overdue, skip, limit, reader_id=None):
        today = datetime.now(ZoneInfo("Europe/Moscow")).date()
        rows, total = await self.loans_repo.get_history(
            session, loan_status, overdue, today, skip, limit, reader_id
        )
        data = [loan_details(loan, book, reader, today) for loan, book, reader in rows]
        return {"success": True, "data": data, "total": total, "skip": skip, "limit": limit}


    async def issue(self, data, current_user, session):
        issued_at = datetime.now(timezone.utc)
        today = issued_at.astimezone(ZoneInfo("Europe/Moscow")).date()
        if data.due_date < today:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "Срок возврата не может быть в прошлом",
                        "error": "INVALID_DUE_DATE"}
            )
        copy = await self.loans_repo.lock_copy(data.copy_id, session)
        if copy is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={
                "success": False, "message": "Экземпляр не найден", "error": "COPY_NOT_FOUND"})
        if copy.is_written_off:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={
                "success": False, "message": "Экземпляр списан", "error": "COPY_WRITTEN_OFF"})
        if await self.loans_repo.get_active_for_copy(copy.id, session) is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={
                "success": False, "message": "Экземпляр уже выдан", "error": "COPY_ALREADY_LOANED"})
        book = await self.loans_repo.get_book(copy.book_id, session)
        reader = await self.loans_repo.get_reader_by_card(data.reader_card, session)
        if reader is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"success": False, "message": "Читатель не найден", "error": "READER_NOT_FOUND"}
            )
        loan = LoansModel(copy_id=copy.id, reader_id=reader.id, librarian_id=current_user.id,
                          issued_at=issued_at, due_date=data.due_date, returned_at=None)
        try:
            await self.loans_repo.create(loan, session)
            result = loan_details(loan, book, reader)
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            original = exc.orig
            constraint = (getattr(getattr(original, "diag", None), "constraint_name", None)
                          or getattr(original, "constraint_name", None)
                          or getattr(getattr(original, "__cause__", None), "constraint_name", None))
            if constraint != "uq_loans_active_copy":
                raise
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"success": False, "message": "Экземпляр уже выдан, повторите попытку",
                        "error": "COPY_ALREADY_LOANED"}
            ) from exc
        return {"success": True, "data": result}

    async def return_book(self, copy_id, session):
        copy = await self.loans_repo.lock_copy(copy_id, session)
        if copy is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={
                "success": False, "message": "Экземпляр не найден", "error": "COPY_NOT_FOUND"})
        active = await self.loans_repo.get_active_for_copy(copy_id, session)
        if active is None:
            latest = await self.loans_repo.get_latest_for_copy(copy_id, session)
            if latest is not None and latest.lost_at is not None:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={
                    "success": False, "message": "Выдача закрыта как утраченная", "error": "LOAN_LOST"})
            if latest is not None:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={
                    "success": False, "message": "Книга уже возвращена", "error": "LOAN_ALREADY_RETURNED"})
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={
                "success": False, "message": "У экземпляра нет активной выдачи", "error": "NO_ACTIVE_LOAN"})
        loan = await self.loans_repo.mark_returned(active.id, datetime.now(timezone.utc), session)
        details = await self.loans_repo.get_details(loan.id, session)
        result = loan_details(*details)
        await session.commit()
        return {"success": True, "data": result}
