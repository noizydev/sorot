from datetime import date, datetime

import pandas as pd
import streamlit as st
from telethon.errors import SessionPasswordNeededError

from collect import load_channels
from dashboard import data, jobs, ksei_upload, ui
from dashboard import telegram_login as tg

st.title("Jalankan pipeline")
ROOT = data.ROOT
cfg = data.config()

# ---------- status ----------
creds, env_problem = tg.load_credentials()
env_ok = creds is not None
session_ok = env_ok and tg.logged_in(creds)
s = data.overview() if data.db_exists() else {}

c = st.columns(4)
c[0].metric("Kredensial (.env)", "ada" if env_ok else "belum lengkap" if (tg.ROOT / ".env").exists() else "belum ada")
c[1].metric("Session Telegram", "sudah login" if session_ok else "belum login")
c[2].metric("Pesan tersimpan", ui.fmt_int(s.get("messages")))
c[3].metric("Pengambilan terakhir", data.to_wib([s["collected"]])[0].strftime("%d %b %H.%M") if s.get("collected") else "-",
            help="Waktu WIB pesan terakhir disimpan")


def login_panel():
    """Login Telegram dua langkah: nomor HP -> kode OTP (-> sandi verifikasi dua langkah bila ada)."""
    state = st.session_state.setdefault("tg_login", {"step": "phone"})
    with st.container(border=True):
        st.markdown("**Login Telegram** (cukup sekali)")
        st.caption("Telegram mengirim kode OTP ke aplikasi Telegram Anda (atau lewat SMS). Login ini hanya untuk "
                   "membaca kanal publik: tidak join kanal dan tidak mengirim pesan. Nomor, kode, dan sandi tidak "
                   "disimpan; yang tersimpan hanya file session di folder proyek, jadi jangan bagikan file itu.")
        if state.get("error"):
            st.error(state.pop("error"))
        step = state["step"]
        if step == "phone":
            with st.form("tg_phone", border=False):
                raw = st.text_input("Nomor HP", placeholder="+6281234567890 atau 081234567890")
                send = st.form_submit_button("Kirim kode", type="primary", icon=":material/sms:")
            if send:
                try:
                    phone = tg.normalize_phone(raw)
                except ValueError as e:
                    state["error"] = str(e)
                else:
                    try:
                        with st.spinner("Meminta kode ke Telegram..."):
                            code_hash = tg.send_code(creds, phone)
                        state.update(step="code", phone=phone, hash=code_hash)
                    except Exception as e:
                        state["error"] = tg.explain(e)
                st.rerun()
            return
        if step == "code":
            st.markdown(f"Kode dikirim untuk nomor `{tg.mask_phone(state['phone'])}`.")
        else:
            st.markdown("Akun ini memakai verifikasi dua langkah. Masukkan sandinya.")
        with st.form("tg_code", border=False):
            if step == "code":
                value = st.text_input("Kode OTP", max_chars=10)
            else:
                value = st.text_input("Sandi verifikasi dua langkah", type="password")
            go_in = st.form_submit_button("Masuk", type="primary", icon=":material/login:")
        if st.button("Ulangi dari awal", key="tg_reset"):
            tg.cancel(creds)
            st.session_state["tg_login"] = {"step": "phone"}
            st.rerun()
        if go_in:
            try:
                with st.spinner("Masuk ke Telegram..."):
                    if step == "code":
                        done = tg.sign_in(creds, state["phone"], state["hash"], code=value.strip())
                    else:
                        done = tg.sign_in(creds, state["phone"], state["hash"], password=value)
                if done:
                    st.session_state.pop("tg_login")
                    st.session_state["tg_flash"] = "Login Telegram berhasil. Tombol **Kumpulkan pesan** sekarang bisa dipakai."
                else:
                    state["error"] = "Login belum selesai. Klik **Ulangi dari awal** lalu coba lagi."
            except SessionPasswordNeededError:
                state["step"] = "password"
            except Exception as e:
                state["error"] = tg.explain(e)
            st.rerun()


