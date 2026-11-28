from datetime import date
from typing import Annotated
from fastapi import APIRouter, Query
from src.database import SessionDep
from src.common.schemas import ResponseSchema
from src.integration.dependencies import IntegrationServiceDep, IntegrationKeyDep
from src.integration.schemas import PurchaseImport, PurchaseImportOut, OverdueReportStatus, PeriodReportOut, WriteOffReportItem, OverdueReportOut

integration_router = APIRouter(prefix="/integration", tags=["integration"])


@integration_router.post("/purchases", response_model=ResponseSchema[PurchaseImportOut])
async def import_purchase(
    data: PurchaseImport,
    integration_key: IntegrationKeyDep,
    session: SessionDep,
    integration_service: IntegrationServiceDep,
):
    return await integration_service.import_purchase(data, session)


@integration_router.get("/overdue-report", response_model=OverdueReportOut)
async def get_overdue_report(
    integration_key: IntegrationKeyDep,
    session: SessionDep,
    integration_service: IntegrationServiceDep,
    report_status: Annotated[OverdueReportStatus, Query(alias="status")] = OverdueReportStatus.active,
    date_from: Annotated[date | None, Query(description="Начало периода включительно, Europe/Moscow")] = None,
    date_to: Annotated[date | None, Query(description="Конец периода включительно; состояние и дни на эту дату")] = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
):
    return await integration_service.get_overdue_report(session, report_status, skip, limit, date_from, date_to)


@integration_router.get("/write-offs-report", response_model=PeriodReportOut[WriteOffReportItem])
async def get_write_offs_report(
    integration_key: IntegrationKeyDep,
    session: SessionDep,
    integration_service: IntegrationServiceDep,
    date_from: Annotated[date, Query(description="Первый день периода включительно, Europe/Moscow")],
    date_to: Annotated[date, Query(description="Последний день периода включительно, Europe/Moscow")],
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
):
    return await integration_service.get_write_off_report(date_from, date_to, skip, limit, session)
