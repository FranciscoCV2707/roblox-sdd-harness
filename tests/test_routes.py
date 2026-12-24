"""Conexiones exclusivamente a un puente temporal propio. Clientes y modelos simulados."""
import errno
import http.client
import io
import json
import os
import subprocess
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import routes as r

MODEL = "prueba:7b"
JOB = dict(id="RBX-001-01", ready=True, criteria=["R1"], brief="Regla de cinco segundos.")
ANSWER = '{"R1":"A los 5.01 segundos no debe haber confirmación."}'
USAGE = dict(prompt_tokens=100, completion_tokens=26)


class NetworkGuards(unittest.TestCase):
    def test_routed_host_refused_before_any_request(self):
        with patch.object(r.socket, "socket") as sock, patch.object(r, "request") as request:
            with self.assertRaises(ValueError):
                r.audit(MODEL, "direct")
            request.assert_not_called()
            sock.return_value.__enter__.return_value.connect.side_effect = OSError(errno.ENETUNREACH, "offline")
            r.isolated()
            self.assertEqual(sock.call_count, 3)

    def test_redirect_not_followed(self):
        with patch.object(r.http.client, "HTTPConnection") as client:
            client.return_value.getresponse.return_value.status = 307
            with self.assertRaises(ValueError):
                r.request(r.ROUTER, "/v1/models")
            client.return_value.request.assert_called_once()
            client.return_value.close.assert_called_once()


class Routes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.mock(r.tc, "ROOT", new=self.root)
        self.mock(r.blueprint, "graph", return_value=dict(approved=True, jobs=[JOB]))
        self.audit_network = self.mock(r, "isolated")
        self.request = self.mock(r, "request")
        self.mock(r.native_client, "executable", return_value="/test/kilo")
        self.kilo = self.mock(r.subprocess, "run")
        self.tags = {"models": [dict(name=MODEL, size=10, digest="a" * 64)]}

    def mock(self, target, name, **kwargs):
        stub = patch.object(target, name, **kwargs)
        self.addCleanup(stub.stop)
        return stub.start()

    def test_plan_offline(self):
        out = io.StringIO()
        with redirect_stdout(out):
            r.run(SimpleNamespace(action="plan", job=JOB["id"], model=MODEL, mode="omniroute"))
        self.assertFalse(json.loads(out.getvalue())["sent"])
        self.request.assert_not_called()
        self.kilo.assert_not_called()

    def test_routes_deny_cloud_fallback_unverified_or_mixed_catalogues(self):
        for name in ("auto/thrifty", "ollama-cloud:7b", "paid/other:7b", "http://127.0.0.1", "alias"):
            with self.assertRaises(ValueError):
                r.audit(name, "omniroute")
        self.request.assert_not_called()
        self.request.side_effect = [self.tags, {"data": [{"id": "ollama/" + MODEL}, {"id": "auto"}]}]
        with self.assertRaises(ValueError):
            r.experiment(JOB["id"], "omniroute", MODEL)
        self.audit_network.side_effect = ValueError("sin aislamiento")
        with self.assertRaises(ValueError):
            r.experiment(JOB["id"], "direct", MODEL)
        self.kilo.assert_not_called()

    def test_local_bridge_checks_ticket_consumes_once_and_strips_credentials(self):
        self.request.side_effect = [self.tags, {"data": [{"id": "ollama/" + MODEL}]},
                                    dict(model=MODEL, choices=[dict(message=dict(content=ANSWER),
                                                                    finish_reason="stop")], usage=USAGE)]

        def cli(argv, **opts):
            env = opts["env"]
            self.assertNotIn("OPENAI_API_KEY", env)
            self.assertEqual(env["KILO_TELEMETRY_LEVEL"], "off")
            config = json.loads(env["KILO_CONFIG_CONTENT"])
            self.assertEqual(config["enabled_providers"], ["rbx"])
            self.assertEqual(config["permission"]["*"], "deny")
            local = config["provider"]["rbx"]["options"]
            port = int(local["baseURL"].split(":")[-1].split("/")[0])
            for key, response in (("otra", 403), (local["apiKey"], 200), (local["apiKey"], 403)):
                link = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                body = json.dumps(dict(model="review", stream=True, messages=[dict(content=argv[-1])]))
                link.request("POST", "/v1/chat/completions", body, {"Authorization": "Bearer " + key})
                event = link.getresponse()
                self.assertEqual(event.status, response)
                data = event.read()
                link.close()
                if response == 200:
                    self.assertIn(b"data: [DONE]", data)
            return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(dict(type="text",
                                                         part=dict(text=ANSWER))).encode())

        self.kilo.side_effect = cli
        with patch.dict(os.environ, OPENAI_API_KEY="prueba"):
            row = r.experiment(JOB["id"], "omniroute", MODEL)
        self.assertEqual(row["state"], "proposed")
        self.assertEqual(row["tokens"], 126)
        self.assertEqual(self.request.call_count, 3)
        port, path, payload = self.request.call_args.args
        self.assertEqual((port, path, payload["model"]), (20128, "/v1/chat/completions", "ollama/" + MODEL))
        self.assertIn(JOB["brief"], payload["messages"][0]["content"])

    def test_changed_provider_incomplete_output_and_timeouts_stop(self):
        self.request.return_value = dict(model="paid")
        with self.assertRaises(ValueError):
            r.complete(dict(mode="direct", target=MODEL), "consulta")
        with self.assertRaises(ValueError):
            r.review("{}", JOB)
        self.request.return_value = self.tags
        self.kilo.side_effect = subprocess.TimeoutExpired("kilo", 140)
        with self.assertRaises(ValueError):
            r.experiment(JOB["id"], "direct", MODEL)
        self.kilo.assert_called_once()
        reports = list((r.jobqueue.folder() / "routes").glob("*.json"))
        self.assertEqual(len(reports), 1)
        self.assertEqual(r.gp.read(reports[0])["state"], "uncertain")

    def test_medians_are_separate_and_failures_stay_visible(self):
        sample = dict(job=JOB["id"], suite="a", mode="direct", state="proposed", seconds=1, tokens=24)
        record = r.compare([sample, dict(sample, seconds=3), dict(sample, mode="omniroute", seconds=8),
                            dict(sample, state="uncertain", ticket="x"), dict(sample, suite="b", seconds=9)])
        self.assertEqual(record["a"]["direct"]["median_seconds"], 2)
        self.assertEqual(record["a"]["omniroute"]["median_seconds"], 8)
        self.assertEqual(record["a"]["direct"]["uncertain"], ["x"])
        self.assertEqual(record["b"]["direct"]["median_seconds"], 9)
