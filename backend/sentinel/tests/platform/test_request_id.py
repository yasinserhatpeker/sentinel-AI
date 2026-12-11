import logging

from django.test import SimpleTestCase

from sentinel.common.middleware import RequestIdLogFilter, current_request_id


class RequestIdTests(SimpleTestCase):
    def test_new_id_when_missing_and_safe_incoming_id_kept(self):
        response = self.client.get("/api/health/")
        generated = response["X-Request-ID"]
        self.assertRegex(generated, r"^[0-9a-f-]{36}$")
        response = self.client.get("/api/health/", HTTP_X_REQUEST_ID="trace-1234abcd")
        self.assertEqual(response["X-Request-ID"], "trace-1234abcd")

    def test_unsafe_incoming_id_is_replaced(self):
        for value in ("short", "a" * 65, "bad id with spaces", "x\nInjected: 1"):
            response = self.client.get("/api/health/", HTTP_X_REQUEST_ID=value)
            self.assertNotEqual(response["X-Request-ID"], value)
            self.assertRegex(response["X-Request-ID"], r"^[0-9a-f-]{36}$")

    def test_log_records_carry_the_id_and_a_dash_outside_requests(self):
        record = logging.LogRecord("sentinel.test", logging.INFO, __file__, 1, "message", (), None)
        RequestIdLogFilter().filter(record)
        self.assertEqual(record.request_id, "-")
        self.assertIsNone(current_request_id())
