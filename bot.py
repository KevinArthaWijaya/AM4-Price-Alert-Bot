"""AM4 Price Alert: bot Discord & Telegram yang memberi tahu saat harga fuel/CO2
di Airline Manager 4 sedang murah.

Harga di AM4 berganti setiap 30 menit (menit :00 dan :30). Bot mengecek harga
1,5 menit setelah setiap pergantian dan mengirim alert jika harganya di bawah
batas yang ditentukan. Mendukung Bahasa Indonesia dan English.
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

import telegram_alert
from am4 import AM4Client, LoginRequired, Prices
from i18n import DISCORD_EN, LANG_NAMES, LANGS, default_lang, from_locale, parse_lang, t

ROOT = Path(__file__).resolve().parent
SETTINGS_FILE = ROOT / "settings.json"
SUBS_FILE = ROOT / "telegram_subscribers.json"
TG_LANG_FILE = ROOT / "telegram_lang.json"

load_dotenv(ROOT / ".env")
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("bot")


def env_int(name: str, default: int | None = None) -> int | None:
    value = os.getenv(name, "").strip()
    return int(value) if value else default


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


# ---------- Pengaturan Discord (per server) ----------
# settings.json:
# {"guilds": {guild_id: {"channel_id", "role_id", "fuel_threshold", "co2_threshold", "lang"}}}
# Batas default selalu dari .env (FUEL_THRESHOLD / CO2_THRESHOLD).

def load_settings() -> dict:
    data = {
        "fuel_threshold": env_int("FUEL_THRESHOLD", 1500),
        "co2_threshold": env_int("CO2_THRESHOLD", 150),
        "guilds": {},
    }
    saved = load_json(SETTINGS_FILE)
    saved.pop("fuel_threshold", None)
    saved.pop("co2_threshold", None)
    data.update(saved)
    # Versi lama menyimpan satu channel untuk semua server; dipindah saat bot online
    data.setdefault("legacy_channel_id", data.pop("channel_id", None) or env_int("CHANNEL_ID"))
    data.setdefault("legacy_role_id", data.pop("role_id", None) or env_int("ALERT_ROLE_ID"))
    return data


def save_settings() -> None:
    save_json(SETTINGS_FILE, settings)


def guild_cfg(guild_id: int) -> dict:
    return settings["guilds"].setdefault(str(guild_id), {})


def guild_limits(guild_id: int | None) -> tuple[int, int]:
    cfg = settings["guilds"].get(str(guild_id), {}) if guild_id else {}
    return (cfg.get("fuel_threshold", settings["fuel_threshold"]),
            cfg.get("co2_threshold", settings["co2_threshold"]))


def guild_lang(guild_id: int | None) -> str:
    """Bahasa server: pilihan /bahasa -> bahasa server di Discord -> LANGUAGE di .env."""
    if guild_id:
        lang = settings["guilds"].get(str(guild_id), {}).get("lang")
        if lang in LANGS:
            return lang
        guild = client.get_guild(int(guild_id))
        detected = from_locale(str(guild.preferred_locale)) if guild else None
        if detected:
            return detected
    return default_lang()


settings = load_settings()


# ---------- Pelanggan Telegram ----------
# telegram_subscribers.json: {chat_id: {"fuel_threshold": int, "co2_threshold": int}}
# telegram_lang.json:        {chat_id: "id" | "en"}

def load_subscribers() -> dict[str, dict]:
    subs = load_json(SUBS_FILE)
    for chat_id in telegram_alert.owner_chats():
        subs.setdefault(chat_id, {})
    return subs


def save_subscribers() -> None:
    save_json(SUBS_FILE, subscribers)


def sub_limits(chat_id: str) -> tuple[int, int]:
    s = subscribers.get(chat_id, {})
    return (s.get("fuel_threshold", settings["fuel_threshold"]),
            s.get("co2_threshold", settings["co2_threshold"]))


def chat_lang(chat_id: str, language_code: str | None = None) -> str:
    """Bahasa chat: pilihan /language -> bahasa aplikasi Telegram -> LANGUAGE di .env."""
    return tg_langs.get(chat_id) or from_locale(language_code) or default_lang()


subscribers = load_subscribers()
tg_langs: dict[str, str] = load_json(TG_LANG_FILE)


# ---------- AM4 & harga ----------

# Cek di menit ke-1 dan ke-31 setiap jam (UTC), tepat setelah harga berganti
CHECK_TIMES = [dt.time(hour=h, minute=m, second=30, tzinfo=dt.timezone.utc)
               for h in range(24) for m in (1, 31)]

CHANNEL_FREE_COMMANDS = {"setchannel", "unsetchannel"}   # admin tetap bisa memindah channel


class GuardedTree(app_commands.CommandTree):
    """Kalau server sudah /setchannel, command hanya bisa dipakai di channel alert itu."""

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.guild_id is None or interaction.type == discord.InteractionType.autocomplete:
            return True
        if interaction.command and interaction.command.name in CHANNEL_FREE_COMMANDS:
            return True
        ch_id = settings["guilds"].get(str(interaction.guild_id), {}).get("channel_id")
        if not ch_id:
            return True
        here = {interaction.channel_id, getattr(interaction.channel, "parent_id", None)}
        if ch_id in here:
            return True
        await interaction.response.send_message(
            t(guild_lang(interaction.guild_id), "d_only_in", ch=ch_id), ephemeral=True)
        return False


intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = GuardedTree(client)

am4 = AM4Client(
    email=os.getenv("AM4_EMAIL") or None,
    password=os.getenv("AM4_PASSWORD") or None,
    profile_dir=ROOT / "browser-profile",
    headless=os.getenv("HEADLESS", "true").lower() != "false",
)
am4_lock = asyncio.Lock()
last_prices: Prices | None = None
last_checked: dt.datetime | None = None
started_at = dt.datetime.now(dt.timezone.utc)


async def fetch_prices() -> Prices:
    global last_prices, last_checked
    async with am4_lock:
        prices = await am4.get_prices()
    last_prices, last_checked = prices, dt.datetime.now(dt.timezone.utc)
    log.info("Harga: fuel=%s co2=%s", prices.fuel, prices.co2)
    return prices


async def cached_prices() -> Prices:
    """Harga periode ini dari cache; ambil dari AM4 hanya jika belum ada.

    Mencegah akun AM4 dibuka setiap kali ada yang mengetik /harga.
    """
    start, _ = price_window()
    fresh_after = start + dt.timedelta(seconds=60)  # beri waktu game memperbarui harga
    if (last_checked and last_prices and last_checked >= fresh_after
            and last_prices.fuel is not None and last_prices.co2 is not None):
        return last_prices
    return await fetch_prices()


def fmt(price: int | None, lang: str = "id") -> str:
    return f"${price:,}" if price is not None else t(lang, "unreadable")


def price_window(now: dt.datetime | None = None) -> tuple[dt.datetime, dt.datetime]:
    """Awal dan akhir periode harga saat ini (harga berganti tiap :00 dan :30)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    start = now.replace(minute=0 if now.minute < 30 else 30, second=0, microsecond=0)
    return start, start + dt.timedelta(minutes=30)


