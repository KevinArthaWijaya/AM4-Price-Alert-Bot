"""AM4 Price Alert: bot Discord yang memberi tahu saat harga fuel/CO2 di
Airline Manager 4 sedang murah.

Harga di AM4 berganti setiap 30 menit (menit :00 dan :30). Bot mengecek harga
1 menit setelah setiap pergantian dan mengirim alert ke channel jika harganya
di bawah batas yang ditentukan.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import logging
import os
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import tasks
from dotenv import load_dotenv

from am4 import AM4Client, LoginRequired, Prices

ROOT = Path(__file__).resolve().parent
SETTINGS_FILE = ROOT / "settings.json"

load_dotenv(ROOT / ".env")
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("bot")


def env_int(name: str, default: int | None = None) -> int | None:
    value = os.getenv(name, "").strip()
    return int(value) if value else default


# ---------- Pengaturan (bisa diubah lewat slash command) ----------

def load_settings() -> dict:
    defaults = {
        "channel_id": env_int("CHANNEL_ID"),
        "role_id": env_int("ALERT_ROLE_ID"),
        "fuel_threshold": env_int("FUEL_THRESHOLD", 1500),
        "co2_threshold": env_int("CO2_THRESHOLD", 150),
    }
    if SETTINGS_FILE.exists():
        defaults.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
    return defaults


def save_settings() -> None:
    SETTINGS_FILE.write_text(json.dumps(settings, indent=2), encoding="utf-8")


settings = load_settings()

# Cek di menit ke-1 dan ke-31 setiap jam (UTC), tepat setelah harga berganti
CHECK_TIMES = [dt.time(hour=h, minute=m, second=30, tzinfo=dt.timezone.utc)
               for h in range(24) for m in (1, 31)]

intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

am4 = AM4Client(
    email=os.getenv("AM4_EMAIL") or None,
    password=os.getenv("AM4_PASSWORD") or None,
    profile_dir=ROOT / "browser-profile",
    headless=os.getenv("HEADLESS", "true").lower() != "false",
)
am4_lock = asyncio.Lock()
last_prices: Prices | None = None
last_checked: dt.datetime | None = None


async def fetch_prices() -> Prices:
    global last_prices, last_checked
    async with am4_lock:
        prices = await am4.get_prices()
    last_prices, last_checked = prices, dt.datetime.now(dt.timezone.utc)
    log.info("Harga: fuel=%s co2=%s", prices.fuel, prices.co2)
    return prices


def fmt(price: int | None) -> str:
    return f"${price:,}" if price is not None else "tidak terbaca"


def price_window(now: dt.datetime | None = None) -> tuple[dt.datetime, dt.datetime]:
    """Awal dan akhir periode harga saat ini (harga berganti tiap :00 dan :30)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    start = now.replace(minute=0 if now.minute < 30 else 30, second=0, microsecond=0)
    return start, start + dt.timedelta(minutes=30)


def price_embed(prices: Prices, title: str, color: discord.Color) -> discord.Embed:
    emb = discord.Embed(title=title, color=color,
                        timestamp=dt.datetime.now(dt.timezone.utc))
    fuel_ok = prices.fuel is not None and prices.fuel <= settings["fuel_threshold"]
    co2_ok = prices.co2 is not None and prices.co2 <= settings["co2_threshold"]
    emb.add_field(name=f"⛽ Fuel {'✅' if fuel_ok else ''}",
                  value=f"**{fmt(prices.fuel)}** / 1000 lbs\nBatas: ${settings['fuel_threshold']:,}")
    emb.add_field(name=f"🌱 CO2 {'✅' if co2_ok else ''}",
                  value=f"**{fmt(prices.co2)}** / 1000 quota\nBatas: ${settings['co2_threshold']:,}")
    start, end = price_window()
    s, e = int(start.timestamp()), int(end.timestamp())
    emb.add_field(name="🕒 Price change",
                  value=f"Mulai: <t:{s}:t>\nBerikutnya: <t:{e}:t> (<t:{e}:R>)",
                  inline=False)
    emb.set_footer(text="Harga berganti setiap 30 menit")
    return emb


# ---------- Pengecekan berkala ----------

@tasks.loop(time=CHECK_TIMES)
async def price_check() -> None:
    channel_id = settings.get("channel_id")
    if not channel_id:
        log.warning("Channel alert belum diatur. Pakai /setchannel di Discord.")
        return
    try:
        prices = await fetch_prices()
    except LoginRequired as exc:
        log.error("%s", exc)
        return
    except Exception:  # noqa: BLE001
        log.exception("Gagal mengambil harga")
        return

    cheap = []
    if prices.fuel is not None and prices.fuel <= settings["fuel_threshold"]:
        cheap.append(f"⛽ Fuel **{fmt(prices.fuel)}**")
    if prices.co2 is not None and prices.co2 <= settings["co2_threshold"]:
        cheap.append(f"🌱 CO2 **{fmt(prices.co2)}**")
    if not cheap:
        log.info("Harga di atas batas (fuel $%s, CO2 $%s): tidak ada alert.",
                 settings["fuel_threshold"], settings["co2_threshold"])
        return

    try:
        channel = client.get_channel(channel_id) or await client.fetch_channel(channel_id)
        role_id = settings.get("role_id")
        mention = f"<@&{role_id}> " if role_id else ""
        await channel.send(
            content=f"{mention}Harga murah! " + " · ".join(cheap),
            embed=price_embed(prices, "💸 AM4 Price Alert", discord.Color.green()),
            allowed_mentions=discord.AllowedMentions(roles=True),
        )
        log.info("Alert terkirim ke #%s", getattr(channel, "name", channel_id))
    except discord.NotFound:
        log.error("Channel %s tidak ditemukan. Cek CHANNEL_ID atau pakai /setchannel.", channel_id)
    except discord.Forbidden:
        log.error("Bot tidak punya izin melihat/mengirim pesan di channel %s. "
                  "Beri izin View Channel, Send Messages, Embed Links.", channel_id)


