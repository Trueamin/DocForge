![DocForge — Zero-dependency Document Converter Bot & Studio by Trueaminm](docs/images/banner.png)

# DocForge — Document Converter Bot & Studio

[توضیحات فارسی](#persian)

DocForge is a zero-dependency, bilingual document converter bot, CLI tool, and local web studio (`127.0.0.1:8790`) built with **Python 3.8+ standard library**. Convert seamlessly between **TXT**, **Markdown**, **HTML**, **JSON**, and **CSV** — both offline from your terminal/browser and via its built-in Telegram bot handler.

## Features

- **Zero-Dependency Conversion Engine** — Bidirectional conversions across `txt`, `md`, `html`, `json`, and `csv` with auto-format detection, inline Markdown styling, HTML-to-Markdown/text parsing, and Markdown table extraction.
- **Built-In Telegram Bot Handler** — Supports `/convert <format> <content>`, `/formats`, and `/help` over stdlib `urllib` polling with automatic token redaction (`[REDACTED_TOKEN]`).
- **Dark Local Web Studio** — Side-by-side editor with auto-detection, live conversion, instant file downloads, **4 dark themes** (**Matrix**, **Amber**, **Cyan**, **Dracula**), and **English (`LTR`) / Persian (`RTL`)** support with bundled **Vazir 16.1.0** fonts.
- **Security Hardening** — Localhost-only binding (`127.0.0.1:8790`), `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and path-traversal protection.

## Quick Start

```bash
# Run conversion demo
python3 docforge.py --demo

# Convert a local file
python3 docforge.py --convert notes.md --to html -o notes.html
python3 docforge.py --convert data.csv --to json -o data.json

# Launch local web studio
python3 docforge.py --open

# Start live Telegram bot
export TELEGRAM_BOT_TOKEN="123456:YOUR_BOT_TOKEN"
python3 docforge.py --bot

# Run test suite
python3 -m unittest discover -s tests -v
```

## Author

Built by **Trueaminm** — [github.com/Trueamin](https://github.com/Trueamin)

---

<a id="persian"></a>
<div dir="rtl">

## DocForge — ربات و استودیو تبدیل اسناد بدون وابستگی

**DocForge** یک ابزار دوزبانه (فارسی / انگلیسی) برای تبدیل اسناد بین فرمت‌های **TXT**، **Markdown**، **HTML**، **JSON** و **CSV** است که فقط با کتابخانه استاندارد **Python 3.8+** اجرا می‌شود و شامل استودیو وب محلی (`127.0.0.1:8790`)، خط فرمان (CLI) و هندلر ربات تلگرام است.

### شروع سریع

```bash
# اجرای دمو
python3 docforge.py --demo

# تبدیل فایل محلی
python3 docforge.py --convert notes.md --to html -o notes.html

# اجرای استودیو وب محلی
python3 docforge.py --open

# اجرای ربات تلگرام
export TELEGRAM_BOT_TOKEN="123456:YOUR_BOT_TOKEN"
python3 docforge.py --bot

# اجرای تست‌ها
python3 -m unittest discover -s tests -v
```

### سازنده

طراحی و پیاده‌سازی توسط **Trueaminm** — [github.com/Trueamin](https://github.com/Trueamin)

</div>
