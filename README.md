# AM4 Price Alert

**[English](#english) · [Bahasa Indonesia](#bahasa-indonesia)**

---

## English

A Discord + Telegram bot that alerts you when **fuel** or **CO2** prices in Airline Manager 4 drop to or below your limit. Prices are checked 1 minute after every price change (minute :00 and :30).

### Installation

Requires Python 3.10+.

```powershell
git clone https://github.com/KevinArthaWijaya/AM4-Price-Alert-Bot.git
cd AM4-Price-Alert-Bot
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
copy .env.example .env
```

### Setup

1. **Bot token**: Discord Developer Portal → your application → **Bot** → *Reset Token*, copy the token.
2. **Invite the bot**: **OAuth2 → URL Generator**, tick the `bot` and `applications.commands` scopes and the *Send Messages*, *Embed Links* and *Mention Everyone* (for role mentions) permissions. Open the URL.
3. **Fill in `.env`** (copied from `.env.example`): at least `DISCORD_TOKEN`. `GUILD_ID` is recommended so slash commands appear right away.
4. **Log in to AM4 once**:
   ```powershell
   .\.venv\Scripts\python.exe login.py
   ```
   A browser window opens; log in (tick *Remember me*). The script prints the fuel and CO2 prices to confirm everything works.
5. **Run the bot**:
   ```powershell
   .\.venv\Scripts\python.exe bot.py
   ```
6. In Discord, type `/setchannel` in the channel that should receive alerts.

### Discord slash commands

| Command | What it does |
|---|---|
| `/price` (`/harga`) | Current fuel and CO2 prices |
| `/setchannel` | Send alerts to this channel (admin) |
| `/unsetchannel` | Turn off alerts in this server (admin) |
| `/setlimit` (`/setbatas`) | Set this server's fuel/CO2 limit (admin) |
| `/setrole` | Role mentioned when prices are low (admin) |
| `/status` | This server's settings and last/next check |
| `/language` (`/bahasa`) | Bot language for this server: Indonesian / English (admin) |
| `/ping` | Bot status (latency, uptime, last/next check) |

- Replies to commands are private (*Only you can see this*). Automatic price alerts are still posted publicly in the alert channel.
- Once a server has an alert channel (`/setchannel`), commands only work in that channel. Admins can still use `/setchannel` and `/unsetchannel` anywhere to move or remove it.
- Each Discord server has its own settings (channel, role, limits, language), so the bot is safe to invite to many servers. Admin commands require the *Manage Server* permission.

### Telegram (optional)

Alerts can also go to Telegram. The Telegram bot is **public**: anyone can subscribe without the owner adding them.

1. In Telegram, message **@BotFather** → `/newbot` → follow the steps and copy the token.
2. Set `TELEGRAM_BOT_TOKEN` in `.env`, then run `bot.py`.
3. Open your bot in Telegram and send `/start`; the chat is subscribed. Share the bot link (`t.me/YourBotName`) so others can join.

| Telegram command | What it does |
|---|---|
| `/start`, `/subscribe` | Subscribe this chat to alerts |
| `/unsubscribe` | Stop alerts |
| `/price` (`/harga`) | Current fuel and CO2 prices |
| `/setlimit fuel 1500` (`/setbatas`) | **Personal** fuel limit for this chat |
| `/setlimit co2 150` (`/setbatas`) | **Personal** CO2 limit for this chat |
| `/status` | Subscription, language, limits, next check |
| `/ping` | Bot status |
| `/language id` / `/language en` | Change this chat's language |

- Every subscriber has their own limits (default: `FUEL_THRESHOLD`/`CO2_THRESHOLD`).
- In groups, only group admins can subscribe/unsubscribe/set limits.
- `/price` reuses the price already fetched in the same 30-minute period, so the AM4 account is not opened every time someone asks.
- Users who block the bot are removed automatically. Subscribers are stored in `telegram_subscribers.json`.
- `TELEGRAM_CHAT_ID` (optional) = a chat that is always subscribed. `telegram_setup.py` tests the token and finds chat IDs.

### Language

The bot supports **Bahasa Indonesia** and **English**.

- The default language is set with `LANGUAGE=id` or `LANGUAGE=en` in `.env`.
- **Discord:** per server with `/language`. If not set, it follows the server's Discord language. English Discord clients see English command names (`/price`, `/setlimit`, `/language`).
- **Telegram:** per chat with `/language`. If not set, it follows the user's Telegram app language.

### Notes

- The bot must keep running (computer on) for alerts to be sent.
- If the AM4 session expires and automatic login fails (e.g. captcha), run `login.py` again.
- Never share `.env` or the `browser-profile/` folder: they contain your tokens and login session.

---

## Bahasa Indonesia

Bot Discord + Telegram yang memberi alert saat harga **fuel** atau **CO2** di Airline Manager 4 turun sampai atau di bawah batas Anda. Harga dicek 1 menit setelah setiap pergantian harga (menit :00 dan :30).

### Instalasi

Butuh Python 3.10+.

```powershell
git clone https://github.com/KevinArthaWijaya/AM4-Price-Alert-Bot.git
cd AM4-Price-Alert-Bot
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
copy .env.example .env
```

### Setup

1. **Token bot**: Discord Developer Portal → aplikasi Anda → **Bot** → *Reset Token*, salin tokennya.
2. **Undang bot ke server**: menu **OAuth2 → URL Generator**, centang scope `bot` dan `applications.commands`, serta permission *Send Messages*, *Embed Links*, dan *Mention Everyone* (untuk mention role). Buka URL-nya.
3. **Isi `.env`** (salinan dari `.env.example`): minimal `DISCORD_TOKEN`. `GUILD_ID` disarankan supaya slash command langsung muncul.
4. **Login AM4 sekali**:
   ```powershell
   .\.venv\Scripts\python.exe login.py
   ```
   Jendela browser terbuka, lalu login (centang *Remember me*). Skrip mencetak harga fuel dan CO2 untuk memastikan semuanya bekerja.
5. **Jalankan bot**:
   ```powershell
   .\.venv\Scripts\python.exe bot.py
   ```
6. Di Discord, ketik `/setchannel` di channel tujuan alert.

### Slash command Discord

| Command | Fungsi |
|---|---|
| `/harga` (`/price`) | Harga fuel dan CO2 saat ini |
| `/setchannel` | Kirim alert ke channel ini (admin) |
| `/unsetchannel` | Matikan alert di server ini (admin) |
| `/setbatas` (`/setlimit`) | Atur batas harga fuel/CO2 server ini (admin) |
| `/setrole` | Role yang di-mention saat harga murah (admin) |
| `/status` | Pengaturan server ini dan waktu cek terakhir/berikutnya |
| `/bahasa` (`/language`) | Bahasa bot di server ini: Indonesia / English (admin) |
| `/ping` | Status bot (latency, uptime, cek terakhir/berikutnya) |

- Balasan command bersifat pribadi (*Only you can see this*). Alert harga otomatis tetap dikirim terbuka di channel alert.
- Setelah server punya channel alert (`/setchannel`), command hanya bisa dipakai di channel itu. Admin tetap bisa memakai `/setchannel` dan `/unsetchannel` di mana saja untuk memindah atau menghapusnya.
- Setiap server Discord punya pengaturan sendiri (channel, role, batas, bahasa), jadi bot aman diundang ke banyak server. Command admin hanya bisa dipakai member dengan izin *Manage Server*.

### Telegram (opsional)

Alert juga bisa dikirim ke Telegram. Bot Telegram bersifat **publik**: siapa pun bisa berlangganan sendiri tanpa perlu didaftarkan pemilik bot.

1. Di Telegram, chat **@BotFather** → `/newbot` → ikuti langkahnya, salin token.
2. Isi `TELEGRAM_BOT_TOKEN` di `.env`, lalu jalankan `bot.py`.
3. Buka bot Anda di Telegram dan ketik `/start`: chat langsung berlangganan. Bagikan link bot (`t.me/NamaBotAnda`) supaya orang lain bisa ikut.

| Command Telegram | Fungsi |
|---|---|
| `/start`, `/subscribe` | Berlangganan alert di chat ini |
| `/unsubscribe` | Berhenti berlangganan |
| `/harga` (`/price`) | Harga fuel dan CO2 saat ini |
| `/setbatas fuel 1500` (`/setlimit`) | Batas fuel **pribadi** untuk chat ini |
| `/setbatas co2 150` (`/setlimit`) | Batas CO2 **pribadi** untuk chat ini |
| `/status` | Langganan, bahasa, batas, waktu cek berikutnya |
| `/ping` | Status bot |
| `/language id` / `/language en` | Ganti bahasa chat ini |

- Setiap pelanggan punya batas harga sendiri (default: `FUEL_THRESHOLD`/`CO2_THRESHOLD`).
- Di grup, hanya admin grup yang bisa subscribe/unsubscribe/setbatas.
- `/harga` memakai harga yang sudah diambil di periode 30 menit yang sama, jadi akun AM4 tidak dibuka setiap kali ada yang bertanya.
- Pengguna yang memblokir bot otomatis dihapus. Daftar pelanggan disimpan di `telegram_subscribers.json`.
- `TELEGRAM_CHAT_ID` (opsional) = chat yang selalu berlangganan. `telegram_setup.py` bisa dipakai untuk mengetes token dan mencari ID chat.

### Bahasa

Bot mendukung **Bahasa Indonesia** dan **English**.

- Bahasa default diatur lewat `LANGUAGE=id` atau `LANGUAGE=en` di `.env`.
- **Discord:** per server lewat `/bahasa`. Jika belum diatur, mengikuti bahasa server di Discord. Pengguna Discord berbahasa Inggris melihat nama command dalam bahasa Inggris (`/price`, `/setlimit`, `/language`).
- **Telegram:** per chat lewat `/language`. Jika belum diatur, mengikuti bahasa aplikasi Telegram pengguna.

### Catatan

- Bot harus terus berjalan (komputer menyala) agar alert terkirim.
- Jika sesi AM4 kedaluwarsa dan login otomatis gagal (misalnya captcha), jalankan `login.py` lagi.
- Jangan bagikan `.env` dan folder `browser-profile/`: isinya token dan sesi login Anda.
