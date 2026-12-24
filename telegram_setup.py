"""Bantu mencari TELEGRAM_CHAT_ID dan mengetes pengiriman ke Telegram.

Cara pakai:
1. Isi TELEGRAM_BOT_TOKEN di .env (token dari @BotFather).
2. Kirim pesan apa saja ke bot Anda di Telegram (atau tambahkan bot ke grup
   lalu kirim pesan di grup itu).
3. Jalankan:  .\\.venv\\Scripts\\python.exe telegram_setup.py
"""

import asyncio
import os
from pathlib import Path

import aiohttp
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


async def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN belum diisi di .env")
    base = f"https://api.telegram.org/bot{token}"
    async with aiohttp.ClientSession() as s:
        me = await (await s.get(f"{base}/getMe")).json()
        if not me.get("ok"):
            raise SystemExit(f"Token ditolak Telegram: {me.get('description')}")
        print(f"Bot: @{me['result']['username']}\n")

        chat_ids = [c.strip() for c in os.getenv("TELEGRAM_CHAT_ID", "").split(",") if c.strip()]
        if chat_ids:
            for cid in chat_ids:
                r = await (await s.post(f"{base}/sendMessage", json={
                    "chat_id": cid, "text": "✅ Tes dari AM4 Price Alert berhasil!"})).json()
                print(f"Kirim tes ke {cid}: {'berhasil' if r.get('ok') else r.get('description')}")
            return

        upd = await (await s.get(f"{base}/getUpdates")).json()
        chats = {}
        for u in upd.get("result", []):
            msg = u.get("message") or u.get("channel_post") or u.get("my_chat_member") or {}
            chat = msg.get("chat")
            if chat:
                name = chat.get("title") or chat.get("username") or chat.get("first_name")
                chats[chat["id"]] = f"{chat['type']}: {name}"
        if not chats:
            print("Belum ada pesan masuk. Kirim pesan ke bot Anda di Telegram dulu, "
                  "lalu jalankan skrip ini lagi.")
            return
        print("Chat yang ditemukan (salin ID ke TELEGRAM_CHAT_ID di .env):")
        for cid, desc in chats.items():
            print(f"  {cid}   ({desc})")


if __name__ == "__main__":
    asyncio.run(main())
