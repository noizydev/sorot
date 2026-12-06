"""Login Telegram dari dashboard, pengganti prompt OTP di terminal.

Streamlit menjalankan ulang skrip di setiap interaksi, jadi login dibagi dua langkah. Masing-masing membuka
koneksinya sendiri dengan file session sementara `<nama>.login.session`:

1. send_code(): minta kode OTP. Auth key tersimpan di session sementara, phone_code_hash dikembalikan.
2. sign_in(): masukkan kode (lalu sandi verifikasi dua langkah bila diminta) dengan session sementara yang
   sama. Setelah berhasil, file itu diganti nama menjadi `<nama>.session` yang dipakai collect.py.

Dengan begitu file session utama hanya ada bila login benar-benar berhasil. Login tidak join kanal dan tidak
mengirim pesan. Nomor HP, kode, sandi, dan API hash tidak pernah dicetak atau ditulis ke log.
"""
import asyncio
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values
from telethon import TelegramClient, errors

ROOT = Path(__file__).resolve().parents[1]
PHONE_RE = re.compile(r"^\+\d{8,15}$")


@dataclass(frozen=True)
class Credentials:
    api_id: int
    api_hash: str
    session: Path  # tanpa akhiran .session, sama seperti collect.py

    @property
    def session_file(self):
        return Path(f"{self.session}.session")

    @property
    def temp_session(self):
        return Path(f"{self.session}.login")

    @property
    def temp_files(self):
        base = f"{self.temp_session}.session"
        return [Path(base), Path(f"{base}-journal")]


def load_credentials():
    """(Credentials, None) bila .env lengkap, atau (None, pesan) bila belum."""
    path = ROOT / ".env"
    if not path.exists():
        return None, "File `.env` belum ada."
    env = dotenv_values(path)
    api_id = (env.get("TG_API_ID") or "").strip()
    api_hash = (env.get("TG_API_HASH") or "").strip()
    if not api_id or not api_hash:
        return None, "`TG_API_ID` dan `TG_API_HASH` di `.env` belum diisi."
    if not api_id.isdigit():
        return None, "`TG_API_ID` di `.env` harus berupa angka."
    session = (env.get("TG_SESSION") or "").strip() or "sorot"
    return Credentials(int(api_id), api_hash, ROOT / session), None


def logged_in(creds):
    return creds.session_file.exists()


def normalize_phone(raw):
    """'0812-3456 7890' -> '+6281234567890'. ValueError bila formatnya tidak dikenali."""
    s = re.sub(r"[\s\-().]", "", raw or "")
    if s.startswith("00"):
        s = "+" + s[2:]
    elif s.startswith("0"):
        s = "+62" + s[1:]
    elif s.startswith("62"):
        s = "+" + s
    if not PHONE_RE.match(s):
        raise ValueError("Nomor HP tidak dikenali. Tulis dengan kode negara, mis. +6281234567890, atau 081234567890.")
    return s


def mask_phone(phone):
    return phone[:3] + "*" * max(0, len(phone) - 6) + phone[-3:]


def _client(creds, factory):
    return factory(str(creds.temp_session), creds.api_id, creds.api_hash)


async def _send_code(creds, phone, factory):
    client = _client(creds, factory)
    await client.connect()
    try:
        sent = await client.send_code_request(phone)
        return sent.phone_code_hash
    finally:
        await client.disconnect()


async def _sign_in(creds, kwargs, factory):
    client = _client(creds, factory)
    await client.connect()
    try:
        await client.sign_in(**kwargs)
        return await client.is_user_authorized()
    finally:
        await client.disconnect()


def send_code(creds, phone, factory=TelegramClient):
    """Minta kode OTP untuk nomor ini. Kembalikan phone_code_hash untuk sign_in()."""
    if logged_in(creds):
        raise RuntimeError("Session Telegram sudah ada.")
    cancel(creds)  # mulai dari session sementara yang bersih
    return asyncio.run(_send_code(creds, phone, factory))


def sign_in(creds, phone, phone_code_hash, code=None, password=None, factory=TelegramClient):
    """Selesaikan login dan kembalikan True bila session utama sudah terbentuk.

    Melempar errors.SessionPasswordNeededError bila akun memakai verifikasi dua langkah: panggil lagi
    dengan password=... .
    """
    if logged_in(creds):
        raise RuntimeError("Session Telegram sudah ada.")
    if password is not None:
        kwargs = {"password": password}
    else:
        kwargs = {"phone": phone, "code": code, "phone_code_hash": phone_code_hash}
    ok = asyncio.run(_sign_in(creds, kwargs, factory))
    if ok:
        creds.temp_files[0].replace(creds.session_file)
        creds.temp_files[1].unlink(missing_ok=True)
    return ok


def cancel(creds):
    """Hapus session sementara (login dibatalkan atau diulang). Session utama tidak disentuh."""
    for path in creds.temp_files:
        path.unlink(missing_ok=True)


def explain(exc):
    """Pesan bahasa Indonesia untuk error login yang umum. Isi kredensial tidak pernah ikut ditampilkan."""
    if isinstance(exc, errors.FloodWaitError):
        return f"Terlalu sering mencoba. Tunggu {exc.seconds} detik lalu coba lagi."
    messages = [
        (errors.ApiIdInvalidError, "`TG_API_ID`/`TG_API_HASH` tidak dikenali Telegram. Periksa isi `.env`."),
        (errors.PhoneNumberInvalidError, "Nomor HP tidak valid menurut Telegram."),
        (errors.PhoneNumberBannedError, "Nomor ini diblokir oleh Telegram."),
        (errors.PhoneNumberFloodError, "Terlalu banyak permintaan kode untuk nomor ini. Coba lagi nanti."),
        (errors.PhoneNumberUnoccupiedError, "Nomor ini belum terdaftar di Telegram. Daftar dulu lewat aplikasi Telegram."),
        (errors.PhoneCodeInvalidError, "Kode OTP salah. Periksa lagi lalu masukkan ulang."),
        (errors.PhoneCodeExpiredError, "Kode OTP kedaluwarsa. Klik **Ulangi dari awal** untuk meminta kode baru."),
        (errors.PasswordHashInvalidError, "Sandi verifikasi dua langkah salah."),
        (RuntimeError, "Session Telegram sudah ada. Muat ulang halaman."),
        ((ConnectionError, OSError, asyncio.TimeoutError), "Tidak bisa terhubung ke Telegram. Periksa koneksi internet."),
    ]
    for cls, text in messages:
        if isinstance(exc, cls):
            return text
    return f"Login gagal ({type(exc).__name__})."
