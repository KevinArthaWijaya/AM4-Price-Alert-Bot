# AM4 Price Alert

Bot Discord yang memberi alert saat harga **fuel** atau **CO2** di Airline Manager 4
turun di bawah batas tertentu. Harga dicek 1 menit setelah setiap pergantian
harga (menit :00 dan :30).

## Instalasi

Butuh Python 3.10+.

```powershell
git clone https://github.com/KevinArthaWijaya/AM4-Price-Alert-Bot.git
cd AM4-Price-Alert-Bot
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
copy .env.example .env
```

## Setup

1. **Token bot**: Discord Developer Portal → aplikasi *AM4 Price Alert* → **Bot** →
   *Reset Token*, salin tokennya.
2. **Undang bot ke server**: menu **OAuth2 → URL Generator**, centang scope `bot` dan
   `applications.commands`, permission *Send Messages*, *Embed Links*,
   *Mention Everyone* (untuk mention role). Buka URL-nya.
3. **Isi `.env`** (salinan dari `.env.example`): minimal `DISCORD_TOKEN`.
   `GUILD_ID` disarankan supaya slash command langsung muncul.
4. **Login AM4 sekali**:
   ```powershell
   .\.venv\Scripts\python.exe login.py
   ```
   Jendela browser terbuka, login (centang *Remember me*). Skrip mencetak harga
   fuel dan CO2 untuk memastikan semuanya bekerja.
5. **Jalankan bot**:
   ```powershell
   .\.venv\Scripts\python.exe bot.py
   ```
6. Di Discord, ketik `/setchannel` di channel tujuan alert.

## Telegram (opsional)

Alert juga bisa dikirim ke Telegram. Bot Telegram bersifat **publik**: siapa pun
bisa berlangganan sendiri tanpa perlu didaftarkan pemilik bot.

1. Di Telegram, chat **@BotFather** → `/newbot` → ikuti langkahnya, salin token.
2. Isi `TELEGRAM_BOT_TOKEN` di `.env`, lalu jalankan `bot.py`.
3. Buka bot Anda di Telegram dan ketik `/start`: chat langsung berlangganan.
   Bagikan link bot (`t.me/NamaBotAnda`) supaya orang lain bisa ikut.

| Command Telegram | Fungsi |
|---|---|
| `/start`, `/subscribe` | Berlangganan alert di chat ini |
| `/unsubscribe` | Berhenti berlangganan |
| `/harga` (`/price`) | Harga fuel dan CO2 saat ini |
| `/setbatas fuel 1500` (`/setlimit`) | Batas fuel **pribadi** untuk chat ini |
| `/setbatas co2 150` (`/setlimit`) | Batas CO2 **pribadi** untuk chat ini |
| `/status` | Langganan, bahasa, batas, waktu cek berikutnya |
| `/ping` | Cek status bot (latency, uptime, login AM4) |
| `/language id` / `/language en` | Ganti bahasa chat ini |

- Setiap pelanggan punya batas harga sendiri (default: `FUEL_THRESHOLD`/`CO2_THRESHOLD`).
- Di grup, hanya admin grup yang bisa subscribe/unsubscribe/setbatas.
- `/harga` memakai harga yang sudah diambil di periode 30 menit yang sama, jadi
  akun AM4 tidak dibuka setiap kali ada yang bertanya.
- Pengguna yang memblokir bot otomatis dihapus dari daftar.
- Daftar pelanggan disimpan di `telegram_subscribers.json`.
- `TELEGRAM_CHAT_ID` (opsional) = chat yang otomatis berlangganan.
- `telegram_setup.py` bisa dipakai untuk mengetes token dan mencari ID chat.

## Slash command

| Command | Fungsi |
|---|---|
| `/harga` | Harga fuel dan CO2 saat ini |
| `/setchannel` | Kirim alert ke channel ini (admin) |
| `/unsetchannel` | Matikan alert di server ini (admin) |
| `/setbatas` | Atur batas harga fuel/CO2 server ini (admin) |
| `/setrole` | Role yang di-mention saat harga murah (admin) |
| `/status` | Pengaturan server ini dan waktu cek terakhir/berikutnya |
| `/bahasa` | Ganti bahasa bot di server ini: Indonesia / English (admin) |
| `/ping` | Cek status bot (latency, uptime, login AM4) |

Setiap server Discord punya pengaturan sendiri (channel, role, batas, bahasa), jadi
bot aman diundang ke banyak server. Command admin hanya bisa dipakai member dengan
izin *Manage Server*.

## Bahasa / Language

Bot mendukung **Bahasa Indonesia** dan **English**.

- Bahasa default diatur lewat `LANGUAGE=id` atau `LANGUAGE=en` di `.env`.
- **Discord:** per server lewat `/bahasa`. Jika belum diatur, mengikuti bahasa
  server di Discord. Pengguna Discord berbahasa Inggris melihat nama command dalam
  bahasa Inggris (mis. `/price`, `/setlimit`, `/language`).
- **Telegram:** per chat lewat `/language`. Jika belum diatur, mengikuti bahasa
  aplikasi Telegram pengguna.

## Catatan

- Bot harus terus berjalan (komputer menyala) agar alert terkirim.
- Jika sesi AM4 kedaluwarsa dan login otomatis gagal (misalnya captcha), jalankan
  `login.py` lagi.
- Jangan bagikan `.env` dan folder `browser-profile/`: isinya token dan sesi login Anda.
