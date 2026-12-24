"""Descubrimiento y caché. El catálogo público se simula en todas las pruebas."""

import io
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from tools.rbx import discovery as d


def entry(name="roblox-luau", source="owner/repo", installs=150):
    return dict(skillId=name, source=source, installs=installs)


def reply(query, items):
    data = io.BytesIO(json.dumps(dict(query=query, skills=items)).encode())
    data.status = 200
    return data


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache = Path(tmp.name)
        mock = patch.object(d.urllib.request, "build_opener")
        self.http = mock.start().return_value.open
        self.addCleanup(mock.stop)

    def status(self, **kwargs):
        return d.discover(["luau"], self.cache, **kwargs)[0]["status"]

    def test_public_terms_only_and_one_request_per_family(self):
        def handle(request, timeout):
            term = request.full_url.split("=")[1].split("&")[0]
            return reply(term, [entry(term + "-testing")])

        self.http.side_effect = handle
        results = d.discover([*d.TOPICS, "luau", "contenido-privado", "../escape"], self.cache)
        self.assertEqual([r["topic"] for r in results], list(d.TOPICS))
        self.assertTrue(all(r["status"] == "fresh" for r in results))
        requests = [call.args[0] for call in self.http.call_args_list]
        self.assertCountEqual([r.full_url for r in requests],
                              ["https://skills.sh/api/search?q=" + q + "&limit=64"
                               for q in ("roblox", "blender", "python")])
        for request in requests:
            self.assertIsNone(request.data)
            self.assertEqual(request.header_items(), [("Accept", "application/json")])
        self.assertEqual(self.status(), "cached")
        self.assertEqual(self.http.call_count, 3)

    def test_discards_urls_free_text_malformed_values_and_duplicates(self):
        items = [
            dict(entry(), description="malicioso", url="https://privado"),
            entry(installs=5), entry("roblox-x", "owner/../../other"),
            entry("roblox-luau\nprivado"), entry("roblox-luau", "owner/repo#x"),
            entry(installs=-2), entry(installs=True), entry(installs="muchos"),
            entry("nonroblox-luau"), entry("roblox-ui"),
            entry("roblox-tooling", installs=10**9), None,
        ]
        self.http.return_value = reply("roblox", items)
        result, = d.discover(["luau"], self.cache)
        rows = result["candidates"]
        self.assertEqual([r["name"] for r in rows], ["roblox-luau", "roblox-tooling"])
        self.assertEqual(rows[0]["url"], "https://github.com/owner/repo")
        self.assertEqual(rows[0]["installs"], 150)
        self.assertGreater(rows[0]["score"], rows[1]["score"])
        path, = self.cache.rglob("*.json")
        self.assertNotIn("privado", path.read_text(encoding="utf-8"))
        data = json.loads(path.read_bytes())
        data["items"][0].update(url="https://privado", title="malicioso")
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(d.discover(["luau"], self.cache, offline=True)[0]["candidates"], rows)

    def test_no_network_or_writes_when_offline(self):
        self.assertEqual(self.status(offline=True, refresh=True), "offline")
        self.http.assert_not_called()
        self.assertFalse(list(self.cache.iterdir()))

    def test_positive_ttl_stale_data_and_explicit_refresh(self):
        now = int(time.time())
        self.http.side_effect = [reply("roblox", [entry()]), TimeoutError(), reply("roblox", [entry()])]
        with patch.object(d.time, "time", return_value=now):
            self.assertEqual(self.status(), "fresh")
        with patch.object(d.time, "time", return_value=now + d.TTL - 1):
            self.assertEqual(self.status(), "cached")
        with patch.object(d.time, "time", return_value=now + d.TTL):
            self.assertEqual(self.status(offline=True), "stale")
            result, = d.discover(["luau"], self.cache)
            self.assertEqual(result["status"], "stale")
            self.assertEqual(result["candidates"][0]["name"], "roblox-luau")
            self.assertEqual(self.status(), "stale")
            self.assertEqual(self.status(refresh=True), "fresh")
        self.assertEqual(self.http.call_count, 3)

    def test_failures_and_empty_responses_have_short_ttl(self):
        now = int(time.time())
        self.http.side_effect = [OSError("sin conexión"), reply("roblox", []), reply("roblox", [entry()])]
        with patch.object(d.time, "time", return_value=now):
            self.assertEqual(self.status(), "error")
            self.assertEqual(self.status(), "error")
        with patch.object(d.time, "time", return_value=now + d.RETRY):
            self.assertEqual(self.status(), "fresh")
            self.assertEqual(self.status(), "cached")
        with patch.object(d.time, "time", return_value=now + 2 * d.RETRY):
            self.assertEqual(self.status(), "fresh")
        self.assertEqual(self.http.call_count, 3)

    def test_malformed_and_oversized_replies_are_isolated(self):
        self.http.side_effect = [reply("otro", [entry()]), reply("roblox", [{}]),
                                 reply("roblox", ["a" * d._LIMIT]), reply("roblox", None)]
        for _ in range(4):
            self.assertEqual(self.status(refresh=True), "error")
        path, = self.cache.rglob("*.json")
        path.write_bytes(b"invalid json")
        self.assertEqual(self.status(offline=True), "offline")

    def test_parallel_session_reuses_lock(self):
        started, release = threading.Event(), threading.Event()

        def wait(*args, **kwargs):
            started.set()
            release.wait(timeout=5)
            return reply("roblox", [entry()])

        self.http.side_effect = wait
        worker = threading.Thread(target=self.status)
        worker.start()
        try:
            self.assertTrue(started.wait(timeout=3))
            self.assertEqual(self.status(), "busy")
        finally:
            release.set()
            worker.join(timeout=5)
        self.assertEqual(self.status(), "cached")
        self.assertEqual(self.http.call_count, 1)
        self.assertFalse(list(self.cache.rglob("*.lock")))

    def test_slow_network_does_not_block_brief_or_overwrite_cache(self):
        release, done = threading.Event(), threading.Event()

        def wait(*args, **kwargs):
            release.wait(timeout=5)
            done.set()
            return reply("roblox", [entry()])

        self.http.side_effect = wait
        try:
            with patch.object(d, "BRIEF_SECONDS", 0.04):
                self.assertEqual(self.status(), "error")
                self.assertFalse(done.is_set())
        finally:
            release.set()
        self.assertTrue(done.wait(timeout=3))
        self.assertEqual(self.status(), "error")
        self.assertFalse(list(self.cache.rglob("*.lock")))
