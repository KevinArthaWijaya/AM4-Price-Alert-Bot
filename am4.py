"""Membaca harga fuel dan CO2 dari Airline Manager 4 lewat browser yang sudah login.

Login dilakukan dengan Playwright (Chromium) memakai profil browser yang disimpan
di folder ``browser-profile`` supaya cookie "remember me" tetap ada antar-restart.
Setelah login, halaman harga diambil dengan ``fetch()`` dari dalam halaman game,
jadi cookie sesi ikut terkirim seperti saat Anda membuka menu Fuel di browser.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

from playwright.async_api import BrowserContext, Page, async_playwright

log = logging.getLogger("am4")

BASE_URL = "https://www.airlinemanager.com/"

# Pola harga: "$ 1,234" atau "$1.234"
_PRICE_RE = re.compile(r"\$\s*([\d.,]+)")
# Riwayat 10 harga terakhir yang disisipkan game di dalam HTML popup
_CHART_RE = {
    "fuel": re.compile(r"fuel_startFuelChart\(\s*\[([\d,\s]*)\]"),
    "co2": re.compile(r"co2_startCo2Chart\(\s*\[([\d,\s]*)\]"),
}
_PANEL_ID = {"fuel": "fuelMain", "co2": "co2Main"}
_PAGE = {"fuel": "fuel.php", "co2": "co2.php"}


class LoginRequired(RuntimeError):
    """Sesi AM4 tidak login dan login otomatis gagal (mis. ada captcha)."""


@dataclass
class Prices:
    fuel: int | None
    co2: int | None


def _to_int(text: str) -> int | None:
    digits = re.sub(r"[^\d]", "", text)
    return int(digits) if digits else None


def parse_price(html: str, kind: str) -> int | None:
    """Ambil harga saat ini dari HTML popup fuel/CO2."""
    panel_id = _PANEL_ID[kind]
    idx = html.find(f'id="{panel_id}"')
    if idx == -1:
        idx = html.find(f"id='{panel_id}'")
    if idx != -1:
        section = html[idx: idx + 6000]
        # Harga ditampilkan di dalam <b>$ 1,234</b>
        m = re.search(r"<b[^>]*>\s*\$\s*([\d.,]+)\s*</b>", section)
        if not m:
            m = _PRICE_RE.search(re.sub(r"<[^>]+>", " ", section))
        if m:
            return _to_int(m.group(1))
    # Cadangan: nilai terakhir di grafik riwayat harga
    m = _CHART_RE[kind].search(html)
    if m:
        values = [v for v in (x.strip() for x in m.group(1).split(",")) if v]
        if values:
            return _to_int(values[-1])
    return None


class AM4Client:
    def __init__(self, email: str | None, password: str | None,
                 profile_dir: Path, headless: bool = True) -> None:
        self.email = email
        self.password = password
        self.profile_dir = profile_dir
        self.headless = headless
        self._pw = None
        self._ctx: BrowserContext | None = None
        self._page: Page | None = None

    async def start(self) -> None:
        self._pw = await async_playwright().start()
        self._ctx = await self._pw.chromium.launch_persistent_context(
            str(self.profile_dir), headless=self.headless,
        )
        self._page = self._ctx.pages[0] if self._ctx.pages else await self._ctx.new_page()

    async def close(self) -> None:
        if self._ctx:
            await self._ctx.close()
        if self._pw:
            await self._pw.stop()

    async def _is_logged_in(self) -> bool:
        page = self._page
        # Halaman game punya saldo di #headerAccount dan tidak punya form login
        has_money = await page.locator("#headerAccount").count() > 0
        has_form = await page.locator("#loginForm").count() > 0
        return has_money and not has_form

    async def ensure_logged_in(self, wait_manual_s: int = 0) -> None:
        page = self._page
        await page.goto(BASE_URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)
        if await self._is_logged_in():
            return

        if self.email and self.password:
            log.info("Mencoba login otomatis ke AM4 ...")
            try:
                await page.evaluate("typeof login === 'function' && login('show')")
            except Exception:
                pass
            try:
                await page.locator("#lEmail").wait_for(state="visible", timeout=10000)
                await page.fill("#lEmail", self.email)
                await page.fill("#lPass", self.password)
                # Checkbox "Remember me" disembunyikan oleh CSS dan wajib dicentang,
                # jadi dicentang lewat JavaScript, bukan diklik.
                await page.evaluate("""() => {
                    const r = document.querySelector('#remember');
                    if (r && !r.checked) {
                        r.checked = true;
                        r.dispatchEvent(new Event('input', {bubbles: true}));
                        r.dispatchEvent(new Event('change', {bubbles: true}));
                    }
                }""")
                try:
                    await page.click("#btnLogin", timeout=5000)
                except Exception:
                    await page.evaluate("document.querySelector('#btnLogin').click()")
                await page.wait_for_selector("#headerAccount", timeout=20000)
                await page.wait_for_timeout(2000)
            except Exception as exc:  # noqa: BLE001
                log.warning("Login otomatis gagal: %s", exc)

        if not await self._is_logged_in() and wait_manual_s > 0:
            log.warning("Belum login. Silakan login manual di jendela browser "
                        "(menunggu %s detik) ...", wait_manual_s)
            try:
                await page.wait_for_selector("#headerAccount", timeout=wait_manual_s * 1000)
                await page.wait_for_timeout(2000)
            except Exception:
                pass

        if not await self._is_logged_in():
            raise LoginRequired(
                "Tidak bisa login ke AM4. Cek AM4_EMAIL/AM4_PASSWORD di .env, atau "
                r"jalankan `.\.venv\Scripts\python.exe login.py` untuk login manual "
                "(centang Remember me)."
            )
        log.info("Login AM4 berhasil.")

    async def _fetch_html(self, path: str) -> str:
        return await self._page.evaluate(
            """async (p) => {
                const r = await fetch(p, {credentials: 'include'});
                return await r.text();
            }""",
            path,
        )

    async def get_prices(self) -> Prices:
        result: dict[str, int | None] = {}
        for kind in ("fuel", "co2"):
            html = await self._fetch_html(_PAGE[kind])
            price = parse_price(html, kind)
            if price is None and kind == "co2":
                # Beberapa versi game menaruh panel CO2 di halaman fuel.php
                price = parse_price(await self._fetch_html(_PAGE["fuel"]), "co2")
            if price is None and ("lEmail" in html or "loginForm" in html):
                # Sesi kedaluwarsa: login ulang lalu coba sekali lagi
                await self.ensure_logged_in()
                price = parse_price(await self._fetch_html(_PAGE[kind]), kind)
            if price is None:
                log.warning("Harga %s tidak ditemukan. Cuplikan HTML: %r", kind, html[:300])
            result[kind] = price
        return Prices(fuel=result["fuel"], co2=result["co2"])
