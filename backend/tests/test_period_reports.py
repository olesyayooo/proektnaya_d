import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from pydantic import SecretStr
from fastapi.testclient import TestClient
import test_library
from main import app
from src.configs import settings
from src.database import get_db
from src.books.models import BookCopiesModel


def utc(value):
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)


class PeriodReportsTests(unittest.IsolatedAsyncioTestCase):
    tearDown = test_library.LibraryTests.tearDown

    def setUp(self):
        test_library.LibraryTests.setUp(self)
        self.book.isbn = '9785170903964'
        # One Moscow reporting day: [2026-11-09 21:00 UTC, 2026-11-10 21:00 UTC).
        for timestamp, reason in [
            ('2026-11-09T20:59:59', 'damaged'),
            ('2026-11-10T20:59:59.999999', 'lost'),
            ('2026-11-10T21:00:00', 'outdated'),
        ]:
            copy = BookCopiesModel(book_id=self.book.id, is_written_off=True,
                                   written_off_at=utc(timestamp), write_off_reason=reason,
                                   written_off_by=self.librarian.id)
            self.db.add(copy)
            self.db.flush()
            if reason == 'lost':
                self.lost_copy_id = copy.id
        # Both write-off boundaries must be covered independently of loan status.
        self.copy.is_written_off = True
        self.copy.written_off_at = utc('2026-11-09T21:00:00')
        self.copy.write_off_reason = 'damaged'
        self.copy.written_off_by = self.librarian.id
        self.db.commit()
        async def session_override():
            yield self.session
        app.dependency_overrides[get_db] = session_override
        key_patch = patch.object(settings, 'INTEGRATION_API_KEY', SecretStr('period-test-key'))
        key_patch.start()
        self.addCleanup(key_patch.stop)
        self.client = TestClient(app)
        self.query = '?date_from=2026-11-10&date_to=2026-11-10'

    def authorize(self):
        self.client.headers['X-Integration-Key'] = 'period-test-key'

    def test_write_off_report_period_and_details(self):
        self.authorize()
        response = self.client.get('/integration/write-offs-report' + self.query)
        self.assertEqual(response.status_code, 200, response.text)
        report = response.json()
        self.assertEqual(report['date_from'], '2026-11-10')
        self.assertEqual(report['date_to'], '2026-11-10')
        self.assertEqual(report['total'], 2)
        self.assertEqual([item['write_off_reason'] for item in report['data']], ['damaged', 'lost'])
        expected = [
            (self.copy.id, utc('2026-11-09T21:00:00')),
            (self.lost_copy_id, utc('2026-11-10T20:59:59.999999')),
        ]
        for item, (copy_id, written_off_at) in zip(report['data'], expected, strict=True):
            self.assertEqual(item['book_id'], str(self.book.id))
            self.assertEqual(item['isbn'], '9785170903964')
            self.assertIn('written_off_at', item)
            self.assertEqual(item['copy_id'], str(copy_id))
            self.assertEqual(len(item['copy_id']), 36)
            # The in-memory SQLite fixture stores UTC timestamps without an offset.
            timestamp = datetime.fromisoformat(item['written_off_at'])
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)
            self.assertEqual(timestamp, written_off_at)
        second = self.client.get('/integration/write-offs-report' + self.query + '&skip=1&limit=1').json()
        self.assertEqual(second['total'], 2)
        self.assertEqual(second['data'], report['data'][1:])
        page = self.client.get('/integration/write-offs-report' + self.query + '&skip=2&limit=1').json()
        self.assertEqual(page['total'], 2)
        self.assertEqual(page['data'], [])

    def test_auth_validation_and_empty_period(self):
        for path in ['/integration/write-offs-report']:
            self.client.headers.pop('X-Integration-Key', None)
            self.assertEqual(self.client.get(path + self.query).status_code, 401)
            self.client.headers['X-Integration-Key'] = 'wrong'
            self.assertEqual(self.client.get(path + self.query).status_code, 401)
            self.authorize()
            self.assertEqual(self.client.get(path).status_code, 422)
            bad = self.client.get(path + '?date_from=2026-11-11&date_to=2026-11-10')
            self.assertEqual(bad.status_code, 400)
            self.assertEqual(bad.json()['detail']['error'], 'INVALID_REPORT_PERIOD')
            for suffix in ['&limit=1001', '&skip=-1']:
                self.assertEqual(self.client.get(path + self.query + suffix).status_code, 422)
            empty = self.client.get(path + '?date_from=2020-01-01&date_to=2020-01-31').json()
            self.assertEqual(empty['total'], 0)
            self.assertEqual(empty['data'], [])
