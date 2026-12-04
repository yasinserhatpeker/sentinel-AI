"""Regression checks for request evidence shared across metric, log and span batches."""

import json
import unittest
from unittest.mock import patch

from .telemetry import publish_measurements, publish_request_evidence
from .internal_client import _headers, post_json


class _ImmediateThread:
    def __init__(self, target, daemon):
        self.target = target

    def start(self):
        self.target()


class RequestEvidenceTests(unittest.TestCase):
    @patch("common.internal_client.urllib.request.urlopen")
    def test_dependency_request_propagates_trace(self, urlopen):
        urlopen.return_value.__enter__.return_value.read.return_value = b'{}'
        post_json("http://payments-api:8080/v1/workflow/authorize/", {}, "c" * 36, "payments-api", "a" * 32)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("X-trace-id"), "a" * 32)

    @patch.dict("os.environ", {
        "TELEMETRY_INGEST_URL": "https://example.test/metrics",
        "TECHNICAL_EVIDENCE_INGEST_URL": "https://example.test/evidence",
        "DJANGO_SECRET_KEY": "test-only",
    })
    @patch("common.telemetry.threading.Thread", _ImmediateThread)
    @patch("common.telemetry.urllib.request.urlopen")
    def test_metric_log_and_span_share_trace_and_deployment(self, urlopen):
        trace_id = "a" * 32
        publish_measurements("orders-api", trace_id, [("http.server.duration", 120, "ms")], {})
        publish_request_evidence("orders-api", trace_id, 120, 503, "")

        metric = json.loads(urlopen.call_args_list[0].args[0].data)["events"][0]
        log, span = json.loads(urlopen.call_args_list[1].args[0].data)["events"]
        self.assertEqual({metric["context"]["trace_id"], log["trace_id"], span["trace_id"]}, {trace_id})
        self.assertEqual({metric["context"]["deployment_id"], log["deployment_id"], span["deployment_id"]}, {"compose-local"})
        self.assertEqual(log["event_code"], "request.failed")
        self.assertEqual(span["event_code"], "http.server")
        self.assertEqual(span["duration_ms"], 120)
        self.assertNotIn("message", log)


class TraceContextHeaderTests(unittest.TestCase):
    def test_dependency_call_carries_w3c_traceparent_for_the_same_trace(self):
        headers = _headers("8d5b2f0e-1c4a-4c55-9f2e-6a3d1b7c9e01", "0af7651916cd43dd8448eb211c80319c")
        version, trace_id, parent_id, flags = headers["traceparent"].split("-")
        self.assertEqual((version, trace_id, flags), ("00", "0af7651916cd43dd8448eb211c80319c", "01"))
        self.assertRegex(parent_id, r"^[a-f0-9]{16}$")
        self.assertEqual(headers["X-Trace-ID"], "0af7651916cd43dd8448eb211c80319c")

    def test_invalid_trace_id_adds_no_traceparent(self):
        self.assertNotIn("traceparent", _headers("", "not-a-trace"))
