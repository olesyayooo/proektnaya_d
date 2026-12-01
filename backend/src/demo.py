from sqlalchemy.dialects.postgresql import insert
from sqlalchemy import update

from src.auth.models import UsersModel
from src.auth.schemas import UserRole
from src.auth.security import hash_password
from src.configs import settings
from src.database import new_session
from src.integration.repository import IntegrationRepository
from src.integration.schemas import PurchaseImport
from src.integration.service import IntegrationService
from src.loans.repository import LoansRepository
from src.loans.service import LoansService


async def seed_demo():
    if not (settings.DEMO_LIBRARIAN_PASSWORD or settings.DEMO_READER_PASSWORD):
        return

    accounts = (
        ("librarian@library17.ru", "Библиотекарь", UserRole.librarian, settings.DEMO_LIBRARIAN_PASSWORD, None),
        ("reader@library17.ru", "Анна Смирнова", UserRole.reader, settings.DEMO_READER_PASSWORD, 1700000017),
    )
    async with new_session() as session:
        for email, name, role, password, card in accounts:
            if password:
                statement = insert(UsersModel).values(
                    email=email, name=name, role=role, reader_card=card,
                    hashed_password=hash_password(password.get_secret_value()),
                )
                await session.execute(statement.on_conflict_do_nothing(index_elements=["email"]))
        # Rename only the original demo placeholder; preserve names edited by users.
        if settings.DEMO_READER_PASSWORD:
            await session.execute(update(UsersModel).where(
                UsersModel.email == "reader@library17.ru",
                UsersModel.role == UserRole.reader,
                UsersModel.name == "Читатель",
            ).values(name="Анна Смирнова"))
        await session.commit()

        if settings.DEMO_READER_PASSWORD and settings.DEMO_LIBRARIAN_PASSWORD:
            editions = [
                ("Мастер и Маргарита", "Михаил Булгаков", 2023, "Азбука", 3),
                ("Гордость и предубеждение", "Джейн Остин", 2022, "Эксмо", 2),
                ("Маленький принц", "Антуан де Сент-Экзюпери", 2024, "АСТ", 4),
                ("451 градус по Фаренгейту", "Рэй Брэдбери", 2023, "Эксмо", 2),
                ("Отцы и дети", "Иван Тургенев", 2022, "Азбука", 3),
                ("Приключения Шерлока Холмса", "Артур Конан Дойл", 2024, "АСТ", 2),
            ]
            purchase = PurchaseImport(document_id="library17-demo-catalog-v1", books=[
                dict(title=title, author=author, publication_year=year, publisher=publisher, quantity=quantity)
                for title, author, year, publisher, quantity in editions
            ])
            service = IntegrationService(IntegrationRepository(), LoansService(LoansRepository()))
            await service.import_purchase(purchase, session)
