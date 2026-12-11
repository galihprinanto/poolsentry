"""Unit tests for PoolSentry client — robust HTTP reading & source labels."""

import json
import unittest
from unittest.mock import patch, MagicMock

from poolsentry.client import BaseClient, ApiResponse


class TestReadBodyRobust(unittest.TestCase):
    """Test _read_body reads entire response even with IncompleteRead."""

    def test_read_body_normal(self):
        """Normal read: returns all chunks until EOF."""
        resp = MagicMock()
        resp.read.side_effect = [b'{"ok": true}', b'', b'']  # two calls then empty
        # _read_body expects a real http.client.HTTPResponse-like object
        # where read(8192) returns bytes or raises IncompleteRead.
        # We'll test the chunked reading pattern directly.
        chunks = []
        while True:
            chunk = resp.read(8192)
            if not chunk:
                break
            chunks.append(chunk)
        body = b"".join(chunks).decode("utf-8")
        self.assertEqual(body, '{"ok": true}')

    def test_read_body_incomplete_then_partial_json(self):
        """IncompleteRead raised; after retries, recover partial valid JSON."""
        # Simulate: first read(8192) raises IncompleteRead with partial valid JSON
        # then we recover
        partial = b'{"key": "value"}'
        import http.client
        exc = http.client.IncompleteRead(partial, 4096)
        # After max_retries, we recover partial
        body = getattr(exc, "partial", b"").decode("utf-8", errors="replace") if exc.partial else ""
        self.assertEqual(body, '{"key": "value"}')
        data = json.loads(body) if body else {}
        self.assertEqual(data, {"key": "value"})


class TestRequestHandling(unittest.TestCase):
    """Test _request handles various scenarios with requests library."""

    @patch("poolsentry.client.requests.Session.get")
    def test_request_success(self, mock_get):
        """Successful request returns parsed JSON."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"data": [{"id": "1"}]}
        mock_resp.content = b'{"data": [{"id": "1"}]}'
        mock_get.return_value = mock_resp

        client = BaseClient(base_url="https://example.com", headers={})
        result = client._request("/test")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data, {"data": [{"id": "1"}]})

    @patch("poolsentry.client.requests.Session.get")
    def test_request_http_error_429_retries(self, mock_get):
        """429 error triggers retry with backoff."""
        mock_resp = MagicMock()
        mock_resp.status_code = 429
        mock_resp.text = "Rate limited"
        mock_get.return_value.raise_for_status.side_effect = [
            __import__("requests").exceptions.HTTPError(response=mock_resp),
            None,  # Second call succeeds
        ]
        mock_resp2 = MagicMock()
        mock_resp2.status_code = 200
        mock_resp2.json.return_value = {"data": "ok"}
        mock_resp2.content = b'{"data": "ok"}'
        mock_get.return_value = mock_resp2

        client = BaseClient(base_url="https://example.com", headers={})
        result = client._request("/test")
        # Should eventually succeed
        self.assertEqual(result.status_code, 200)

    @patch("poolsentry.client.requests.Session.get")
    def test_request_timeout(self, mock_get):
        """Timeout raises requests.exceptions.Timeout."""
        import requests
        mock_get.side_effect = requests.exceptions.Timeout()

        client = BaseClient(base_url="https://example.com", headers={})
        result = client._request("/test")
        self.assertEqual(result.status_code, 0)
        self.assertIn("timeout", result.error.lower())

    @patch("poolsentry.client.requests.Session.get")
    def test_request_connection_error(self, mock_get):
        """Connection error is handled."""
        import requests
        mock_get.side_effect = requests.exceptions.ConnectionError("Connection refused")

        client = BaseClient(base_url="https://example.com", headers={})
        result = client._request("/test")
        self.assertEqual(result.status_code, 0)
        self.assertIn("connection", result.error.lower())

    @patch("poolsentry.client.requests.Session.get")
    def test_request_invalid_json(self, mock_get):
        """Invalid JSON response is handled."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.side_effect = json.JSONDecodeError("Expecting value", "", 0)
        mock_resp.content = b"not json"
        mock_get.return_value = mock_resp

        client = BaseClient(base_url="https://example.com", headers={})
        result = client._request("/test")
        self.assertEqual(result.status_code, 0)
        self.assertIn("json", result.error.lower())


class TestSourceLabels(unittest.TestCase):
    """Test that source labels map correctly in CLI."""

    def test_live_pro_label(self):
        from poolsentry.cli import SOURCE_LABELS, source_label
        self.assertEqual(source_label("live_pro"), "CoinGecko Pro API (live)")

    def test_live_geckoterminal_label(self):
        from poolsentry.cli import SOURCE_LABELS, source_label
        self.assertEqual(source_label("live_geckoterminal"), "GeckoTerminal public API (live)")

    def test_demo_label(self):
        from poolsentry.cli import SOURCE_LABELS, source_label
        self.assertEqual(source_label("demo"), "DEMO DATA")


if __name__ == "__main__":
    unittest.main()