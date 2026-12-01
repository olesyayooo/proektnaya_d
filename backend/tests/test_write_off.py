import unittest
from uuid import uuid4
from unittest.mock import patch
from fastapi.testclient import TestClient
import test_library
from main import app
from src.database import get_db
from src.auth.dependencies import get_current_user, get_optional_user
from src.books.models import BookCopiesModel
from src.books.schemas import WriteOffRequest
from src.loans.models import LoansModel


class WriteOffTests(unittest.IsolatedAsyncioTestCase):
    tearDown = test_library.LibraryTests.tearDown

    def setUp(self):
        test_library.LibraryTests.setUp(self)
        self.book.isbn = '9785170903964'
        self.reader.reader_card = 1234567890
        self.db.commit()
        self.book_id, self.copy_id, self.loan_id = self.book.id, self.copy.id, self.loan.id
        async def session_override():
            yield self.session
        app.dependency_overrides[get_db] = session_override
        self.client = TestClient(app)

    def login(self, user):
        app.dependency_overrides[get_current_user] = lambda: user
        app.dependency_overrides[get_optional_user] = lambda: user

    def write_off(self, reason, copy_id=None):
        return self.client.post(f'/books/{self.book_id}/write-off', json={
            'copy_id': str(self.copy_id if copy_id is None else copy_id), 'reason': reason})

    def test_lost_closes_loan_preserves_history_and_hides_catalog(self):
        self.login(self.librarian)
        response = self.write_off('lost')
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()['data']['is_written_off'])
        self.assertEqual(response.json()['data']['written_off_by'], str(self.librarian.id))
        self.db.expire_all()
        loan = self.db.get(LoansModel, self.loan_id)
        self.assertIsNotNone(loan.lost_at)
        self.assertIsNone(loan.returned_at)
        self.assertEqual(self.client.get('/books').json()['total'], 0)
        self.assertEqual(self.client.get('/books/manage?isbn=978-5-17-090396-4&written_off=true').json()['total'], 1)
        details = self.client.get(f'/books/{self.book_id}').json()['data']
        self.assertEqual(details['written_off_copies'], 1)
        self.assertEqual(details['total_copies'], 0)
        self.assertEqual(details['active_loans'], [])
        self.assertTrue(details['copies'][0]['is_written_off'])
        self.assertEqual(self.write_off('lost').status_code, 409)
        self.assertEqual(self.client.post('/loans/return', json={'copy_id': str(self.copy_id)}).json()['detail']['error'], 'LOAN_LOST')
        self.assertEqual(self.client.get('/loans?status=lost').json()['total'], 1)
        self.login(self.reader)
        self.assertEqual(self.client.get(f'/books/{self.book_id}').status_code, 404)
        self.assertEqual(self.client.get('/loans/me?status=lost').json()['total'], 1)
        self.login(self.librarian)
        issued = self.client.post('/loans', json={'copy_id': str(self.copy_id), 'reader_card': 1234567890, 'due_date': '2099-01-01'})
        self.assertEqual(issued.json()['detail']['error'], 'COPY_WRITTEN_OFF')

    def test_damaged_outdated_require_return_and_counts_exclude_written_off(self):
        self.login(self.librarian)
        for reason in ['damaged', 'outdated']:
            response = self.write_off(reason)
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json()['detail']['error'], 'COPY_ON_LOAN')
        self.assertEqual(self.client.post('/loans/return', json={'copy_id': str(self.copy_id)}).status_code, 200)
        spare = BookCopiesModel(book_id=self.book_id)
        self.db.add(spare)
        self.db.commit()
        self.assertEqual(self.write_off('damaged').status_code, 200)
        book = self.client.get('/books').json()['data'][0]
        self.assertEqual((book['total_copies'], book['available_copies'], book['written_off_copies']), (1, 1, 1))
        self.assertEqual(book['isbn'], '9785170903964')
        self.assertEqual(self.client.get('/books/manage?written_off=true').json()['total'], 0)
        self.assertEqual(self.write_off('outdated', spare.id).status_code, 200)
        self.assertEqual(self.client.get('/books').json()['total'], 0)

    def test_permissions_and_bad_input(self):
        self.assertEqual(self.write_off('lost').status_code, 401)
        self.assertEqual(self.client.get('/books/manage').status_code, 401)
        self.login(self.reader)
        self.assertEqual(self.write_off('lost').status_code, 403)
        self.assertEqual(self.client.get('/books/manage').status_code, 403)
        self.login(self.librarian)
        self.assertEqual(self.write_off('wrong').status_code, 422)
        self.assertEqual(self.write_off('lost', uuid4()).status_code, 404)
        self.assertEqual(self.write_off('lost', 999999).status_code, 422)
        wrong_book = self.client.post(f'/books/{uuid4()}/write-off', json={'copy_id': str(self.copy_id), 'reason': 'lost'})
        self.assertEqual(wrong_book.status_code, 404)

    async def test_write_off_rolls_back_loan_and_copy_together(self):
        with patch.object(self.session, 'commit', side_effect=RuntimeError('failure')):
            with self.assertRaises(RuntimeError):
                await self.service.write_off(self.book_id, WriteOffRequest(copy_id=self.copy_id, reason='lost'), self.librarian, self.session)
        self.db.expire_all()
        self.assertFalse(self.db.get(BookCopiesModel, self.copy_id).is_written_off)
        self.assertIsNone(self.db.get(LoansModel, self.loan_id).lost_at)


    def test_lookup_by_copy_uuid(self):
        path = f'/books/copies/{self.copy_id}'
        self.assertEqual(self.client.get(path).status_code, 401)
        self.login(self.reader)
        self.assertEqual(self.client.get(path).status_code, 403)
        self.login(self.librarian)
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()['data']
        self.assertEqual(data['id'], str(self.copy_id))
        self.assertIsInstance(data['id'], str)
        self.assertEqual(data['book']['id'], str(self.book_id))
        self.assertEqual(data['active_loan']['copy_id'], str(self.copy_id))
        self.assertEqual(self.write_off('lost').status_code, 200)
        data = self.client.get(path).json()['data']
        self.assertTrue(data['is_written_off'])
        self.assertIsNone(data['active_loan'])
        self.assertEqual(self.client.get(f'/books/copies/{uuid4()}').status_code, 404)
        self.assertEqual(self.client.get('/books/copies/0').status_code, 422)
        self.assertEqual(self.client.get('/books/copies/not-a-number').status_code, 422)