if "tg_flash" in st.session_state:
    st.success(st.session_state.pop("tg_flash"))
if not env_ok:
    st.warning(f"{env_problem} Salin `.env.example` menjadi `.env`, isi `TG_API_ID` dan `TG_API_HASH` dari "
               "https://my.telegram.org (menu *API development tools*), lalu muat ulang halaman ini.")
elif not session_ok:
    login_panel()
    st.caption("Alternatif lewat terminal: `.venv/Scripts/python collect.py --channel wigunainvestment --limit 5`, "
               "lalu masukkan nomor HP dan kode OTP.")


# ---------- job yang sedang/terakhir berjalan ----------
@st.fragment(run_every=2)
def job_panel():
    job = jobs.current() or jobs.last()
    if job is None:
        st.caption("Belum ada proses yang dijalankan dari dashboard pada sesi server ini.")
        return
    elapsed = (job.finished or datetime.now().timestamp()) - job.started
    if job.running:
        state, label = "running", f"Menjalankan **{job.name}**"
    elif job.returncode == 0:
        state, label = "complete", f"**{job.name}** selesai"
    else:
        state, label = "error", f"**{job.name}** berhenti (kode {job.returncode})"
    with st.status(label, state=state, expanded=True):
        st.caption(f"Langkah {job.current + 1}/{len(job.steps)} · {elapsed:,.0f} detik · log: "
                   f"{job.log_path.relative_to(data.ROOT).as_posix()}")
        st.code(job.tail(120) or "(belum ada keluaran)", language=None)
        if job.running and st.button("Hentikan proses", icon=":material/stop_circle:", key="stop_job"):
            jobs.stop()
    if not job.running and st.session_state.get("_last_refreshed") != job.started:
        st.session_state["_last_refreshed"] = job.started
        st.cache_data.clear()  # data baru: buang cache query
        st.rerun(scope="app")


busy = jobs.current() is not None


def run(name, steps):
    try:
        jobs.start(name, steps)
        st.toast(f"{name} dimulai")
        st.rerun()
    except RuntimeError as e:
        st.error(str(e))


st.subheader("Proses")
job_panel()

# ---------- aksi ----------
t1, t2, t3, t4, t5 = st.tabs(["1 · Kumpulkan pesan", "2 · Perbarui harga", "3 · Analisis", "4 · Laporan riset",
                               "5 · Kepemilikan & risiko"])

with t1:
    st.markdown("Mengambil pesan baru dari kanal publik di `inputs/channels.txt` (incremental, hanya membaca).")

    class _A:  # load_channels butuh objek mirip argparse
        channel = None
        channels = str(data.config()["paths"].get("channels_txt", ROOT / "inputs" / "channels.txt"))

    try:
        all_channels = load_channels(_A)
    except FileNotFoundError:
        all_channels = []
    with st.form("collect_form", border=False):
        a, b, c3 = st.columns([1, 1, 2])
        since = a.date_input("Sejak (untuk kanal baru)", value=date(2026, 4, 1))
        limit = b.number_input("Batas pesan per kanal", min_value=0, value=0, step=100, help="0 = tanpa batas")
        subset = c3.multiselect("Hanya kanal tertentu (kosong = semua)", all_channels)
        go = st.form_submit_button("Kumpulkan pesan", type="primary", disabled=busy or not (env_ok and session_ok),
                                   icon=":material/download:")
    if go:
        argv = ["collect.py", "--since", since.isoformat()]
        if limit:
            argv += ["--limit", str(int(limit))]
        for ch in subset:
            argv += ["--channel", ch]
        run("kumpulkan", [argv])

