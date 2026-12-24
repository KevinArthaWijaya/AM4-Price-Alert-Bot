"""Teks bot dalam Bahasa Indonesia (id) dan English (en)."""

from __future__ import annotations

import os

LANGS = ("id", "en")
LANG_NAMES = {"id": "Bahasa Indonesia", "en": "English"}


def default_lang() -> str:
    lang = os.getenv("LANGUAGE", "id").strip().lower()
    return lang if lang in LANGS else "id"


def from_locale(locale: str | None) -> str | None:
    """'id', 'en-US', 'en_GB' -> 'id' / 'en'; lainnya -> None."""
    if not locale:
        return None
    code = str(locale).lower()
    if code.startswith("id"):
        return "id"
    if code.startswith("en"):
        return "en"
    return None


def parse_lang(text: str) -> str | None:
    """Terima 'id', 'indonesia', 'en', 'english', 'inggris'."""
    text = text.strip().lower()
    if text in ("id", "ind", "indo", "indonesia", "bahasa", "indonesian"):
        return "id"
    if text in ("en", "eng", "english", "inggris"):
        return "en"
    return None


S: dict[str, dict[str, str]] = {
    # ---- umum / harga ----
    "unreadable": {"id": "tidak terbaca", "en": "unavailable"},
    "limit": {"id": "Batas", "en": "Limit"},
    "alert_title": {"id": "💸 AM4 Price Alert", "en": "💸 AM4 Price Alert"},
    "current_title": {"id": "📊 Harga AM4 saat ini", "en": "📊 Current AM4 prices"},
    "cheap": {"id": "Harga murah!", "en": "Low prices!"},
    "price_change": {"id": "🕒 Price change", "en": "🕒 Price change"},
    "starts": {"id": "Mulai", "en": "Started"},
    "next": {"id": "Berikutnya", "en": "Next"},
    "minutes_left": {"id": "± {m} menit lagi", "en": "in ~{m} min"},
    "footer": {"id": "Harga berganti setiap 30 menit", "en": "Prices change every 30 minutes"},
    "fetch_failed": {"id": "❌ Gagal mengambil harga: {err}", "en": "❌ Failed to fetch prices: {err}"},
    "never": {"id": "belum pernah", "en": "never"},
    "lang_set": {"id": "✅ Bahasa diatur ke Bahasa Indonesia.", "en": "✅ Language set to English."},

    # ---- ping ----
    "ping": {
        "id": "🏓 <b>Pong!</b> Bot online.\n\n<b>Latency:</b> {ms} ms\n<b>Uptime:</b> {uptime}\n"
              "<b>Cek terakhir:</b> {last}\n<b>Cek berikutnya:</b> {next}",
        "en": "🏓 <b>Pong!</b> Bot is online.\n\n<b>Latency:</b> {ms} ms\n<b>Uptime:</b> {uptime}\n"
              "<b>Last check:</b> {last}\n<b>Next check:</b> {next}",
    },
    "uptime": {"id": "{h} jam {m} menit", "en": "{h}h {m}m"},

    # ---- Discord ----
    "d_limit_set": {"id": "✅ Batas {kind} di server ini diatur ke **${value:,}**.",
                    "en": "✅ {kind} limit for this server set to **${value:,}**."},
    "d_channel_set": {"id": "✅ Alert akan dikirim ke <#{ch}>.\n"
                            "Pakai `/unsetchannel` untuk mematikan alert di server ini.",
                      "en": "✅ Alerts will be sent to <#{ch}>.\n"
                            "Use `/unsetchannel` to turn off alerts in this server."},
    "d_channel_unset": {"id": "🔕 Alert di <#{ch}> dimatikan.\n"
                              "Pakai `/setchannel` di channel mana pun untuk menyalakannya lagi.",
                        "en": "🔕 Alerts in <#{ch}> turned off.\n"
                              "Use `/setchannel` in any channel to turn them back on."},
    "d_channel_none": {"id": "Alert memang belum diatur di server ini.",
                       "en": "Alerts are not set up in this server."},
    "d_role_set": {"id": "✅ Role {role} akan di-mention.", "en": "✅ {role} will be mentioned."},
    "d_role_off": {"id": "✅ Mention role dimatikan.", "en": "✅ Role mention turned off."},
    "d_status": {
        "id": "**Channel:** {ch}\n**Role:** {role}\n**Bahasa:** {language}\n"
              "**Batas:** fuel ${fuel:,} · CO2 ${co2:,}\n"
              "**Cek terakhir:** {last}\n**Cek berikutnya:** {next}",
        "en": "**Channel:** {ch}\n**Role:** {role}\n**Language:** {language}\n"
              "**Limits:** fuel ${fuel:,} · CO2 ${co2:,}\n"
              "**Last check:** {last}\n**Next check:** {next}",
    },
    "d_no_channel": {"id": "belum diatur (pakai /setchannel)", "en": "not set (use /setchannel)"},
    "d_no_role": {"id": "tidak ada", "en": "none"},
    "d_only_in": {"id": "🚫 Bot ini hanya bisa dipakai di <#{ch}>.",
                  "en": "🚫 This bot can only be used in <#{ch}>."},

    # ---- Telegram ----
    "t_help": {
        "id": "🤖 <b>AM4 Price Alert</b>\n"
              "Alert saat harga fuel & CO2 di Airline Manager 4 sedang murah.\n\n"
              "/subscribe — terima alert di chat ini\n"
              "/unsubscribe — berhenti menerima alert\n"
              "/harga — harga fuel dan CO2 saat ini\n"
              "/setbatas fuel 1500 — atur batas fuel kamu\n"
              "/setbatas co2 150 — atur batas CO2 kamu\n"
              "/status — pengaturan chat ini\n"
              "/ping — cek status bot\n"
              "/language en — switch to English\n\n"
              "<i>Di grup, subscribe/unsubscribe/setbatas/language hanya untuk admin grup.</i>",
        "en": "🤖 <b>AM4 Price Alert</b>\n"
              "Alerts when fuel & CO2 prices in Airline Manager 4 are low.\n\n"
              "/subscribe — get alerts in this chat\n"
              "/unsubscribe — stop getting alerts\n"
              "/price — current fuel and CO2 prices\n"
              "/setlimit fuel 1500 — set your fuel limit\n"
              "/setlimit co2 150 — set your CO2 limit\n"
              "/status — settings for this chat\n"
              "/ping — check bot status\n"
              "/language id — ganti ke Bahasa Indonesia\n\n"
              "<i>In groups, subscribe/unsubscribe/setlimit/language are for group admins only.</i>",
    },
    "t_admin_only": {"id": "⛔ Di grup, command ini hanya untuk admin grup.",
                     "en": "⛔ In groups, this command is for group admins only."},
    "t_already": {"id": "✅ Chat ini sudah berlangganan alert.",
                  "en": "✅ This chat is already subscribed."},
    "t_subscribed": {"id": "🔔 <b>Berlangganan!</b> Alert dikirim saat fuel ≤ ${fuel:,} "
                           "atau CO2 ≤ ${co2:,}.\nUbah dengan /setbatas.",
                     "en": "🔔 <b>Subscribed!</b> You'll get alerts when fuel ≤ ${fuel:,} "
                           "or CO2 ≤ ${co2:,}.\nChange with /setlimit."},
    "t_unsubscribed": {"id": "🔕 Berhenti berlangganan. Ketik /subscribe untuk berlangganan lagi.",
                       "en": "🔕 Unsubscribed. Send /subscribe to subscribe again."},
    "t_not_sub": {"id": "Chat ini memang tidak berlangganan.",
                  "en": "This chat is not subscribed."},
    "t_sub_first": {"id": "Ketik /subscribe dulu untuk berlangganan alert.",
                    "en": "Send /subscribe first to get alerts."},
    "t_limit_format": {"id": "Format: <code>/setbatas fuel 1500</code> atau <code>/setbatas co2 150</code>",
                       "en": "Usage: <code>/setlimit fuel 1500</code> or <code>/setlimit co2 150</code>"},
    "t_range": {"id": "Nilai harus antara 1 dan 10000.", "en": "Value must be between 1 and 10000."},
    "t_limit_set": {"id": "✅ Batas {kind} kamu diatur ke <b>${value:,}</b>.",
                    "en": "✅ Your {kind} limit is set to <b>${value:,}</b>."},
    "t_status": {
        "id": "⚙️ <b>Status chat ini</b>\n\n<b>Langganan:</b> {sub}\n<b>Bahasa:</b> {language}\n"
              "<b>Batas:</b> fuel ${fuel:,} · CO2 ${co2:,}\n"
              "<b>Cek terakhir:</b> {last}\n<b>Cek berikutnya:</b> {next}",
        "en": "⚙️ <b>Chat status</b>\n\n<b>Subscription:</b> {sub}\n<b>Language:</b> {language}\n"
              "<b>Limits:</b> fuel ${fuel:,} · CO2 ${co2:,}\n"
              "<b>Last check:</b> {last}\n<b>Next check:</b> {next}",
    },
    "t_sub_yes": {"id": "✅ berlangganan", "en": "✅ subscribed"},
    "t_sub_no": {"id": "❌ tidak berlangganan", "en": "❌ not subscribed"},
    "t_lang_usage": {"id": "Pilih bahasa: <code>/language id</code> atau <code>/language en</code>",
                     "en": "Choose a language: <code>/language id</code> or <code>/language en</code>"},
    "t_unknown": {"id": "Command tidak dikenal. Ketik /help untuk daftar command.",
                  "en": "Unknown command. Send /help for the command list."},
}


