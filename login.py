"""Login manual sekali ke AM4 lalu tes pembacaan harga.

Membuka jendela browser. Login seperti biasa (centang "Remember me"), lalu
skrip ini mencetak harga fuel dan CO2. Sesi tersimpan di folder browser-profile
sehingga bot.py bisa memakainya tanpa login ulang.
"""

import asyncio
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

from am4 import AM4Client

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


async def main() -> None:
    client = AM4Client(
        email=os.getenv("AM4_EMAIL") or None,
        password=os.getenv("AM4_PASSWORD") or None,
        profile_dir=ROOT / "browser-profile",
        headless=False,
    )
    await client.start()
    try:
        await client.ensure_logged_in(wait_manual_s=300)
        prices = await client.get_prices()
        print(f"\nFuel: {prices.fuel}  |  CO2: {prices.co2}")
        if prices.fuel is None or prices.co2 is None:
            print("Ada harga yang tidak terbaca. Kirim log di atas ke developer.")
        else:
            print(r"Berhasil! Sekarang jalankan: .\.venv\Scripts\python.exe bot.py")
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
