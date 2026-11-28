from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
import hashlib
import json
from fastapi import HTTPException, status
from src.integration.repository import IntegrationRepository
from src.integration.schemas import PurchaseImportOut, OverdueReportStatus, WriteOffReportItem
from src.loans.service import LoansService, loan_details
from src.loans.schemas import LoanStatus


class IntegrationService:
    def __init__(self, integration_repo: IntegrationRepository, loans_service: LoansService):
        self.integration_repo = integration_repo
        self.loans_service = loans_service

    async def import_purchase(self, data, session):
        # Normalize line order and combine duplicate positions for retry comparison.
        positions = {}
        for item in data.books:
            key = (item.title, item.author, item.publication_year, item.publisher, item.isbn, item.page_count)
            positions[key] = positions.get(key, 0) + item.quantity
        canonical = sorted(((*key, quantity) for key, quantity in positions.items()), key=lambda row: json.dumps(row, ensure_ascii=False))
        payload_hash = hashlib.sha256(json.dumps(canonical, ensure_ascii=False).encode()).hexdigest()
        try:
            await self.integration_repo.lock_imports(session)
            previous = await self.integration_repo.get_document(data.document_id, session)
            if previous is not None:
                if previous.payload_hash != payload_hash:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail={"success": False, "message": "Документ уже загружен с другими данными",
                                "error": "PURCHASE_DOCUMENT_CONFLICT"}
                    )
                result = PurchaseImportOut(**previous.result)
                result.already_imported = True
                await session.commit()
                return {"success": True, "data": result}
            created_books = 0
            imported = []
            # One result position per edition, even if the document repeats a line.
            for key, quantity in sorted(positions.items(), key=lambda entry: json.dumps(entry[0], ensure_ascii=False)):
                item = next(item for item in data.books if
                            (item.title, item.author, item.publication_year, item.publisher, item.isbn, item.page_count) == key)
                book = await self.integration_repo.find_book(item, session)
                if book is None:
                    book = await self.integration_repo.create_book(item, session)
                    created_books += 1
                await self.integration_repo.add_copies(book.id, quantity, session)
                imported.append({"book_id": book.id, "quantity": quantity})
            result = PurchaseImportOut(
                document_id=data.document_id, already_imported=False,
                created_books=created_books, created_copies=sum(positions.values()), books=imported
            )
            await self.integration_repo.save_document(
                data.document_id, payload_hash, result.model_dump(mode="json"), session
            )
            await session.commit()
            return {"success": True, "data": result}
        except Exception:
            await session.rollback()
            raise


    async def get_overdue_report(self, session, report_status, skip, limit, date_from=None, date_to=None):
        if (date_from is None) != (date_to is None):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={
                "success": False, "message": "Укажите обе даты периода: date_from и date_to",
                "error": "INVALID_REPORT_PERIOD"})
        loan_status = None if report_status == OverdueReportStatus.all else LoanStatus(report_status.value)
        if date_from is None:
            return await self.loans_service.get_history(
                session, loan_status=loan_status, overdue=True, skip=skip, limit=limit
            )
        _, end = self.period_bounds(date_from, date_to)
        if date_to > datetime.now(ZoneInfo("Europe/Moscow")).date():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={
                "success": False, "message": "Окончание периода не может быть в будущем",
                "error": "INVALID_REPORT_PERIOD"})
        rows, total = await self.integration_repo.overdue_period_report(
            date_from, date_to, end, loan_status, skip, limit, session
        )
        return {"success": True, "date_from": date_from, "date_to": date_to,
                "data": [loan_details(loan, book, reader, date_to, as_of=True) for loan, book, reader in rows],
                "total": total, "skip": skip, "limit": limit}


    @staticmethod
    def period_bounds(date_from, date_to):
        if date_from > date_to:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={
                "success": False, "message": "Начало периода не может быть позже окончания",
                "error": "INVALID_REPORT_PERIOD"})
        try:
            zone = ZoneInfo("Europe/Moscow")
            start = datetime.combine(date_from, time.min, zone).astimezone(timezone.utc)
            end = datetime.combine(date_to + timedelta(days=1), time.min, zone).astimezone(timezone.utc)
        except (OverflowError, ValueError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={
                "success": False, "message": "Даты периода вне допустимого диапазона",
                "error": "INVALID_REPORT_PERIOD"}) from exc
        return start, end

    async def get_write_off_report(self, date_from, date_to, skip, limit, session):
        start, end = self.period_bounds(date_from, date_to)
        rows, total = await self.integration_repo.write_off_report(start, end, skip, limit, session)
        data = [WriteOffReportItem(
            copy_id=copy.id, book_id=book.id, title=book.title, author=book.author, isbn=book.isbn,
            written_off_at=copy.written_off_at, write_off_reason=copy.write_off_reason,
            written_off_by=copy.written_off_by
        ) for copy, book in rows]
        return {"success": True, "date_from": date_from, "date_to": date_to,
                "data": data, "total": total, "skip": skip, "limit": limit}
