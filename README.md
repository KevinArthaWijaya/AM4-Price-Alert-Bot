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

## Slash command

| Command | Fungsi |
|---|---|
| `/harga` | Harga fuel dan CO2 saat ini |
| `/setbatas` | Atur batas harga fuel/CO2 (admin) |
| `/setchannel` | Kirim alert ke channel ini (admin) |
| `/setrole` | Role yang di-mention saat harga murah (admin) |
| `/status` | Pengaturan dan waktu cek terakhir/berikutnya |

## Catatan

- Bot harus terus berjalan (komputer menyala) agar alert terkirim.
- Jika sesi AM4 kedaluwarsa dan login otomatis gagal (misalnya captcha), jalankan
  `login.py` lagi.
- Jangan bagikan `.env` dan folder `browser-profile/`: isinya token dan sesi login Anda.
