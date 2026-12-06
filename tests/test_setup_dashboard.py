"""Setup dari dashboard: login Telegram dua langkah dan unggah PDF KSEI. Tanpa jaringan dan tanpa akun asli."""
import io
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pikepdf
import pytest
from telethon import errors

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from test_dashboard import app, errors as page_errors  # noqa: E402,F401  (fixture app + pembantu)
from test_pipeline import env  # noqa: E402,F401

from dashboard import ksei_upload as ku  # noqa: E402
from dashboard import telegram_login as tg  # noqa: E402

PIPELINE = "dashboard/pages/pipeline.py"


# ---------- login Telegram ----------

class FakeClient:
    """Tiruan TelegramClient. Status login disimpan di file session, seperti auth key di SQLiteSession,
    sehingga klien baru dengan session yang sama melihat status yang sama."""
    need_password = True

    def __init__(self, session, api_id, api_hash):
        self.path = Path(f"{session}.session")

    async def connect(self):
        if not self.path.exists():
            self.path.write_text("baru")

    async def disconnect(self):
        pass

    async def send_code_request(self, phone):
        return SimpleNamespace(phone_code_hash=f"hash-{phone}")

    async def sign_in(self, phone=None, code=None, phone_code_hash=None, password=None):
        if password is not None:
            if self.path.read_text() != "perlu_sandi":
                raise ValueError("sandi tanpa langkah kode")
            if password != "rahasia":
                raise errors.PasswordHashInvalidError(request=None)
            self.path.write_text("masuk")
            return
        assert phone_code_hash == f"hash-{phone}"
        if code != "12345":
            raise errors.PhoneCodeInvalidError(request=None)
        if self.need_password:
            self.path.write_text("perlu_sandi")
            raise errors.SessionPasswordNeededError(request=None)
        self.path.write_text("masuk")

    async def is_user_authorized(self):
        return self.path.read_text() == "masuk"


@pytest.fixture
def creds(tmp_path):
    return tg.Credentials(12345, "hash", tmp_path / "sorot")


@pytest.mark.parametrize("raw, expected", [
    ("0812-3456 7890", "+6281234567890"),
    ("6281234567890", "+6281234567890"),
    ("+62 812 3456 7890", "+6281234567890"),
    ("006281234567890", "+6281234567890"),
])
def test_normalize_phone(raw, expected):
    assert tg.normalize_phone(raw) == expected


@pytest.mark.parametrize("raw", ["", "12345", "81234567890", "+62abc"])
def test_normalize_phone_rejects(raw):
    with pytest.raises(ValueError):
        tg.normalize_phone(raw)


def test_load_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr(tg, "ROOT", tmp_path)
    assert tg.load_credentials()[0] is None
    (tmp_path / ".env").write_text("TG_API_ID=\nTG_API_HASH=\n")
    assert "belum diisi" in tg.load_credentials()[1]
    (tmp_path / ".env").write_text("TG_API_ID=abc\nTG_API_HASH=x\n")
    assert "angka" in tg.load_credentials()[1]
    (tmp_path / ".env").write_text("TG_API_ID=123\nTG_API_HASH=x\nTG_SESSION=\n")
    c, problem = tg.load_credentials()
    assert problem is None and c.api_id == 123 and c.session_file == tmp_path / "sorot.session"


def test_login_with_two_step_verification(creds, monkeypatch):
    monkeypatch.setattr(FakeClient, "need_password", True)
    code_hash = tg.send_code(creds, "+6281234567890", factory=FakeClient)
    assert code_hash == "hash-+6281234567890"
    assert not tg.logged_in(creds) and creds.temp_files[0].exists()
    with pytest.raises(errors.PhoneCodeInvalidError):
        tg.sign_in(creds, "+6281234567890", code_hash, code="00000", factory=FakeClient)
    with pytest.raises(errors.SessionPasswordNeededError):
        tg.sign_in(creds, "+6281234567890", code_hash, code="12345", factory=FakeClient)
    with pytest.raises(errors.PasswordHashInvalidError):
        tg.sign_in(creds, "+6281234567890", code_hash, password="salah", factory=FakeClient)
    assert not tg.logged_in(creds)  # session utama baru ada setelah login benar-benar berhasil
    assert tg.sign_in(creds, "+6281234567890", code_hash, password="rahasia", factory=FakeClient)
    assert tg.logged_in(creds) and creds.session_file.read_text() == "masuk"
    assert not any(p.exists() for p in creds.temp_files)


