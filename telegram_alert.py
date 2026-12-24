"""Telegram untuk AM4 Price Alert: kirim alert dan terima command (/harga dll).

Bot bisa dipakai publik: siapa pun bisa /subscribe untuk menerima alert.
Command diterima lewat long polling (getUpdates), jadi tidak perlu server/webhook.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import os
from typing import Awaitable, Callable
from zoneinfo import ZoneInfo

import aiohttp

from i18n import t

log = logging.getLogger("telegram")

API = "https://api.telegram.org/bot{token}/{method}"

# Daftar command yang tampil saat mengetik "/" di Telegram, per bahasa
COMMANDS = {
    "id": [
        ("subscribe", "Terima alert harga murah di chat ini"),
        ("unsubscribe", "Berhenti menerima alert"),
        ("harga", "Harga fuel dan CO2 saat ini"),
        ("setbatas", "Atur batas: /setbatas fuel 1500 atau /setbatas co2 150"),
        ("status", "Pengaturan chat ini"),
        ("ping", "Cek status bot"),
        ("language", "Ganti bahasa / change language"),
        ("help", "Daftar command"),
    ],
    "en": [
        ("subscribe", "Get low-price alerts in this chat"),
        ("unsubscribe", "Stop getting alerts"),
        ("price", "Current fuel and CO2 prices"),
        ("setlimit", "Set limit: /setlimit fuel 1500 or /setlimit co2 150"),
        ("status", "Settings for this chat"),
        ("ping", "Check bot status"),
        ("language", "Change language / ganti bahasa"),
        ("help", "Command list"),
    ],
}
# Nama alternatif -> nama utama
ALIASES = {"price": "harga", "setlimit": "setbatas", "bahasa": "language", "lang": "language"}
# Command yang di grup hanya boleh dipakai admin grup
ADMIN_COMMANDS = {"start", "subscribe", "unsubscribe", "setbatas", "language"}

# handler(chat_id, command, args, is_admin, language_code) -> teks balasan
Handler = Callable[[str, str, list[str], bool, str | None], Awaitable[str]]


def token() -> str | None:
    return os.getenv("TELEGRAM_BOT_TOKEN", "").strip() or None


def enabled() -> bool:
    return token() is not None


def owner_chats() -> list[str]:
    """Chat di TELEGRAM_CHAT_ID: otomatis menjadi pelanggan."""
    return [c.strip() for c in os.getenv("TELEGRAM_CHAT_ID", "").split(",") if c.strip()]


def local_tz() -> dt.tzinfo:
    try:
        return ZoneInfo(os.getenv("TIMEZONE", "Asia/Jakarta"))
    except Exception:  # noqa: BLE001
        return dt.timezone(dt.timedelta(hours=7), "WIB")


def fmt_time(t: dt.datetime) -> str:
    t = t.astimezone(local_tz())
    return f"{t:%H:%M} {t.tzname() or ''}".strip()


def format_alert(fuel: int | None, co2: int | None, fuel_limit: int, co2_limit: int,
                 window: tuple[dt.datetime, dt.datetime], lang: str = "id",
                 title_key: str = "alert_title") -> str:
    """Pesan harga dalam format HTML Telegram."""
    def line(icon: str, name: str, price: int | None, limit: int, unit: str) -> str:
        if price is None:
            return f"{icon} {name}: {t(lang, 'unreadable')}"
        mark = " ✅" if price <= limit else ""
        return (f"{icon} <b>{name}: ${price:,}</b> / {unit}{mark}\n"
                f"      {t(lang, 'limit')}: ${limit:,}")

    minutes_left = max(0, int((window[1] - dt.datetime.now(dt.timezone.utc)).total_seconds() // 60))
    return (
        f"<b>{t(lang, title_key)}</b>\n\n"
        f"{line('⛽', 'Fuel', fuel, fuel_limit, '1000 lbs')}\n"
        f"{line('🌱', 'CO2', co2, co2_limit, '1000 quota')}\n\n"
        f"<b>{t(lang, 'price_change')}</b>\n"
        f"{t(lang, 'starts')}: {fmt_time(window[0])}\n"
        f"{t(lang, 'next')}: {fmt_time(window[1])} ({t(lang, 'minutes_left', m=minutes_left)})"
    )


def parse_command(text: str) -> tuple[str, list[str]] | None:
    """'/price@NamaBot x y' -> ('harga', ['x', 'y']); bukan command -> None."""
    text = text.strip()
    if not text.startswith("/"):
        return None
    parts = text.split()
    cmd = parts[0][1:].split("@")[0].lower()
    return ALIASES.get(cmd, cmd), parts[1:]


async def latency_ms() -> int | None:
    """Waktu bolak-balik ke server Telegram (ms)."""
    if not enabled():
        return None
    loop = asyncio.get_running_loop()
    start = loop.time()
    try:
        async with aiohttp.ClientSession() as session:
            await _call(session, "getMe", http_timeout=10)
    except Exception:  # noqa: BLE001
        return None
    return round((loop.time() - start) * 1000)


async def _call(session: aiohttp.ClientSession, method: str, payload: dict | None = None,
                http_timeout: float = 20) -> dict:
    async with session.post(API.format(token=token(), method=method), json=payload or {},
                            timeout=aiohttp.ClientTimeout(total=http_timeout)) as r:
        return await r.json(content_type=None)


async def _send_to(session: aiohttp.ClientSession, chat_id: str, text: str) -> str:
    """Kirim pesan. Hasil: 'ok', 'gone' (bot diblokir/dikeluarkan) atau 'error'."""
    try:
        data = await _call(session, "sendMessage", {
            "chat_id": chat_id, "text": text, "parse_mode": "HTML",
            "disable_web_page_preview": True})
    except Exception as exc:  # noqa: BLE001
        log.error("Gagal kirim ke Telegram (chat %s): %s", chat_id, exc)
        return "error"
    if data.get("ok"):
        return "ok"
    log.warning("Telegram menolak (chat %s): %s", chat_id, data.get("description"))
    # 403 = bot diblokir / dikeluarkan dari grup; 400 chat not found = chat hilang
    if data.get("error_code") == 403 or "chat not found" in str(data.get("description")):
        return "gone"
    return "error"


async def send_many(messages: list[tuple[str, str]]) -> list[str]:
    """Kirim [(chat_id, teks), ...]. Mengembalikan chat yang sudah tidak bisa dihubungi."""
    if not (enabled() and messages):
        return []
    gone: list[str] = []
    sent = 0
    async with aiohttp.ClientSession() as session:
        for chat_id, text in messages:
            result = await _send_to(session, chat_id, text)
            if result == "ok":
                sent += 1
            elif result == "gone":
                gone.append(chat_id)
            await asyncio.sleep(0.05)  # batas Telegram ± 30 pesan/detik
    log.info("Alert Telegram terkirim ke %d chat", sent)
    return gone


async def _is_admin(session: aiohttp.ClientSession, chat: dict, user_id: int | None) -> bool:
    if chat.get("type") == "private":
        return True
    if user_id is None:
        return False
    try:
        data = await _call(session, "getChatMember", {"chat_id": chat["id"], "user_id": user_id})
        return data.get("result", {}).get("status") in ("creator", "administrator")
    except Exception:  # noqa: BLE001
        return False


async def poll(handler: Handler) -> None:
    """Terima command dari Telegram terus-menerus dan balas dengan hasil handler."""
    if not enabled():
        return
    offset = 0
    async with aiohttp.ClientSession() as session:
        try:
            me = await _call(session, "getMe")
            if not me.get("ok"):
                log.error("TELEGRAM_BOT_TOKEN ditolak: %s", me.get("description"))
                return
            for lang, cmds in COMMANDS.items():
                payload = {"commands": [{"command": c, "description": d} for c, d in cmds]}
                if lang == "en":
                    payload["language_code"] = "en"
                else:
                    await _call(session, "setMyCommands", dict(payload))  # default semua bahasa
                    payload["language_code"] = "id"
                await _call(session, "setMyCommands", payload)
            # Lewati pesan lama yang masuk saat bot mati
            old = await _call(session, "getUpdates", {"offset": -1})
            if old.get("result"):
                offset = old["result"][-1]["update_id"] + 1
            log.info("Telegram @%s siap menerima command.", me["result"]["username"])
        except Exception as exc:  # noqa: BLE001
            log.warning("Inisialisasi Telegram gagal: %s", exc)

        while True:
            try:
                data = await _call(session, "getUpdates", {
                    "offset": offset, "timeout": 50, "allowed_updates": ["message"]},
                    http_timeout=65)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                log.warning("Polling Telegram error: %s (coba lagi 10 detik)", exc)
                await asyncio.sleep(10)
                continue
            if not data.get("ok"):
                log.error("Polling Telegram ditolak: %s", data.get("description"))
                await asyncio.sleep(30)
                continue

            for upd in data.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message") or {}
                parsed = parse_command(msg.get("text") or "")
                if not parsed:
                    continue
                cmd, args = parsed
                chat = msg["chat"]
                sender = msg.get("from") or {}
                is_admin = True
                if cmd in ADMIN_COMMANDS:
                    is_admin = await _is_admin(session, chat, sender.get("id"))
                try:
                    reply = await handler(str(chat["id"]), cmd, args, is_admin,
                                          sender.get("language_code"))
                except Exception as exc:  # noqa: BLE001
                    log.exception("Error menjalankan /%s", cmd)
                    reply = f"❌ Error: {exc}"
                if reply:
                    await _send_to(session, str(chat["id"]), reply)