def t(lang: str, key: str, **kw) -> str:
    entry = S[key]
    text = entry.get(lang) or entry["id"]
    return text.format(**kw) if kw else text


# ---- Terjemahan nama & deskripsi slash command Discord (untuk klien berbahasa Inggris) ----
DISCORD_EN = {
    # nama command / parameter
    "harga": "price",
    "setbatas": "setlimit",
    "bahasa": "language",
    "jenis": "type",
    "nilai": "value",
    # deskripsi
    "Tampilkan harga fuel dan CO2 AM4 saat ini": "Show current AM4 fuel and CO2 prices",
    "Atur batas harga alert untuk server ini": "Set the alert price limit for this server",
    "Fuel atau CO2": "Fuel or CO2",
    "Alert dikirim jika harga <= nilai ini": "Alert is sent when price <= this value",
    "Kirim alert harga ke channel ini": "Send price alerts to this channel",
    "Matikan alert harga di server ini": "Turn off price alerts in this server",
    "Role yang di-mention saat harga murah (kosongkan untuk mematikan)":
        "Role to mention on low prices (leave empty to turn off)",
    "Role yang di-mention": "Role to mention",
    "Lihat pengaturan server ini dan pengecekan terakhir": "Show this server's settings and last check",
    "Ubah bahasa bot di server ini": "Change the bot language for this server",
    "Cek status bot": "Check bot status",
    "Bahasa": "Language",
}
