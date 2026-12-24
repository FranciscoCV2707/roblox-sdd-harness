"""Regresiones de selección local y aislamiento de las fuentes OFL."""
from argparse import ArgumentParser
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from tools.rbx import catalog, media


class MediaTests(unittest.TestCase):
    def test_all_media_have_a_license_and_direct_page(self):
        rows = list(media.entries())
        self.assertEqual({r["kind"] for r in rows}, {"icon", "sound", "font", "music"})
        self.assertEqual(len(rows), len({r["id"] for r in rows}))
        for row in rows:
            self.assertTrue(catalog.ID.fullmatch(row["id"]))
            self.assertTrue(row["author"])
            self.assertEqual(row["license"], catalog.CC0)
            self.assertEqual(urlsplit(row["evidence"]).scheme, "https")
            self.assertEqual(urlsplit(row["source"]).hostname, row["provider"])
            self.assertEqual(row["method"], "manual")
        self.assertEqual(catalog.search("cafe", rows)[0]["id"], "music-saucer-lane")
        self.assertEqual(catalog.search("", rows, low=True), [])

    def test_query_and_limit(self):
        self.assertEqual(media.search("música café", "music", 1)[0]["id"], "music-saucer-lane")
        self.assertEqual(media.search("teclado caja", "sound")[0]["id"], "sound-cash-typing")
        self.assertEqual(media.search("monoespaciada", "font")[0]["id"], "font-public-pixel")
        self.assertEqual(media.search("redondos", "icon")[0]["id"], "icon-rounded")
        self.assertEqual(media.search("redondos", "sound"), [])
        self.assertEqual(len(media.search("", limit=2)), 2)
        for n in (-1, 0, 51):
            with self.assertRaises(ValueError):
                media.search("", limit=n)
        with self.assertRaises(ValueError):
            media.search("", kind="model")

    def test_ofl_is_opt_in_only(self):
        self.assertEqual(media.search("JetBrains"), [])
        self.assertEqual(media.search("JetBrains", "music", allow_ofl=True), [])
        extra = [r for r in media.search("", "font", allow_ofl=True) if r["license"] == media.OFL]
        self.assertEqual({r["name"] for r in extra}, {"Inter", "JetBrains Mono"})
        self.assertTrue(all(r["notice"] and r["source"] != r["evidence"] for r in extra))
        self.assertEqual(catalog.search("", extra), [])
        self.assertEqual(media.search("JetBrains"), [])

    def test_cli_is_offline(self):
        parser = ArgumentParser()
        media.register(parser.add_subparsers())
        args = parser.parse_args(["media", "search", "retro", "--kind", "music", "--limit", "1"])
        with patch.object(catalog, "get", side_effect=AssertionError), redirect_stdout(io.StringIO()) as out:
            args.handler(args)
        data = json.loads(out.getvalue())
        self.assertEqual(data["licenses"], [catalog.CC0])
        self.assertTrue(data["offline"] and data["review_required"])
        self.assertEqual(len(data["matches"]), 1)
        self.assertEqual(data["matches"][0]["kind"], "music")
