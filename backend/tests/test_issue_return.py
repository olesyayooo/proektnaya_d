import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from uuid import uuid4
from unittest.mock import AsyncMock
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException
from fastapi.testclient import TestClient
import test_library
from main import app
from src.database import get_db
from src.auth.dependencies import get_current_user
from src.loans.service import LoansService
from src.loans.schemas import LoanCreate


class IssueReturnTests(unittest.IsolatedAsyncioTestCase):
    tearDown = test_library.LibraryTests.tearDown

    def setUp(self):
        test_library.LibraryTests.setUp(self)
        self.reader.reader_card = 1234567890
        self.db.commit()
        self.book_id = self.book.id
        self.loan_id = self.loan.id
        self.today = datetime.now(ZoneInfo('Europe/Moscow')).date()
        async def session_override():
            yield self.session
        app.dependency_overrides[get_db] = session_override
        self.client = TestClient(app)
        self.body = {'copy_id': str(self.copy.id), 'reader_card': 1234567890, 'due_date': self.today.isoformat()}

    def login(self, user):
        app.dependency_overrides[get_current_user] = lambda: user

    def test_return_issue_and_availability(self):
        self.login(self.librarian)
        blocked = self.client.post('/loans', json=self.body)
        self.assertEqual(blocked.status_code, 409, blocked.text)
        self.assertEqual(blocked.json()['detail']['error'], 'COPY_ALREADY_LOANED')
        returned = self.client.post('/loans/return', json={'copy_id': str(self.copy.id)})
        self.assertEqual(returned.status_code, 200, returned.text)
        timestamp = returned.json()['data']['returned_at']
        self.assertIsNotNone(timestamp)
        self.assertTrue(self.client.get(f'/books/{self.book_id}').json()['data']['available'])
        repeated = self.client.post('/loans/return', json={'copy_id': str(self.copy.id)})
        self.assertEqual(repeated.status_code, 409)
        self.assertEqual(repeated.json()['detail']['error'], 'LOAN_ALREADY_RETURNED')
        issued = self.client.post('/loans', json=self.body)
        self.assertEqual(issued.status_code, 201, issued.text)
        data = issued.json()['data']
        self.assertEqual(data['reader_id'], str(self.reader.id))
        self.assertEqual(data['librarian_id'], str(self.librarian.id))
        self.assertEqual(data['copy_id'], str(self.copy.id))
        self.assertIsNone(data['returned_at'])
        self.assertFalse(self.client.get(f'/books/{self.book_id}').json()['data']['available'])
        self.login(self.reader)
        active = self.client.get('/loans/me?status=active').json()
        self.assertEqual(active['total'], 1)
        self.assertEqual(active['data'][0]['id'], data['id'])
        self.assertEqual(self.client.get('/loans/me?status=returned').json()['total'], 1)

    def test_errors_and_authorization(self):
        for path, body in [('/loans', self.body), ('/loans/return', {'copy_id': str(self.copy.id)})]:
            self.assertEqual(self.client.post(path, json=body).status_code, 401)
            self.login(self.reader)
            self.assertEqual(self.client.post(path, json=body).status_code, 403)
            app.dependency_overrides.pop(get_current_user)
        self.login(self.librarian)
        self.client.post('/loans/return', json={'copy_id': str(self.copy.id)})
        cases = [
            ({**self.body, 'copy_id': str(uuid4())}, 404, 'COPY_NOT_FOUND'),
            ({**self.body, 'reader_card': 999999}, 404, 'READER_NOT_FOUND'),
            ({**self.body, 'due_date': (self.today - timedelta(days=1)).isoformat()}, 400, 'INVALID_DUE_DATE'),
        ]
        for body, code, error in cases:
            response = self.client.post('/loans', json=body)
            self.assertEqual(response.status_code, code, response.text)
            self.assertEqual(response.json()['detail']['error'], error)
        self.assertEqual(self.client.post('/loans', json={**self.body, 'reader_card': -1}).status_code, 422)
        missing = self.client.post('/loans/return', json={'copy_id': str(uuid4())})
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()['detail']['error'], 'COPY_NOT_FOUND')

    async def test_unique_constraint_conflict_handling(self):
        repo = AsyncMock()
        repo.get_reader_by_card.return_value = self.reader
        repo.lock_copy.return_value = self.copy
        repo.get_active_for_copy.return_value = None
        original = Exception('duplicate')
        original.constraint_name = 'uq_loans_active_copy'
        repo.create.side_effect = IntegrityError('insert', {}, original)
        session = AsyncMock()
        service = LoansService(repo)
        with self.assertRaises(HTTPException) as caught:
            await service.issue(LoanCreate(**self.body), self.librarian, session)
        self.assertEqual(caught.exception.status_code, 409)
        session.rollback.assert_awaited_once()
        original.constraint_name = 'some_other_constraint'
        with self.assertRaises(IntegrityError):
            await service.issue(LoanCreate(**self.body), self.librarian, session)


    def test_issue_uses_selected_copy_and_uuid_contract(self):
        from src.books.models import BookCopiesModel
        spare = BookCopiesModel(book_id=self.book_id)
        self.db.add(spare)
        self.db.commit()
        spare_id = str(spare.id)
        self.login(self.librarian)
        # A free copy exists, but the selected copy is busy: do not silently choose another.
        self.assertEqual(self.client.post('/loans', json=self.body).status_code, 409)
        selected = self.client.post('/loans', json={**self.body, 'copy_id': spare_id})
        self.assertEqual(selected.status_code, 201, selected.text)
        self.assertEqual(selected.json()['data']['copy_id'], spare_id)
        returned = self.client.post('/loans/return', json={'copy_id': spare_id})
        self.assertEqual(returned.status_code, 200, returned.text)
        self.assertEqual(returned.json()['data']['id'], selected.json()['data']['id'])
        self.assertIsNone(self.db.get(type(self.loan), self.loan_id).returned_at)
        for invalid in [0, -1, 999999, '999999', 'not-a-uuid', 1.5]:
            self.assertEqual(self.client.post('/loans', json={**self.body, 'copy_id': invalid}).status_code, 422)
            self.assertEqual(self.client.post('/loans/return', json={'copy_id': invalid}).status_code, 422)
        self.assertEqual(self.client.post('/loans', json={
            'book_id': str(self.book_id), 'reader_card': 1234567890, 'due_date': self.today.isoformat()
        }).status_code, 422)