with t2:
    st.markdown("Mengunduh harga harian semua ticker di `inputs/idx_tickers.csv` dari Yahoo Finance dan menimpa `inputs/prices.csv`.")
    n_tickers = len(data.tickers())
    st.caption(f"{n_tickers} ticker · perkiraan {n_tickers * 1.3 / 60:.0f} menit")
    with st.form("prices_form", border=False):
        frm = st.date_input("Mulai", value=date(2026, 1, 1),
                            help="Beri jarak ≥ 20 hari bursa sebelum pesan pertama untuk baseline volume")
        go = st.form_submit_button("Perbarui harga", type="primary", disabled=busy, icon=":material/show_chart:")
    if go:
        run("harga", [["fetch_prices.py", "--from", frm.isoformat()]])
    with st.expander("Bangun ulang daftar ticker dari pesan"):
        st.markdown("Memeriksa setiap token 4 huruf kapital yang sering muncul ke Yahoo Finance, lalu menulis "
                    "ulang `idx_tickers.csv` dan `prices.csv`. Tanda ambigu yang sudah ada dipertahankan. "
                    "Butuh sekitar 15 menit.")
        if st.button("Validasi ticker", disabled=busy, key="validate"):
            run("validasi_ticker", [["research/validate_tickers.py"]])

with t3:
    steps_all = ["mentions", "dedup", "graph", "bursts", "prices"]
    st.markdown("Membangun ulang tabel analisis di `messages.db` dengan parameter dari `config.yaml`.")
    with st.form("analyze_form", border=False):
        steps = st.pills("Langkah", steps_all, default=steps_all, selection_mode="multi")
        go = st.form_submit_button("Jalankan analisis", type="primary", disabled=busy or not data.db_exists(),
                                   icon=":material/analytics:")
    if go:
        ordered = [s for s in steps_all if s in (steps or [])]
        if not ordered:
            st.error("Pilih minimal satu langkah.")
        else:
            run("analisis", [["analyze.py", "--steps", ",".join(ordered)]])

with t4:
    st.markdown("Menghasilkan `reports/laporan_riset_sorot.html` (skor sinyal, uji volume, jaringan, studi kasus). "
                "Butuh hasil analisis lengkap.")
    if st.button("Bangun laporan riset", type="primary", disabled=busy or not data.has("bursts", "graph_edges"),
                 icon=":material/description:"):
        run("laporan_riset", [["research/research_data.py"], ["research/research_kinds.py"],
                              ["research/build_report.py"]])
    report = data.config()["paths"]["reports_dir"] / "laporan_riset_sorot.html"
    if report.exists():
        st.caption(f"Laporan terakhir: {datetime.fromtimestamp(report.stat().st_mtime):%d %b %Y %H.%M}")
        st.download_button("Unduh laporan HTML", report.read_bytes(), report.name, "text/html")

@st.cache_data(show_spinner="Membaca PDF...", max_entries=32)
def guess_uploads(files):
    return ksei_upload.guess_batch(files)


def as_date(value):
    if value is None or pd.isna(value):
        return None
    return value.date() if isinstance(value, datetime) else value