def test_login_without_two_step_verification(creds, monkeypatch):
    monkeypatch.setattr(FakeClient, "need_password", False)
    code_hash = tg.send_code(creds, "+6281234567890", factory=FakeClient)
    assert tg.sign_in(creds, "+6281234567890", code_hash, code="12345", factory=FakeClient)
    assert tg.logged_in(creds)


def test_existing_session_is_never_touched(creds):
    creds.session_file.write_text("asli")
    with pytest.raises(RuntimeError):
        tg.send_code(creds, "+6281234567890", factory=FakeClient)
    tg.cancel(creds)
    assert creds.session_file.read_text() == "asli"


def test_cancel_removes_temporary_session(creds):
    tg.send_code(creds, "+6281234567890", factory=FakeClient)
    tg.cancel(creds)
    assert not creds.temp_files[0].exists() and not tg.logged_in(creds)


def test_explain_messages():
    assert "30 detik" in tg.explain(errors.FloodWaitError(request=None, capture=30))
    assert "salah" in tg.explain(errors.PhoneCodeInvalidError(request=None))
    assert "koneksi" in tg.explain(ConnectionError("x"))
    assert tg.explain(KeyError("rahasia")) == "Login gagal (KeyError)."


def test_pipeline_page_without_env(app, tmp_path, monkeypatch):
    monkeypatch.setattr(tg, "ROOT", tmp_path / "kosong")
    app.run()
    app.switch_page(PIPELINE).run()
    assert page_errors(app) == []
    assert {m.label: m.value for m in app.metric}["Kredensial (.env)"] == "belum ada"
    assert any("my.telegram.org" in w.value for w in app.warning)


def test_pipeline_page_login_flow(app, tmp_path, monkeypatch):
    home = tmp_path / "proyek"
    home.mkdir()
    (home / ".env").write_text("TG_API_ID=123\nTG_API_HASH=x\n")
    monkeypatch.setattr(tg, "ROOT", home)
    sent = []

    def fake_send(creds, phone):
        sent.append(phone)
        return "h"

    def fake_sign_in(creds, phone, code_hash, code=None, password=None):
        if password is None:
            raise errors.SessionPasswordNeededError(request=None)
        creds.session_file.write_text("masuk")
        return True

    monkeypatch.setattr(tg, "send_code", fake_send)
    monkeypatch.setattr(tg, "sign_in", fake_sign_in)
    app.run()
    app.switch_page(PIPELINE).run()
    assert {m.label: m.value for m in app.metric}["Session Telegram"] == "belum login"

    def field(label):
        return next(t for t in app.text_input if t.label == label)

    def button(label):
        return next(b for b in app.button if b.label == label)

    field("Nomor HP").set_value("0812-3456-7890")
    button("Kirim kode").click().run()
    assert sent == ["+6281234567890"]
    assert any("`+62********890`" in m.value for m in app.markdown)
    field("Kode OTP").set_value("12345")
    button("Masuk").click().run()
    assert any("verifikasi dua langkah" in m.value for m in app.markdown)
    field("Sandi verifikasi dua langkah").set_value("rahasia")
    button("Masuk").click().run()
    assert page_errors(app) == []
    assert any("Login Telegram berhasil" in s.value for s in app.success)
    assert {m.label: m.value for m in app.metric}["Session Telegram"] == "sudah login"


# ---------- unggah PDF KSEI ----------

def make_pdf(pages):
    pdf = pikepdf.new()
    for _ in range(pages):
        pdf.add_blank_page()
    buf = io.BytesIO()
    pdf.save(buf)
    return buf.getvalue()


