import unittest

from src.crawler import classify_status, is_same_domain, normalize_url


class CrawlerHelpersTest(unittest.TestCase):
    def test_normalize_relative_url(self):
        self.assertEqual(normalize_url("/services#overview", "https://example.gov/home"), "https://example.gov/services")

    def test_rejects_non_http_url(self):
        self.assertIsNone(normalize_url("mailto:contact@example.gov", "https://example.gov"))

    def test_same_domain(self):
        self.assertTrue(is_same_domain("https://example.gov/page", "https://example.gov"))
        self.assertFalse(is_same_domain("https://other.gov/page", "https://example.gov"))

    def test_status_classification(self):
        self.assertEqual(classify_status(200), "available")
        self.assertEqual(classify_status(404), "down")
        self.assertEqual(classify_status("timeout"), "down")


if __name__ == "__main__":
    unittest.main()