def upload_panel(pdf_dir, has_pdfs):
    """Unggah PDF KSEI dari komputer lalu simpan dengan nama standar ke folder impor."""
    flash = st.session_state.pop("ksei_flash", None)
    with st.expander("Unggah PDF KSEI dari komputer", expanded=not has_pdfs or flash is not None,
                     icon=":material/upload_file:"):
        if flash:
            st.success(flash["text"])
            for w in flash["warnings"]:
                st.warning(w)
        st.markdown("Unduh pengumuman **Pemegang Saham di atas 1% (KSEI)** dari situs BEI, lalu unggah lampiran data "
                    "dan surat pengantarnya sekaligus. Jenis dan tanggal terbit ditebak dari nama file dan isi surat "
                    "pengantar; periksa dulu sebelum menyimpan.")
        key = f"ksei_up_{st.session_state.get('ksei_up_n', 0)}"
        files = st.file_uploader("PDF KSEI", type="pdf", accept_multiple_files=True, key=key,
                                 label_visibility="collapsed")
        if not files:
            return
        payload = tuple((f.name, f.getvalue()) for f in files)
        edited = st.data_editor(
            pd.DataFrame(guess_uploads(payload)), hide_index=True, width="stretch", key=f"{key}_ed", disabled=["file"],
            column_config={"file": "File diunggah",
                           "jenis": st.column_config.SelectboxColumn("Jenis", options=ksei_upload.KINDS, required=True),
                           "tanggal": st.column_config.DateColumn("Tanggal terbit", format="YYYY-MM-DD", required=True)})
        rows = [(r.jenis, as_date(r.tanggal)) for r in edited.itertuples()]
        names = [ksei_upload.target_name(k, d) if k in ksei_upload.SUFFIX and d else "(lengkapi dulu)" for k, d in rows]
        st.caption("Akan disimpan sebagai: " + ", ".join(f"`{n}`" for n in names))
        if st.button("Simpan ke folder", type="primary", icon=":material/save:", key="ksei_save"):
            res = ksei_upload.save([(n, b, k, d) for (n, b), (k, d) in zip(payload, rows)], pdf_dir)
            if res.errors:
                st.error("Tidak ada file yang disimpan:\n\n" + "\n".join(f"- {e}" for e in res.errors))
                return
            parts = [f"{len(res.saved)} file disimpan"] + ([f"{len(res.skipped)} sudah ada dan identik"] if res.skipped else [])
            st.session_state["ksei_flash"] = {
                "text": ", ".join(parts) + ". Klik **Impor + hitung semua** untuk memprosesnya.",
                "warnings": res.warnings}
            st.session_state["ksei_up_n"] = st.session_state.get("ksei_up_n", 0) + 1  # kosongkan pengunggah
            st.rerun()


with t5:
    pdf_dir = cfg["paths"]["shareholder_pdf_dir"]
    pdfs = sorted(pdf_dir.glob("*_lamp1_data.pdf")) if pdf_dir.exists() else []
    shown_dir = pdf_dir.relative_to(ROOT).as_posix() if pdf_dir.is_relative_to(ROOT) else pdf_dir.as_posix()
    st.markdown("Mengimpor PDF **Pemegang Saham di atas 1% (KSEI)** dari "
                f"`{shown_dir}/` (nama `YYYYMMDD_lamp1_data.pdf`, surat pengantar "
                "`YYYYMMDD_pengantar.pdf`), lalu menghitung entity resolution, free float efektif, kejadian ambang 1%, "
                "dan label risiko yang dicatat ke transparency log.")
    upload_panel(pdf_dir, bool(pdfs))
    docs = data.documents()
    st.caption(f"{len(pdfs)} PDF di folder · {len(docs)} dokumen sudah diimpor"
               + (f" · posisi terakhir per {docs['valid_date'].max()}" if len(docs) else ""))
    a, b, c3 = st.columns(3)
    if a.button("Impor + hitung semua", type="primary", disabled=busy or not pdfs, icon=":material/account_tree:",
                width="stretch"):
        run("kepemilikan", [["ownership.py", "all"]])
    if b.button("Hitung ulang label risiko", disabled=busy or not data.ohas("ff_summary"), icon=":material/verified_user:",
                width="stretch", help="Pakai data kepemilikan yang sudah ada + hasil analisis Telegram terbaru"):
        run("label_risiko", [["ownership.py", "risk"]])
    if c3.button("Audit transparency log", disabled=busy, icon=":material/fact_check:", width="stretch"):
        run("audit_log", [["ownership.py", "verify"]])
    st.caption("Impor pertama membaca setiap PDF (±80 detik per file); berikutnya memakai cache per sha256.")

with st.expander("Log pengumpulan (logs/collect.log)"):
    log = ROOT / "logs" / "collect.log"
    st.code("\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-80:]) if log.exists()
            else "(belum ada)", language=None)
