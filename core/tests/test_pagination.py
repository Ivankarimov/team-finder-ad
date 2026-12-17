from django.test import RequestFactory, SimpleTestCase

from core.pagination import paginate


class PaginationTests(SimpleTestCase):
    def test_page_boundaries(self):
        for value, expected in (("bad", 1), ("1", 1), ("99", 2)):
            with self.subTest(page=value):
                request = RequestFactory().get("/", {"page": value})
                page = paginate(request, range(13))
                self.assertEqual(page.number, expected)
                self.assertEqual(page.paginator.per_page, 12)
