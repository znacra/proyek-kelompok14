"""Ekspor dan impor data transaksi (CSV dan JSON)."""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from typing import Any

from .finance_logic import ValidationError

KOLOM_CSV = ["id", "tanggal", "jenis", "kategori", "catatan", "nominal"]
BARIS_MAKS = 10_000
_ALIAS_KOLOM = {
    "id": "id",
    "tanggal": "tanggal", "date": "tanggal", "waktu": "tanggal",
    "jenis": "jenis", "tipe": "jenis", "type": "jenis",
    "kategori": "kategori", "category": "kategori",
    "catatan": "catatan", "keterangan": "catatan", "note": "catatan",
    "nominal": "nominal", "jumlah": "nominal", "amount": "nominal",
}


# ---------- Ekspor ----------
def _aman_csv(teks: str) -> str:
    # Excel menganggap teks berawalan = + - @ sebagai rumus, jadi diberi tanda petik di depan
    return "'" + teks if teks and teks[0] in "=+-@\t\r" else teks


def _buka_aman(teks: str) -> str:
    # kebalikan _aman_csv, supaya ekspor lalu impor menghasilkan data yang sama
    return teks[1:] if len(teks) > 1 and teks[0] == "'" and teks[1] in "=+-@" else teks


def ke_csv(items: list[dict]) -> str:
    """CSV UTF-8 dengan BOM supaya huruf terbaca benar di Excel Windows."""
    out = io.StringIO(newline="")
    w = csv.writer(out, lineterminator="\r\n")
    w.writerow(KOLOM_CSV)
    for t in items:
        w.writerow([
            t["id"], t["tanggal"].replace("T", " "), t["jenis"],
            _aman_csv(t["kategori"]), _aman_csv(t["catatan"]), t["nominal"],
        ])
    return "\ufeff" + out.getvalue()


def ke_json(items: list[dict], goals: list[dict]) -> str:
    return json.dumps(
        {
            "aplikasi": "Financial Tracker",
            "versi": 2,
            "diekspor": datetime.now().isoformat(timespec="seconds"),
            "transaksi": items,
            "target_tabungan": goals,
        },
        ensure_ascii=False,
        indent=2,
    )


# ---------- Impor ----------
def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):  # cp1252 = CSV biasa dari Excel Windows
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValidationError("Berkas tidak dapat dibaca. Simpan ulang sebagai UTF-8.")


def _baca_json(data: bytes) -> tuple[list[tuple[str, Any]], Any]:
    try:
        obj = json.loads(_decode(data))
    except json.JSONDecodeError as e:
        raise ValidationError(f"JSON tidak valid (baris {e.lineno}, kolom {e.colno}).") from None
    target = None
    if isinstance(obj, dict):
        rows, target = obj.get("transaksi"), obj.get("target_tabungan") or obj.get("target")
        if not isinstance(rows, list):
            raise ValidationError("Berkas JSON harus memuat daftar \"transaksi\".")
    elif isinstance(obj, list):
        rows = obj
    else:
        raise ValidationError("Struktur JSON tidak dikenali.")
    if len(rows) > BARIS_MAKS:
        raise ValidationError(f"Terlalu banyak data (maksimal {BARIS_MAKS:,} transaksi).")
    return [(f"Item {i}", r) for i, r in enumerate(rows, 1)], target


def _baca_csv(data: bytes) -> tuple[list[tuple[str, Any]], Any]:
    teks = _decode(data)
    if not teks.strip():
        raise ValidationError("Berkas kosong.")
    baris_pertama = teks.splitlines()[0]
    pemisah = max([",", ";", "\t"], key=baris_pertama.count)  # CSV Excel Indonesia memakai ;
    reader = csv.DictReader(io.StringIO(teks, newline=""), delimiter=pemisah)
    peta = {}
    for kolom in reader.fieldnames or []:
        kanon = _ALIAS_KOLOM.get((kolom or "").strip().lstrip("\ufeff").lower())
        if kanon and kanon not in peta.values():
            peta[kolom] = kanon
    hilang = [k for k in ("jenis", "nominal") if k not in peta.values()]
    if hilang:
        raise ValidationError(
            f"Kolom wajib tidak ditemukan: {', '.join(hilang)}. "
            f"Kolom yang dikenali: {', '.join(KOLOM_CSV)}."
        )
    rows: list[tuple[str, Any]] = []
    for nomor, mentah in enumerate(reader, 2):  # baris 1 = header
        baris = {peta[k]: (v or "").strip() for k, v in mentah.items() if k in peta}
        if not any(baris.values()):
            continue  # lewati baris kosong
        for k in ("kategori", "catatan"):
            if k in baris:
                baris[k] = _buka_aman(baris[k])
        rows.append((f"Baris {nomor}", baris))
        if len(rows) > BARIS_MAKS:
            raise ValidationError(f"Terlalu banyak data (maksimal {BARIS_MAKS:,} transaksi).")
    return rows, None


def baca_berkas(nama: str, data: bytes) -> tuple[list[tuple[str, Any]], Any]:
    """Baca berkas .csv/.json. Hasil: ([(label_baris, data)], target_atau_None)."""
    ekstensi = nama.rsplit(".", 1)[-1].lower() if "." in nama else ""
    if ekstensi == "json":
        return _baca_json(data)
    if ekstensi == "csv":
        return _baca_csv(data)
    raise ValidationError("Format berkas tidak didukung. Gunakan .csv atau .json.")