def test_guess_from_name_and_page_count():
    assert ku.guess("20260402_pengantar.pdf", make_pdf(2)) == (ku.COVER, date(2026, 4, 2))
    assert ku.guess("Lampiran 1.pdf", make_pdf(2)) == (ku.DATA, None)
    assert ku.guess("unduhan.pdf", make_pdf(2)) == (ku.COVER, None)
    assert ku.guess("unduhan.pdf", make_pdf(12)) == (ku.DATA, None)
    assert ku.guess("20261399_x.pdf", make_pdf(12))[1] is None  # bukan tanggal yang sah


def test_guess_batch_pairs_data_with_single_cover():
    rows = ku.guess_batch([("Surat 20260602.pdf", make_pdf(2)), ("lampiran.pdf", make_pdf(12))])
    assert [(r["jenis"], r["tanggal"]) for r in rows] == [(ku.COVER, date(2026, 6, 2)), (ku.DATA, date(2026, 6, 2))]


def test_save_writes_standard_names(tmp_path):
    pdf_dir = tmp_path / "pdf"
    res = ku.save([("a.pdf", make_pdf(12), ku.DATA, date(2026, 6, 2)),
                   ("b.pdf", make_pdf(2), ku.COVER, date(2026, 6, 2))], pdf_dir)
    assert res.errors == [] and res.warnings == []
    assert sorted(p.name for p in pdf_dir.iterdir()) == ["20260602_lamp1_data.pdf", "20260602_pengantar.pdf"]


def test_save_warns_when_cover_missing(tmp_path):
    res = ku.save([("a.pdf", make_pdf(12), ku.DATA, date(2026, 6, 2))], tmp_path)
    assert res.saved == ["20260602_lamp1_data.pdf"] and "pengantar" in res.warnings[0]


def test_save_is_all_or_nothing(tmp_path):
    pdf_dir = tmp_path / "pdf"
    res = ku.save([("a.pdf", make_pdf(12), ku.DATA, date(2026, 6, 2)),
                   ("palsu.pdf", b"bukan pdf", ku.COVER, date(2026, 6, 2)),
                   ("c.pdf", make_pdf(2), ku.COVER, None)], pdf_dir)
    assert len(res.errors) == 2 and res.saved == []
    assert not pdf_dir.exists()


def test_save_skips_identical_and_rejects_conflict(tmp_path):
    data = make_pdf(12)
    (tmp_path / "20260602_lamp1_data.pdf").write_bytes(data)
    res = ku.save([("a.pdf", data, ku.DATA, date(2026, 6, 2))], tmp_path)
    assert res.skipped == ["20260602_lamp1_data.pdf"] and res.errors == []
    res = ku.save([("b.pdf", make_pdf(13), ku.DATA, date(2026, 6, 2))], tmp_path)
    assert "isi berbeda" in res.errors[0]
    assert (tmp_path / "20260602_lamp1_data.pdf").read_bytes() == data


def test_pipeline_page_upload_flow(app, tmp_path, monkeypatch):
    """AppTest belum bisa mengisi st.file_uploader, jadi pengunggahnya diganti tiruan yang mengembalikan dua file."""
    import streamlit
    cover, data = make_pdf(2), make_pdf(12)
    files = [SimpleNamespace(name="20260602_pengantar.pdf", getvalue=lambda: cover),
             SimpleNamespace(name="Lampiran KSEI.pdf", getvalue=lambda: data)]
    monkeypatch.setattr(streamlit, "file_uploader", lambda *a, **k: files)
    app.run()
    app.switch_page(PIPELINE).run()
    assert page_errors(app) == []
    assert any("`20260602_pengantar.pdf`, `20260602_lamp1_data.pdf`" in c.value for c in app.caption)
    next(b for b in app.button if b.label == "Simpan ke folder").click().run()
    assert page_errors(app) == []
    assert sorted(p.name for p in (tmp_path / "pdf").iterdir()) == ["20260602_lamp1_data.pdf", "20260602_pengantar.pdf"]
    assert any("2 file disimpan" in s.value for s in app.success)
    assert any(c.value.startswith("1 PDF di folder") for c in app.caption)


def test_save_rejects_duplicate_targets(tmp_path):
    res = ku.save([("a.pdf", make_pdf(12), ku.DATA, date(2026, 6, 2)),
                   ("b.pdf", make_pdf(13), ku.DATA, date(2026, 6, 2))], tmp_path)
    assert "sama-sama" in res.errors[0]