def html_to_md(text: str) -> str:
    """Teks HTML Telegram (<b>, <i>) -> markdown Discord."""
    return (text.replace("<b>", "**").replace("</b>", "**")
            .replace("<i>", "*").replace("</i>", "*"))


def uptime_text(lang: str) -> str:
    secs = int((dt.datetime.now(dt.timezone.utc) - started_at).total_seconds())
    return t(lang, "uptime", h=secs // 3600, m=secs % 3600 // 60)


def price_embed(prices: Prices, title_key: str, color: discord.Color,
                guild_id: int | None = None) -> discord.Embed:
    lang = guild_lang(guild_id)
    fuel_lim, co2_lim = guild_limits(guild_id)
    emb = discord.Embed(title=t(lang, title_key), color=color,
                        timestamp=dt.datetime.now(dt.timezone.utc))
    fuel_ok = prices.fuel is not None and prices.fuel <= fuel_lim
    co2_ok = prices.co2 is not None and prices.co2 <= co2_lim
    emb.add_field(name=f"⛽ Fuel {'✅' if fuel_ok else ''}",
                  value=f"**{fmt(prices.fuel, lang)}** / 1000 lbs\n{t(lang, 'limit')}: ${fuel_lim:,}")
    emb.add_field(name=f"🌱 CO2 {'✅' if co2_ok else ''}",
                  value=f"**{fmt(prices.co2, lang)}** / 1000 quota\n{t(lang, 'limit')}: ${co2_lim:,}")
    start, end = price_window()
    s, e = int(start.timestamp()), int(end.timestamp())
    emb.add_field(name=t(lang, "price_change"),
                  value=f"{t(lang, 'starts')}: <t:{s}:t>\n{t(lang, 'next')}: <t:{e}:t> (<t:{e}:R>)",
                  inline=False)
    emb.set_footer(text=t(lang, "footer"))
    return emb


# ---------- Pengecekan berkala ----------

@tasks.loop(time=CHECK_TIMES)
async def price_check() -> None:
    discord_targets = {gid: cfg for gid, cfg in settings["guilds"].items()
                       if cfg.get("channel_id")}
    if not discord_targets and not (telegram_alert.enabled() and subscribers):
        log.warning("Tujuan alert belum diatur. Pakai /setchannel di Discord "
                    "atau /start di bot Telegram.")
        return
    try:
        prices = await fetch_prices()
    except LoginRequired as exc:
        log.error("%s", exc)
        return
    except Exception:  # noqa: BLE001
        log.exception("Gagal mengambil harga")
        return

    # Telegram: tiap pelanggan dicek dengan batas & bahasanya sendiri
    if telegram_alert.enabled() and subscribers:
        window = price_window()
        messages = []
        for chat_id in list(subscribers):
            fuel_lim, co2_lim = sub_limits(chat_id)
            if ((prices.fuel is not None and prices.fuel <= fuel_lim)
                    or (prices.co2 is not None and prices.co2 <= co2_lim)):
                messages.append((chat_id, telegram_alert.format_alert(
                    prices.fuel, prices.co2, fuel_lim, co2_lim, window, chat_lang(chat_id))))
        gone = await telegram_alert.send_many(messages)
        if gone:
            for chat_id in gone:
                subscribers.pop(chat_id, None)
            save_subscribers()
            log.info("%d pelanggan Telegram dihapus (bot diblokir/dikeluarkan).", len(gone))

    # Discord: tiap server dicek dengan batas & bahasanya sendiri
    for gid, cfg in discord_targets.items():
        fuel_lim, co2_lim = guild_limits(int(gid))
        lang = guild_lang(int(gid))
        cheap = []
        if prices.fuel is not None and prices.fuel <= fuel_lim:
            cheap.append(f"⛽ Fuel **{fmt(prices.fuel, lang)}**")
        if prices.co2 is not None and prices.co2 <= co2_lim:
            cheap.append(f"🌱 CO2 **{fmt(prices.co2, lang)}**")
        if not cheap:
            continue
        channel_id = cfg["channel_id"]
        try:
            channel = client.get_channel(channel_id) or await client.fetch_channel(channel_id)
            role_id = cfg.get("role_id")
            mention = f"<@&{role_id}> " if role_id else ""
            await channel.send(
                content=f"{mention}{t(lang, 'cheap')} " + " · ".join(cheap),
                embed=price_embed(prices, "alert_title", discord.Color.green(), int(gid)),
                allowed_mentions=discord.AllowedMentions(roles=True),
            )
            log.info("Alert Discord terkirim ke #%s (server %s)",
                     getattr(channel, "name", channel_id), gid)
        except discord.NotFound:
            log.error("Channel %s (server %s) tidak ditemukan; dilepas otomatis.", channel_id, gid)
            cfg.pop("channel_id", None)
            save_settings()
        except discord.Forbidden:
            log.error("Bot tidak punya izin kirim pesan di channel %s (server %s). "
                      "Beri izin View Channel, Send Messages, Embed Links.", channel_id, gid)
        except Exception:  # noqa: BLE001
            log.exception("Gagal kirim alert ke server %s", gid)


@price_check.before_loop
async def before_price_check() -> None:
    await client.wait_until_ready()


# ---------- Slash commands Discord ----------
# Nama & deskripsi ditulis dalam Bahasa Indonesia; klien Discord berbahasa Inggris
# melihat versi Inggrisnya lewat Translator di bawah (mis. /harga tampil sebagai /price).

class BotTranslator(app_commands.Translator):
    async def translate(self, string: app_commands.locale_str, locale: discord.Locale,
                        context: app_commands.TranslationContext) -> str | None:
        if from_locale(str(locale)) == "en":
            return DISCORD_EN.get(string.message)
        return None


@tree.command(name="harga", description="Tampilkan harga fuel dan CO2 AM4 saat ini")
async def harga(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True, ephemeral=True)
    lang = guild_lang(interaction.guild_id)
    try:
        prices = await cached_prices()
    except Exception as exc:  # noqa: BLE001
        await interaction.followup.send(t(lang, "fetch_failed", err=exc), ephemeral=True)
        return
    await interaction.followup.send(
        embed=price_embed(prices, "current_title", discord.Color.blurple(), interaction.guild_id),
        ephemeral=True)


@tree.command(name="setbatas", description="Atur batas harga alert untuk server ini")
@app_commands.describe(jenis="Fuel atau CO2", nilai="Alert dikirim jika harga <= nilai ini")
@app_commands.choices(jenis=[app_commands.Choice(name="Fuel", value="fuel"),
                             app_commands.Choice(name="CO2", value="co2")])
@app_commands.guild_only()
@app_commands.default_permissions(manage_guild=True)
async def setbatas(interaction: discord.Interaction,
                   jenis: app_commands.Choice[str], nilai: app_commands.Range[int, 1, 10000]) -> None:
    guild_cfg(interaction.guild_id)[f"{jenis.value}_threshold"] = nilai
    save_settings()
    lang = guild_lang(interaction.guild_id)
    await interaction.response.send_message(t(lang, "d_limit_set", kind=jenis.name, value=nilai),
                                            ephemeral=True)


@tree.command(name="setchannel", description="Kirim alert harga ke channel ini")
@app_commands.guild_only()
@app_commands.default_permissions(manage_guild=True)
async def setchannel(interaction: discord.Interaction) -> None:
    guild_cfg(interaction.guild_id)["channel_id"] = interaction.channel_id
    save_settings()
    lang = guild_lang(interaction.guild_id)
    await interaction.response.send_message(t(lang, "d_channel_set", ch=interaction.channel_id),
                                            ephemeral=True)


@tree.command(name="unsetchannel", description="Matikan alert harga di server ini")
@app_commands.guild_only()
@app_commands.default_permissions(manage_guild=True)
async def unsetchannel(interaction: discord.Interaction) -> None:
    channel_id = guild_cfg(interaction.guild_id).pop("channel_id", None)
    save_settings()
    lang = guild_lang(interaction.guild_id)
    msg = t(lang, "d_channel_unset", ch=channel_id) if channel_id else t(lang, "d_channel_none")
    await interaction.response.send_message(msg, ephemeral=True)


@tree.command(name="setrole", description="Role yang di-mention saat harga murah (kosongkan untuk mematikan)")
@app_commands.describe(role="Role yang di-mention")
@app_commands.guild_only()
@app_commands.default_permissions(manage_guild=True)
async def setrole(interaction: discord.Interaction, role: discord.Role | None = None) -> None:
    cfg = guild_cfg(interaction.guild_id)
    if role:
        cfg["role_id"] = role.id
    else:
        cfg.pop("role_id", None)
    save_settings()
    lang = guild_lang(interaction.guild_id)
    msg = t(lang, "d_role_set", role=role.mention) if role else t(lang, "d_role_off")
    await interaction.response.send_message(msg, allowed_mentions=discord.AllowedMentions.none(),
                                            ephemeral=True)


@tree.command(name="bahasa", description="Ubah bahasa bot di server ini")
@app_commands.describe(bahasa="Bahasa")
@app_commands.choices(bahasa=[app_commands.Choice(name=LANG_NAMES[code], value=code)
                              for code in LANGS])
@app_commands.guild_only()
@app_commands.default_permissions(manage_guild=True)
async def bahasa(interaction: discord.Interaction, bahasa: app_commands.Choice[str]) -> None:
    guild_cfg(interaction.guild_id)["lang"] = bahasa.value
    save_settings()
    await interaction.response.send_message(t(bahasa.value, "lang_set"), ephemeral=True)


@tree.command(name="status", description="Lihat pengaturan server ini dan pengecekan terakhir")
@app_commands.guild_only()
async def status(interaction: discord.Interaction) -> None:
    lang = guild_lang(interaction.guild_id)
    cfg = settings["guilds"].get(str(interaction.guild_id), {})
    fuel_lim, co2_lim = guild_limits(interaction.guild_id)
    last = (f"<t:{int(last_checked.timestamp())}:R> (fuel {fmt(last_prices.fuel, lang)}, "
            f"CO2 {fmt(last_prices.co2, lang)})") if last_checked else t(lang, "never")
    nxt = price_check.next_iteration
    await interaction.response.send_message(
        t(lang, "d_status",
          ch=f"<#{cfg['channel_id']}>" if cfg.get("channel_id") else t(lang, "d_no_channel"),
          role=f"<@&{cfg['role_id']}>" if cfg.get("role_id") else t(lang, "d_no_role"),
          language=LANG_NAMES[lang], fuel=fuel_lim, co2=co2_lim, last=last,
          next=f"<t:{int(nxt.timestamp())}:R>" if nxt else "-"),
        allowed_mentions=discord.AllowedMentions.none(), ephemeral=True,
    )


@tree.command(name="ping", description="Cek status bot")
async def ping(interaction: discord.Interaction) -> None:
    lang = guild_lang(interaction.guild_id)
    last = f"<t:{int(last_checked.timestamp())}:R>" if last_checked else t(lang, "never")
    nxt = price_check.next_iteration
    await interaction.response.send_message(html_to_md(t(
        lang, "ping", ms=round(client.latency * 1000), uptime=uptime_text(lang),
        last=last,
        next=f"<t:{int(nxt.timestamp())}:R>" if nxt else "-")), ephemeral=True)


# ---------- Command Telegram ----------

async def handle_telegram(chat_id: str, cmd: str, args: list[str], is_admin: bool,
                          language_code: str | None = None) -> str:
    lang = chat_lang(chat_id, language_code)
    help_text = t(lang, "t_help")

    if cmd in ("start", "subscribe"):
        if not is_admin:
            return help_text if cmd == "start" else t(lang, "t_admin_only")
        if chat_id in subscribers:
            already = t(lang, "t_already")
            return f"{already}\n\n{help_text}" if cmd == "start" else already
        subscribers[chat_id] = {}
        save_subscribers()
        if chat_id not in tg_langs:
            # Simpan bahasa terdeteksi supaya alert memakai bahasa yang sama
            tg_langs[chat_id] = lang
            save_json(TG_LANG_FILE, tg_langs)
        log.info("Pelanggan Telegram baru: %s (total %d)", chat_id, len(subscribers))
        fuel_lim, co2_lim = sub_limits(chat_id)
        return f"{t(lang, 't_subscribed', fuel=fuel_lim, co2=co2_lim)}\n\n{help_text}"

    if cmd == "unsubscribe":
        if not is_admin:
            return t(lang, "t_admin_only")
        if subscribers.pop(chat_id, None) is None:
            return t(lang, "t_not_sub")
        save_subscribers()
        return t(lang, "t_unsubscribed")

    if cmd == "help":
        return help_text

    if cmd == "language":
        if not is_admin:
            return t(lang, "t_admin_only")
        new = parse_lang(args[0]) if args else None
        if not new:
            return t(lang, "t_lang_usage")
        tg_langs[chat_id] = new
        save_json(TG_LANG_FILE, tg_langs)
        return t(new, "lang_set")

    if cmd == "harga":
        prices = await cached_prices()
        fuel_lim, co2_lim = sub_limits(chat_id)
        return telegram_alert.format_alert(prices.fuel, prices.co2, fuel_lim, co2_lim,
                                           price_window(), lang, title_key="current_title")

    if cmd == "setbatas":
        if not is_admin:
            return t(lang, "t_admin_only")
        if chat_id not in subscribers:
            return t(lang, "t_sub_first")
        if len(args) != 2 or args[0].lower() not in ("fuel", "co2") or not args[1].isdigit():
            return t(lang, "t_limit_format")
        jenis, nilai = args[0].lower(), int(args[1])
        if not 1 <= nilai <= 10000:
            return t(lang, "t_range")
        subscribers[chat_id][f"{jenis}_threshold"] = nilai
        save_subscribers()
        return t(lang, "t_limit_set", kind="Fuel" if jenis == "fuel" else "CO2", value=nilai)

    if cmd == "status":
        fuel_lim, co2_lim = sub_limits(chat_id)
        last = (f"{telegram_alert.fmt_time(last_checked)} (fuel {fmt(last_prices.fuel, lang)}, "
                f"CO2 {fmt(last_prices.co2, lang)})") if last_checked else t(lang, "never")
        nxt = price_check.next_iteration
        return t(lang, "t_status",
                 sub=t(lang, "t_sub_yes" if chat_id in subscribers else "t_sub_no"),
                 language=LANG_NAMES[lang], fuel=fuel_lim, co2=co2_lim, last=last,
                 next=telegram_alert.fmt_time(nxt) if nxt else "-")

    if cmd == "ping":
        ms = await telegram_alert.latency_ms()
        nxt = price_check.next_iteration
        return t(lang, "ping", ms=ms if ms is not None else "?", uptime=uptime_text(lang),
                 last=telegram_alert.fmt_time(last_checked) if last_checked else t(lang, "never"),
                 next=telegram_alert.fmt_time(nxt) if nxt else "-")

    return t(lang, "t_unknown")


# ---------- Startup ----------

@client.event
async def setup_hook() -> None:
    await am4.start()
    try:
        await am4.ensure_logged_in()
    except LoginRequired as exc:
        # Bot tetap online; login dicoba lagi setiap kali harga dicek
        log.error("%s", exc)
    await tree.set_translator(BotTranslator())
    guild_id = env_int("GUILD_ID")
    if guild_id:
        # Sinkron ke satu server: command langsung muncul
        guild = discord.Object(id=guild_id)
        tree.copy_global_to(guild=guild)
        await tree.sync(guild=guild)
    else:
        await tree.sync()
    price_check.start()
    if telegram_alert.enabled():
        # Simpan referensi task supaya tidak dibersihkan garbage collector
        client.telegram_task = asyncio.create_task(telegram_alert.poll(handle_telegram))


startup_checked = False


async def migrate_legacy_channel() -> None:
    """Pindahkan CHANNEL_ID/ALERT_ROLE_ID lama ke pengaturan server pemilik channel."""
    channel_id = settings.get("legacy_channel_id")
    if not channel_id:
        return
    try:
        channel = client.get_channel(channel_id) or await client.fetch_channel(channel_id)
    except Exception as exc:  # noqa: BLE001
        log.warning("CHANNEL_ID %s di .env tidak bisa dibuka (%s); diabaikan.", channel_id, exc)
        settings["legacy_channel_id"] = None
        save_settings()
        return
    guild_id = getattr(getattr(channel, "guild", None), "id", None)
    if guild_id:
        cfg = guild_cfg(guild_id)
        cfg.setdefault("channel_id", channel_id)
        if settings.get("legacy_role_id"):
            cfg.setdefault("role_id", settings["legacy_role_id"])
        log.info("CHANNEL_ID dari .env dipindah ke pengaturan server %s.", channel.guild.name)
    settings["legacy_channel_id"] = None
    settings["legacy_role_id"] = None
    save_settings()


@client.event
async def on_ready() -> None:
    global startup_checked
    log.info("Bot online sebagai %s (%d server)", client.user, len(client.guilds))
    await migrate_legacy_channel()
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