@price_check.before_loop
async def before_price_check() -> None:
    await client.wait_until_ready()


# ---------- Slash commands ----------

@tree.command(name="harga", description="Tampilkan harga fuel dan CO2 AM4 saat ini")
async def harga(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True)
    try:
        prices = await fetch_prices()
    except Exception as exc:  # noqa: BLE001
        await interaction.followup.send(f"❌ Gagal mengambil harga: {exc}")
        return
    await interaction.followup.send(
        embed=price_embed(prices, "📊 Harga AM4 saat ini", discord.Color.blurple()))


@tree.command(name="setbatas", description="Atur batas harga untuk alert")
@app_commands.describe(jenis="Fuel atau CO2", nilai="Alert dikirim jika harga <= nilai ini")
@app_commands.choices(jenis=[app_commands.Choice(name="Fuel", value="fuel"),
                             app_commands.Choice(name="CO2", value="co2")])
@app_commands.default_permissions(manage_guild=True)
async def setbatas(interaction: discord.Interaction,
                   jenis: app_commands.Choice[str], nilai: app_commands.Range[int, 1, 10000]) -> None:
    settings[f"{jenis.value}_threshold"] = nilai
    save_settings()
    await interaction.response.send_message(f"✅ Batas {jenis.name} diatur ke **${nilai:,}**.")


@tree.command(name="setchannel", description="Kirim alert harga ke channel ini")
@app_commands.default_permissions(manage_guild=True)
async def setchannel(interaction: discord.Interaction) -> None:
    settings["channel_id"] = interaction.channel_id
    save_settings()
    await interaction.response.send_message(f"✅ Alert akan dikirim ke <#{interaction.channel_id}>.")


@tree.command(name="setrole", description="Role yang di-mention saat harga murah (kosongkan untuk mematikan)")
@app_commands.default_permissions(manage_guild=True)
async def setrole(interaction: discord.Interaction, role: discord.Role | None = None) -> None:
    settings["role_id"] = role.id if role else None
    save_settings()
    msg = f"✅ Role {role.mention} akan di-mention." if role else "✅ Mention role dimatikan."
    await interaction.response.send_message(msg, allowed_mentions=discord.AllowedMentions.none())


@tree.command(name="status", description="Lihat pengaturan dan pengecekan terakhir")
async def status(interaction: discord.Interaction) -> None:
    ch = f"<#{settings['channel_id']}>" if settings.get("channel_id") else "belum diatur"
    role = f"<@&{settings['role_id']}>" if settings.get("role_id") else "tidak ada"
    last = (f"<t:{int(last_checked.timestamp())}:R> (fuel {fmt(last_prices.fuel)}, "
            f"CO2 {fmt(last_prices.co2)})") if last_checked else "belum pernah"
    nxt = price_check.next_iteration
    nxt_s = f"<t:{int(nxt.timestamp())}:R>" if nxt else "-"
    await interaction.response.send_message(
        f"**Channel:** {ch}\n**Role:** {role}\n"
        f"**Batas:** fuel ${settings['fuel_threshold']:,} · CO2 ${settings['co2_threshold']:,}\n"
        f"**Cek terakhir:** {last}\n**Cek berikutnya:** {nxt_s}",
        allowed_mentions=discord.AllowedMentions.none(),
    )


# ---------- Startup ----------

@client.event
async def setup_hook() -> None:
    await am4.start()
    try:
        await am4.ensure_logged_in()
    except LoginRequired as exc:
        # Bot tetap online; login dicoba lagi setiap kali harga dicek
        log.error("%s", exc)
    guild_id = env_int("GUILD_ID")
    if guild_id:
        # Sinkron ke satu server: command langsung muncul
        guild = discord.Object(id=guild_id)
        tree.copy_global_to(guild=guild)
        await tree.sync(guild=guild)
    else:
        await tree.sync()
    price_check.start()


startup_checked = False


@client.event
async def on_ready() -> None:
    global startup_checked
    log.info("Bot online sebagai %s", client.user)
    if not startup_checked:
        # Cek harga sekali saat bot menyala, tanpa menunggu jadwal :01/:31
        startup_checked = True
        log.info("Cek harga awal saat startup ...")
        await price_check()


async def main() -> None:
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise SystemExit("DISCORD_TOKEN belum diisi di file .env")
    try:
        await client.start(token)
    finally:
        await am4.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
