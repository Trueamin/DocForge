#!/usr/bin/env python3
"""DocForge — Zero-dependency Document Converter Bot, CLI & local web studio."""

from __future__ import annotations

import argparse
import os
import sys
import time
import webbrowser

from docforge import __version__
from docforge.bot import DocForgeBot, TelegramClient
from docforge.converter import SUPPORTED_FORMATS, convert_document
from docforge.server import create_server


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="docforge",
        description="Zero-dependency Document Converter Bot & Studio by Trueaminm.",
    )
    p.add_argument("--version", action="version", version=f"DocForge {__version__}")
    p.add_argument("--convert", metavar="INPUT_FILE", help="Convert a local document file")
    p.add_argument("--to", choices=SUPPORTED_FORMATS, help="Target format for --convert")
    p.add_argument("--output", "-o", metavar="OUTPUT_FILE", help="Write converted result to file")
    p.add_argument("--demo", action="store_true", help="Run a quick Markdown -> HTML & CSV -> JSON demo")
    p.add_argument("--bot", action="store_true", help="Start live Telegram polling bot (uses TELEGRAM_BOT_TOKEN)")
    p.add_argument("--token", help="Telegram bot token (prefer TELEGRAM_BOT_TOKEN env var)")
    p.add_argument("--host", default="127.0.0.1", help="Bind host for web studio (default: 127.0.0.1)")
    p.add_argument("--port", type=int, default=8790, help="Port for web studio (default: 8790)")
    p.add_argument("--open", action="store_true", help="Open web studio automatically in browser")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)

    if args.demo:
        sample_md = "# DocForge Demo\n\nConvert **Markdown**, `HTML`, CSV, and JSON cleanly.\n\n- Zero dependencies\n- EN/FA RTL studio\n"
        r1 = convert_document(sample_md, target_format="html", source_format="md", filename="demo.md")
        sample_csv = "name,role\nAmin,Engineer\nSara,Designer\n"
        r2 = convert_document(sample_csv, target_format="json", source_format="csv", filename="team.csv")
        print(f"DocForge v{__version__} · Document Converter Demo · Trueaminm")
        print(f"  [MD  -> HTML] {r1.bytes_in} B -> {r1.bytes_out} B ({r1.filename})")
        print(f"  [CSV -> JSON] {r2.bytes_in} B -> {r2.bytes_out} B ({r2.filename})")
        return 0

    if args.convert:
        if not args.to:
            print("Specify --to <txt|md|html|json|csv>.", file=sys.stderr)
            return 1
        in_path = os.path.abspath(args.convert)
        with open(in_path, "r", encoding="utf-8") as fh:
            raw = fh.read()
        res = convert_document(raw, target_format=args.to, filename=os.path.basename(in_path))
        if args.output:
            out_path = os.path.abspath(args.output)
            with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(res.content)
            print(f"Converted {res.source_format} -> {res.target_format} ({res.bytes_out:,} bytes) -> {args.output}")
        else:
            sys.stdout.write(res.content)
        return 0

    if args.bot:
        token = args.token or os.environ.get("TELEGRAM_BOT_TOKEN", "")
        if not token:
            print("Missing bot token. Set TELEGRAM_BOT_TOKEN env var or pass --token.", file=sys.stderr)
            return 1
        api = TelegramClient(token)
        me = api.get_me()
        bot = DocForgeBot(api)
        print(f"DocForge Bot connected as @{me.get('username', 'bot')}. Press Ctrl+C to stop.")
        offset = 0
        try:
            while True:
                updates = api.get_updates(offset=offset, timeout=20)
                for upd in updates:
                    offset = max(offset, int(upd.get("update_id", 0)) + 1)
                    bot.process_update(upd)
        except KeyboardInterrupt:
            print("\nDocForge Bot stopped.")
        return 0

    srv = create_server(host=args.host, port=args.port)
    url = f"http://{args.host}:{srv.server_address[1]}"
    print(f"DocForge v{__version__} listening on {url}")
    print("Press Ctrl+C to stop.")
    if args.open:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nDocForge stopped.")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
