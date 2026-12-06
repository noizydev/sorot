"""Simpan PDF KSEI yang diunggah lewat dashboard ke folder impor, dengan nama yang dikenali ownership.py.

Nama tujuan: `YYYYMMDD_lamp1_data.pdf` (lampiran data) dan `YYYYMMDD_pengantar.pdf` (surat pengantar), dengan
YYYYMMDD = tanggal terbit pengumuman BEI. Nama file asli hanya dipakai untuk menebak; tidak pernah dipakai
sebagai path.
"""
import hashlib
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

DATA, COVER = "lampiran data", "surat pengantar"
KINDS = [DATA, COVER]
SUFFIX = {DATA: "lamp1_data", COVER: "pengantar"}
DATE_RE = re.compile(r"(?<!\d)(20\d{6})(?!\d)")


def target_name(kind, day):
    return f"{day:%Y%m%d}_{SUFFIX[kind]}.pdf"


def _date_from_name(name):
    for m in DATE_RE.finditer(name):
        try:
            return datetime.strptime(m.group(1), "%Y%m%d").date()
        except ValueError:
            continue
    return None


def page_count(data):
    import pikepdf
    try:
        with pikepdf.open(io.BytesIO(data)) as pdf:
            return len(pdf.pages)
    except Exception:
        return None


def _published(data):
    """Tanggal terbit dari isi surat pengantar, atau None."""
    from analysis import ksei
    try:
        meta = ksei.parse_cover(io.BytesIO(data))
    except Exception:
        return None
    return datetime.fromisoformat(meta["published_at"]).date() if meta.get("published_at") else None


def guess(name, data):
    """Tebak (jenis, tanggal terbit) dari nama file, jumlah halaman, dan isi surat pengantar."""
    low = name.lower()
    if any(k in low for k in ("pengantar", "surat", "cover")):
        kind = COVER
    elif any(k in low for k in ("lamp", "data")):
        kind = DATA
    else:
        kind = None
    day = _date_from_name(name)
    pages = page_count(data)
    if kind is None and pages is not None:
        kind = COVER if pages <= 3 else DATA
    if kind != DATA and pages is not None and pages <= 5:
        published = _published(data)
        if published:
            # tanggal di nama file didahulukan supaya pasangan lampiran-pengantar yang sudah dinamai tetap cocok
            kind, day = COVER, day or published
    return kind or DATA, day


def guess_batch(files):
    """files: iterable (nama, bytes) -> list dict(file, jenis, tanggal).

    Bila hanya ada satu surat pengantar bertanggal, lampiran yang belum bertanggal (atau satu-satunya lampiran)
    diberi tanggal yang sama supaya keduanya berpasangan.
    """
    rows = []
    for name, data in files:
        kind, day = guess(name, data)
        rows.append({"file": name, "jenis": kind, "tanggal": day})
    covers = [r for r in rows if r["jenis"] == COVER and r["tanggal"]]
    datas = [r for r in rows if r["jenis"] == DATA]
    if len(covers) == 1:
        for r in datas:
            if len(datas) == 1 or r["tanggal"] is None:
                r["tanggal"] = covers[0]["tanggal"]
    return rows


@dataclass
class SaveResult:
    saved: list = field(default_factory=list)
    skipped: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def save(items, pdf_dir):
    """items: iterable (nama asli, bytes, jenis, tanggal). Semua divalidasi dulu; bila ada satu error, tidak ada
    file yang ditulis."""
    pdf_dir = Path(pdf_dir)
    res, plan, seen = SaveResult(), [], {}
    for name, data, kind, day in items:
        if kind not in SUFFIX:
            res.errors.append(f"{name}: pilih jenis dokumen.")
            continue
        if not isinstance(day, date):
            res.errors.append(f"{name}: isi tanggal terbit.")
            continue
        if not data.startswith(b"%PDF"):
            res.errors.append(f"{name}: bukan file PDF.")
            continue
        target = target_name(kind, day)
        if target in seen:
            res.errors.append(f"{name} dan {seen[target]} sama-sama akan disimpan sebagai {target}.")
            continue
        seen[target] = name
        dest = pdf_dir / target
        if dest.exists():
            if _sha(dest.read_bytes()) == _sha(data):
                res.skipped.append(target)
            else:
                res.errors.append(f"{name}: {target} sudah ada dengan isi berbeda. Koreksi dari BEI terbit di tanggal "
                                  "lain, jadi periksa lagi tanggal terbitnya.")
            continue
        plan.append((dest, data))
    if res.errors:
        return res
    pdf_dir.mkdir(parents=True, exist_ok=True)
    for dest, data in plan:
        part = dest.with_name(dest.name + ".part")
        part.write_bytes(data)
        part.replace(dest)
        res.saved.append(dest.name)
    for dest, _ in plan:
        if dest.name.endswith("_lamp1_data.pdf"):
            cover = dest.with_name(dest.name.replace("_lamp1_data", "_pengantar"))
            if not cover.exists():
                res.warnings.append(f"{dest.name} belum punya surat pengantar ({cover.name}), jadi waktu terbitnya "
                                    "diambil dari tanggal di nama file.")
    return res
