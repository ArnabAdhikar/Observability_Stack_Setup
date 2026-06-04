import unittest

from app import app


class AppTestCase(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_home_route(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.text, "Hello Observability")

    def test_metrics_route(self):
        response = self.client.get("/metrics")

        self.assertEqual(response.status_code, 200)
        self.assertIn("http_requests_total", response.text)

    def test_error_route_returns_server_error(self):
        response = self.client.get("/error")

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.text, "Error generated")


if __name__ == "__main__":
    unittest.main()
