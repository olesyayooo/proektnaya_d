import unittest
from unittest.mock import patch
from pydantic import SecretStr
import test_reader_loans
import test_library
from src.configs import settings


class OverdueReportTests(unittest.IsolatedAsyncioTestCase):
    tearDown = test_library.LibraryTests.tearDown

    def setUp(self):
        test_reader_loans.ReaderLoansTests.setUp(self)
        key_patch = patch.object(settings, 'INTEGRATION_API_KEY', SecretStr('report-test-key'))
        key_patch.start()
        self.addCleanup(key_patch.stop)

    def test_report_auth_filters_and_details(self):
        path = '/integration/overdue-report'
        self.assertEqual(self.client.get(path).status_code, 401)
        self.assertEqual(self.client.get(path, headers={'X-Integration-Key': 'wrong'}).status_code, 401)
        self.client.headers['X-Integration-Key'] = 'report-test-key'
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data['total'], 1)
        item = data['data'][0]
        self.assertEqual(item['status'], 'active')
        self.assertTrue(item['overdue'])
        self.assertEqual(item['overdue_days'], 1)
        self.assertEqual(item['id'], str(self.loan.id))
        self.assertEqual(item['reader']['name'], self.reader.name)
        self.assertEqual(item['reader']['reader_card'], 1234567890)
        self.assertEqual(item['book']['title'], self.book.title)
        self.assertIn('issued_at', item)
        self.assertIn('due_date', item)
        self.assertIsNone(item['returned_at'])
        returned = self.client.get(path + '?status=returned').json()
        self.assertEqual(returned['total'], 1)
        self.assertEqual(returned['data'][0]['status'], 'returned')
        self.assertEqual(returned['data'][0]['overdue_days'], 2)
        all_loans = self.client.get(path + '?status=all').json()
        self.assertEqual(all_loans['total'], 2)
        self.assertTrue(all(item['overdue'] for item in all_loans['data']))
        page = self.client.get(path + '?status=all&limit=1&skip=1').json()
        self.assertEqual(page['total'], 2)
        self.assertEqual(len(page['data']), 1)
        self.assertEqual(self.client.get(path + '?status=all&skip=2').json()['data'], [])

    def test_report_validation_and_empty_result(self):
        self.client.headers['X-Integration-Key'] = 'report-test-key'
        path = '/integration/overdue-report'
        for query in ['status=bad', 'skip=-1', 'limit=0', 'limit=1001']:
            self.assertEqual(self.client.get(path + '?' + query).status_code, 422)
        # Returning on the deadline is not late; no current overdue loans remain.
        self.loan.returned_at = self.loan.issued_at
        self.db.commit()
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['total'], 0)
        self.assertEqual(response.json()['data'], [])
        with patch.object(settings, 'INTEGRATION_API_KEY', None):
            self.assertEqual(self.client.get(path).status_code, 503)

    def test_historical_period_uses_state_at_period_end(self):
        from datetime import datetime, date, timezone
        from src.books.models import BookCopiesModel
        from src.loans.models import LoansModel
        self.client.headers['X-Integration-Key'] = 'report-test-key'
        self.loan.issued_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.loan.due_date = date(2026, 1, 5)
        self.loan.returned_at = datetime(2026, 2, 1, tzinfo=timezone.utc)
        for due, returned, lost in [
            (date(2026, 1, 5), datetime(2026, 1, 9, 20, 59, tzinfo=timezone.utc), None),
            (date(2026, 1, 5), datetime(2026, 1, 9, 21, tzinfo=timezone.utc), None),
            (date(2026, 1, 5), None, datetime(2026, 1, 12, tzinfo=timezone.utc)),
            (date(2026, 1, 12), datetime(2026, 1, 12, tzinfo=timezone.utc), None),
        ]:
            copy = BookCopiesModel(book_id=self.book.id)
            self.db.add(copy)
            self.db.flush()
            self.db.add(LoansModel(copy_id=copy.id, reader_id=self.reader.id,
                librarian_id=self.librarian.id, issued_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                due_date=due, returned_at=returned, lost_at=lost))
        self.db.commit()
        path = '/integration/overdue-report?date_from=2026-01-10&date_to=2026-01-15'
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result['total'], 1)
        self.assertEqual(result['date_from'], '2026-01-10')
        self.assertEqual(result['date_to'], '2026-01-15')
        item = result['data'][0]
        self.assertEqual(item['id'], str(self.loan.id))
        self.assertEqual(item['status'], 'active')
        self.assertEqual(item['overdue_days'], 10)
        self.assertIsNone(item['returned_at'])
        # Historical serialization must not alter the actual recorded return.
        self.assertIsNotNone(self.db.get(LoansModel, self.loan.id).returned_at)
        all_result = self.client.get(path + '&status=all').json()
        self.assertEqual(all_result['total'], 3)
        self.assertEqual({x['status'] for x in all_result['data']}, {'active', 'returned', 'lost'})
        self.assertEqual(self.client.get(path + '&status=returned').json()['data'][0]['overdue_days'], 5)
        self.assertEqual(self.client.get(path + '&status=lost').json()['data'][0]['overdue_days'], 7)
        page = self.client.get(path + '&status=all&skip=1&limit=1').json()
        self.assertEqual(page['total'], 3)
        self.assertEqual(len(page['data']), 1)
        empty = self.client.get('/integration/overdue-report?date_from=2025-01-01&date_to=2025-01-31&status=all').json()
        self.assertEqual(empty['total'], 0)

    def test_period_requires_both_dates_and_valid_order(self):
        self.client.headers['X-Integration-Key'] = 'report-test-key'
        path = '/integration/overdue-report'
        for query in [
            'date_from=2026-01-01', 'date_to=2026-01-31',
            'date_from=2026-01-31&date_to=2026-01-01',
            'date_from=2099-01-01&date_to=2099-01-31',
        ]:
            response = self.client.get(path + '?' + query)
            self.assertEqual(response.status_code, 400, response.text)
            self.assertEqual(response.json()['detail']['error'], 'INVALID_REPORT_PERIOD')
        self.assertEqual(self.client.get(path + '?date_from=bad&date_to=2026-01-31').status_code, 422)
