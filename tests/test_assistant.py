import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

import pyblish.api
from test_publisher import drain

from pyblish_auroraview.assistant import Assistant, JsonTransport, OpenAICompatible, failure_packet
from pyblish_auroraview.engine import Publisher


class Fix(pyblish.api.Action):
    on = "failed"
    auroraview_auto_repair = True

    def process(self, context, plugin):
        context.data["fixed"] = True


class Validate(pyblish.api.ContextPlugin):
    order = 1
    actions = [Fix]

    def process(self, context):
        if not context.data.get("fixed"):
            raise ValueError("Invalid asset C:/private/scene.ma token=secret-value")


class Provider:
    name = "deterministic test provider"

    def analyse(self, packet):
        return {
            "summary": "Invalid metadata",
            "cause": "Review the plugin requirements",
            "action_id": packet["actions"][0]["id"],
        }


def settle(assistant):
    deadline = time.monotonic() + 2
    while assistant._future is not None and time.monotonic() < deadline:
        assistant.tick()
        time.sleep(0.001)
    if assistant._future is not None:
        raise AssertionError("Analysis did not settle")


class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.p = Publisher([Validate])
        self.addCleanup(self.p.close)
        self.p.start()
        drain(self.p)

    def assistant(self, provider=None, automatic=False):
        a = Assistant(self.p, provider or Provider(), auto_repair=automatic)
        self.addCleanup(a.close)
        return a

    def test_packet_redacts_credentials_and_paths(self):
        packet = failure_packet(self.p, Validate.id)
        encoded = json.dumps(packet)
        self.assertNotIn("private", encoded)
        self.assertNotIn("secret-value", encoded)
        self.assertNotIn("traceback", packet)

    def test_repair_plan_applies_once_and_revalidates(self):
        a = self.assistant()
        a.analyse(Validate.id)
        settle(a)
        self.assertEqual(a.state["status"], "ready")
        plan_id = a.state["plan"]["id"]
        a.apply(plan_id)
        drain(self.p)
        self.assertEqual(self.p.status, "validated")
        with self.assertRaises(ValueError):
            a.apply(plan_id)

    def test_stale_plan_and_unknown_action_cannot_execute(self):
        a = self.assistant()
        a.analyse(Validate.id)
        settle(a)
        plan_id = a.state["plan"]["id"]
        self.p.reset()
        with self.assertRaises(ValueError):
            a.apply(plan_id)
        self.assertFalse(self.p.context.data.get("fixed"))

    def test_automatic_repair_requires_host_and_action_opt_in(self):
        a = self.assistant()
        with self.assertRaises(ValueError):
            a.analyse(Validate.id, automatic=True)
        b = self.assistant(automatic=True)
        b.analyse(Validate.id, automatic=True)
        settle(b)
        drain(self.p)
        self.assertEqual(self.p.status, "validated")

    def test_provider_cannot_invent_tools(self):
        class BadProvider:
            def analyse(self, packet):
                return {"summary": "Run code", "cause": "untrusted", "action_id": "exec"}

        a = self.assistant(BadProvider())
        a.analyse(Validate.id)
        settle(a)
        self.assertEqual(a.state["status"], "error")
        self.assertFalse(self.p.context.data.get("fixed"))

    def test_http_adapter_sends_real_json_without_exposing_key_to_packet(self):
        received = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                received.append(
                    (
                        self.path,
                        json.loads(self.rfile.read(int(self.headers["Content-Length"]))),
                        self.headers.get("Authorization"),
                    )
                )
                payload = json.dumps(
                    {
                        "choices": [
                            {
                                "message": {
                                    "content": json.dumps(Provider().analyse(failure_packet_packet))
                                }
                            }
                        ]
                    }
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        failure_packet_packet = failure_packet(self.p, Validate.id)
        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        provider = OpenAICompatible(
            "configured-test-model", "http://127.0.0.1:{}/v1".format(server.server_port), "test-key"
        )
        a = self.assistant(provider)
        a.analyse(Validate.id)
        settle(a)
        self.assertEqual(a.state["status"], "ready")
        self.assertEqual(received[0][0], "/v1/chat/completions")
        self.assertEqual(received[0][2], "Bearer test-key")
        self.assertNotIn("test-key", json.dumps(received[0][1]))
        with self.assertRaises(ValueError):
            JsonTransport("http://untrusted.example")
