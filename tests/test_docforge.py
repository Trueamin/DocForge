"""Unit and integration tests for DocForge (stdlib-only)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from docforge.bot import DocForgeBot
from docforge.converter import convert_document, detect_format
from docforge.server import create_server


class _MockBotAPI:
    def __init__(self):
        self.messages = []

    def send_message(self, chat_id, text, reply_to=None):
        self.messages.append({"chat_id": chat_id, "text": text, "reply_to": reply_to})
        return {"ok": True}


class TestConverter(unittest.TestCase):
    def test_md_html_txt_roundtrips(self):
        md = "# Title\n\nHello **world** and `code`.\n\n- item 1\n- item 2\n"
        self.assertEqual(detect_format(content=md), "md")
        r_html = convert_document(md, "html", "md", "doc.md")
        self.assertIn("<h1>Title</h1>", r_html.content)
        self.assertIn("<strong>world</strong>", r_html.content)

        r_txt = convert_document(r_html.content, "txt", "html", "doc.html")
        self.assertIn("Title", r_txt.content)
        self.assertIn("item 1", r_txt.content)

        r_md = convert_document(r_html.content, "md", "html", "doc.html")
        self.assertIn("# Title", r_md.content)

    def test_csv_json_md_table(self):
        csv_in = "name,score\nAli,95\nSara,98\n"
        r_json = convert_document(csv_in, "json", "csv", "scores.csv")
        rows = json.loads(r_json.content)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["name"], "Ali")

        r_md = convert_document(csv_in, "md", "csv", "scores.csv")
        self.assertIn("| name | score |", r_md.content)

        r_back = convert_document(r_json.content, "csv", "json", "scores.json")
        self.assertIn("Ali,95", r_back.content)

    def test_invalid_format_raises(self):
        with self.assertRaises(ValueError):
            convert_document("hi", "pdf", "txt")


class TestBotAndServer(unittest.TestCase):
    def test_telegram_bot_commands(self):
        api = _MockBotAPI()
        bot = DocForgeBot(api)
        r1 = bot.process_update({"message": {"message_id": 1, "chat": {"id": 55}, "text": "/formats"}})
        self.assertEqual(r1["kind"], "formats")
        r2 = bot.process_update({"message": {"message_id": 2, "chat": {"id": 55}, "text": "/convert html # Hello"}})
        self.assertEqual(r2["kind"], "converted")
        self.assertIn("<h1>Hello</h1>", r2["reply"])

    def test_cli_demo_and_file_convert(self):
        script = os.path.join(ROOT_DIR, "docforge.py")
        r_demo = subprocess.run([sys.executable, script, "--demo"], check=True, capture_output=True, text=True)
        self.assertIn("MD  -> HTML", r_demo.stdout)
        with tempfile.TemporaryDirectory() as tmpd:
            inp = os.path.join(tmpd, "a.csv")
            outp = os.path.join(tmpd, "a.json")
            with open(inp, "w", encoding="utf-8") as fh:
                fh.write("k,v\nx,1\n")
            subprocess.run([sys.executable, script, "--convert", inp, "--to", "json", "-o", outp], check=True, capture_output=True)
            with open(outp, "r", encoding="utf-8") as fh:
                self.assertEqual(json.loads(fh.read())[0]["k"], "x")

    def test_server_api_and_security(self):
        srv = create_server("127.0.0.1", 0)
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            def req(path, method="GET", body=None):
                data = json.dumps(body).encode("utf-8") if body is not None else None
                hdrs = {"Content-Type": "application/json"} if data is not None else {}
                rq = urllib.request.Request(base + path, data=data, headers=hdrs, method=method)
                try:
                    with urllib.request.urlopen(rq, timeout=5) as resp:
                        return resp.status, dict(resp.headers), resp.read()
                except urllib.error.HTTPError as exc:
                    return exc.code, dict(exc.headers), exc.read()

            st, hdrs, _ = req("/api/health")
            self.assertEqual(st, 200)
            self.assertEqual(hdrs.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(hdrs.get("X-Frame-Options"), "DENY")

            st_c, _, raw_c = req("/api/convert", "POST", {"content": "# Hi", "source_format": "md", "target_format": "html"})
            self.assertEqual(st_c, 200)
            self.assertIn("<h1>Hi</h1>", json.loads(raw_c)["content"])

            self.assertEqual(req("/../docforge.py")[0], 404)
            self.assertEqual(req("/%2e%2e/docforge.py")[0], 404)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
