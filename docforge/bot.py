"""Zero-dependency Telegram bot update handler for DocForge Document Converter."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from .converter import SUPPORTED_FORMATS, convert_document, detect_format


class TelegramClient:
    """Minimal stdlib Telegram Bot API client with token redaction."""

    def __init__(self, token: str, api_base: str = "https://api.telegram.org", timeout: int = 30) -> None:
        tok = (token or "").strip()
        if not tok or ":" not in tok:
            raise ValueError("Invalid bot token format. Expected '<id>:<secret>'.")
        self._token = tok
        self._base = api_base.rstrip("/")
        self.timeout = timeout

    def _redact(self, msg: str) -> str:
        return str(msg).replace(self._token, "[REDACTED_TOKEN]")

    def call(self, method: str, params: Optional[Dict[str, Any]] = None) -> Any:
        url = f"{self._base}/bot{self._token}/{method}"
        body = json.dumps(params or {}, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if not data.get("ok"):
                raise RuntimeError(self._redact(data.get("description", "API error")))
            return data.get("result")
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"{method} HTTP {exc.code}: {self._redact(exc.read().decode('utf-8', 'replace')[:180])}") from None

    def get_me(self) -> Dict[str, Any]:
        return self.call("getMe")

    def get_updates(self, offset: int = 0, timeout: int = 20) -> List[Dict[str, Any]]:
        res = self.call("getUpdates", {"offset": offset, "timeout": timeout, "allowed_updates": ["message"]})
        return res if isinstance(res, list) else []

    def send_message(self, chat_id: int, text: str, reply_to: Optional[int] = None) -> Dict[str, Any]:
        params: Dict[str, Any] = {"chat_id": int(chat_id), "text": text}
        if reply_to:
            params["reply_to_message_id"] = int(reply_to)
        return self.call("sendMessage", params)


class DocForgeBot:
    """Processes Telegram /convert, /formats, and /help commands."""

    def __init__(self, api: Any) -> None:
        self.api = api

    def process_update(self, update: Dict[str, Any]) -> Dict[str, Any]:
        msg = update.get("message") or {}
        chat_id = int((msg.get("chat") or {}).get("id", 0))
        msg_id = int(msg.get("message_id", 0))
        text = str(msg.get("text") or "").strip()
        if not chat_id or not text:
            return {"kind": "ignored"}

        if text.startswith("/start") or text.startswith("/help"):
            reply = (
                "DocForge — Document Converter Bot\n"
                "Supported formats: txt, md, html, json, csv\n\n"
                "Usage:\n"
                "  /convert <target_format> <content>\n"
                "  /formats\n"
                "Example:\n"
                "  /convert html # Hello DocForge"
            )
            self.api.send_message(chat_id, reply, reply_to=msg_id)
            return {"kind": "help", "reply": reply}

        if text.startswith("/formats"):
            reply = "Supported formats: " + ", ".join(SUPPORTED_FORMATS)
            self.api.send_message(chat_id, reply, reply_to=msg_id)
            return {"kind": "formats", "reply": reply}

        if text.startswith("/convert"):
            parts = text.split(None, 2)
            if len(parts) < 3:
                reply = "Usage: /convert <txt|md|html|json|csv> <content>"
                self.api.send_message(chat_id, reply, reply_to=msg_id)
                return {"kind": "error", "reply": reply}
            target = parts[1].lower().strip()
            body = parts[2]
            try:
                src = detect_format(content=body)
                res = convert_document(body, target_format=target, source_format=src, filename=f"note.{src}")
                reply = f"[{res.source_format.upper()} -> {res.target_format.upper()} | {res.bytes_out} B]\n\n{res.content[:3500]}"
                self.api.send_message(chat_id, reply, reply_to=msg_id)
                return {"kind": "converted", "source": res.source_format, "target": res.target_format, "reply": reply}
            except Exception as exc:
                reply = f"Conversion error: {exc}"
                self.api.send_message(chat_id, reply, reply_to=msg_id)
                return {"kind": "error", "reply": reply}

        return {"kind": "ignored"}
