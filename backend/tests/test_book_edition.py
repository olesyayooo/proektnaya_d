import unittest
from uuid import uuid4
from fastapi.testclient import TestClient
import test_library
from main import app
from src.database import get_db
from src.auth.dependencies import get_current_user


class BookEditionTests(unittest.IsolatedAsyncioTestCase):
    tearDown = test_library.LibraryTests.tearDown

    def setUp(self):
        test_library.LibraryTests.setUp(self)
        async def session_override():
            yield self.session
        app.dependency_overrides[get_db] = session_override
        app.dependency_overrides[get_current_user] = lambda: self.librarian
        self.client = TestClient(app)
        self.path = f'/books/{self.book.id}/edition'
        self.body = {'title': self.book.title, 'author': self.book.author,
                     'publisher': self.book.publisher, 'publication_year': 2024,
                     'isbn': '978-0-306-40615-7', 'page_count': 300}

    def test_save_normalizes_isbn_and_preserves_book_copy_and_loan_ids(self):
        ids = (self.book.id, self.copy.id, self.loan.id)
        result = self.client.patch(self.path, json=self.body)
        self.assertEqual(result.status_code, 200, result.text)
        data = result.json()['data']
        self.assertEqual(data['isbn'], '9780306406157')
        self.assertEqual(data['page_count'], 300)
        self.assertEqual(data['publication_year'], 2024)
        self.assertEqual((self.book.id, self.copy.id, self.loan.id), ids)
        self.assertEqual(data['id'], str(ids[0]))
        self.assertEqual(data['copies'][0]['id'], ids[1])
        self.assertEqual(data['active_loans'][0]['id'], str(ids[2]))
        reread = self.client.get('/books/' + str(ids[0])).json()['data']
        self.assertEqual(reread['isbn'], '9780306406157')

    def test_guest_and_reader_cannot_change_edition(self):
        app.dependency_overrides.pop(get_current_user)
        self.assertEqual(self.client.patch(self.path, json=self.body).status_code, 401)
        app.dependency_overrides[get_current_user] = lambda: self.reader
        self.assertEqual(self.client.patch(self.path, json=self.body).status_code, 403)
        self.assertIsNone(self.book.isbn)

    def test_invalid_metadata_does_not_change_edition(self):
        for change in [{'isbn':'bad'}, {'page_count':0}, {'page_count':True},
                       {'publication_year':True}, {'title':'  '}, {'extra':'bad'}]:
            result = self.client.patch(self.path, json={**self.body, **change})
            self.assertEqual(result.status_code, 422, result.text)
        self.assertIsNone(self.book.isbn)
        self.assertEqual(self.client.patch(f'/books/{uuid4()}/edition', json=self.body).status_code, 404)

    def test_unknown_isbn_can_remain_empty_and_isbn10_is_supported(self):
        result = self.client.patch(self.path, json={**self.body,'isbn':' '})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertIsNone(result.json()['data']['isbn'])
        result = self.client.patch(self.path, json={**self.body,'isbn':'0-306-40615-2'})
        self.assertEqual(result.json()['data']['isbn'], '0306406152')
