"""Logika keuangan: validasi input, ringkasan, target tabungan, dan impor data."""
from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any

JENIS_VALID = ("masuk", "keluar")
NOMINAL_MAKS = 1_000_000_000_000
GOAL_MAKS = 20

_ID_VALID = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_TGL_ID = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})(?:[ T](\d{1,2})[:.](\d{2}))?$")
_RIBUAN = re.compile(r"^\d{1,3}(\.\d{3})+(,\d+)?$")  # 1.500.000 atau 1.500.000,50
_KOMA = re.compile(r"^\d+,\d+$")                      # 25000,5
_JENIS_ALIAS = {
    "masuk": "masuk", "pemasukan": "masuk", "income": "masuk", "in": "masuk",
    "keluar": "keluar", "pengeluaran": "keluar", "expense": "keluar", "out": "keluar",
}


class ValidationError(ValueError):
    """Input tidak valid. `rincian` berisi daftar alasan (dipakai saat impor)."""

    def __init__(self, message: str, rincian: list[str] | None = None):
        super().__init__(message)
        self.rincian = rincian or []


def _int_jika_bulat(n: float) -> int | float:
    return int(n) if float(n).is_integer() else round(float(n), 2)


# ---------- Nominal & tanggal ----------
def _bersihkan_angka(teks: str) -> str:
    """Ubah teks uang ke format angka Python.

    Format Indonesia: titik = ribuan, koma = desimal ("Rp 1.500.000,50" -> "1500000.50").
    Teks seperti "25000.5" (format ekspor) dibiarkan karena titiknya desimal.
    """
    teks = re.sub(r"(?i)^\s*rp\.?\s*", "", teks).replace(" ", "").replace("\u00a0", "")
    if _RIBUAN.match(teks) or _KOMA.match(teks):
        return teks.replace(".", "").replace(",", ".")
    return teks


def _parse_nominal(value: Any, field: str = "Nominal") -> int | float:
    if isinstance(value, str):
        value = _bersihkan_angka(value)
    try:
        angka = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} harus berupa angka (contoh: 25000).") from None
    if angka != angka or angka <= 0:  # NaN atau nol/negatif
        raise ValidationError(f"{field} harus lebih besar dari 0.")
    if angka > NOMINAL_MAKS:
        raise ValidationError(f"{field} terlalu besar.")
    return _int_jika_bulat(angka)


def _parse_tanggal(raw: Any, default: str | None = None) -> str:
    """Terima YYYY-MM-DD[ HH:MM] atau DD/MM/YYYY[ HH:MM]; hasilnya format ISO sampai menit."""
    teks = str(raw or "").strip()
    if not teks:
        return default or datetime.now().isoformat(timespec="minutes")
    try:
        dt = datetime.fromisoformat(teks.replace("Z", "+00:00"))
    except ValueError:
        m = _TGL_ID.match(teks)
        if not m:
            raise ValidationError(
                "Format tanggal tidak valid (gunakan YYYY-MM-DD HH:MM atau DD/MM/YYYY)."
            ) from None
        d, bln, thn, jam, mnt = m.groups()
        try:
            dt = datetime(int(thn), int(bln), int(d), int(jam or 0), int(mnt or 0))
        except ValueError:
            raise ValidationError("Tanggal tidak ada di kalender.") from None
    if dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
    return dt.isoformat(timespec="minutes")


# ---------- Transaksi ----------
def buat_transaksi(
    payload: dict, id_tetap: str | None = None, tanggal_default: str | None = None
) -> dict:
    """Validasi data dari form lalu bentuk transaksi lengkap (id dan tanggal otomatis).

    id_tetap dan tanggal_default dipakai saat mengubah transaksi: id dan tanggal lama dipertahankan.
    """
    jenis = str(payload.get("jenis", "")).strip().lower()
    if jenis not in JENIS_VALID:
        raise ValidationError("Jenis harus 'masuk' atau 'keluar'.")

    kategori = str(payload.get("kategori", "") or "").strip() or "Lainnya"
    catatan = str(payload.get("catatan", "") or "").strip()
    if len(kategori) > 40:
        raise ValidationError("Kategori maksimal 40 karakter.")
    if len(catatan) > 120:
        raise ValidationError("Catatan maksimal 120 karakter.")

    return {
        "id": id_tetap or uuid.uuid4().hex[:8],
        "nominal": _parse_nominal(payload.get("nominal")),
        "jenis": jenis,
        "kategori": kategori,
        "catatan": catatan,
        "tanggal": _parse_tanggal(payload.get("tanggal"), tanggal_default),
    }


def perbarui_transaksi(lama: dict, payload: dict) -> dict:
    return buat_transaksi(payload, id_tetap=lama["id"], tanggal_default=lama["tanggal"])


def urutkan_terbaru(transaksi: list[dict]) -> list[dict]:
    return sorted(transaksi, key=lambda t: t.get("tanggal", ""), reverse=True)


def filter_transaksi(
    transaksi: list[dict], jenis: str = "", kategori: str = "", q: str = ""
) -> list[dict]:
    hasil = transaksi
    if q:
        kunci = q.lower()
        hasil = [t for t in hasil
                 if kunci in t["catatan"].lower() or kunci in t["kategori"].lower()]
    if jenis in JENIS_VALID:
        hasil = [t for t in hasil if t["jenis"] == jenis]
    if kategori:
        hasil = [t for t in hasil if t["kategori"].lower() == kategori.lower()]
    return hasil


def hitung_ringkasan(transaksi: list[dict]) -> dict:
    masuk = sum(t["nominal"] for t in transaksi if t["jenis"] == "masuk")
    keluar = sum(t["nominal"] for t in transaksi if t["jenis"] == "keluar")
    return {"pemasukan": _int_jika_bulat(masuk), "pengeluaran": _int_jika_bulat(keluar),
            "saldo": _int_jika_bulat(masuk - keluar)}


def total_per_kategori(transaksi: list[dict], jenis: str) -> list[dict]:
    """Total dan persentase per kategori (huruf besar/kecil dianggap sama), terbesar dulu."""
    totals: dict[str, list] = {}
    for t in transaksi:
        if t["jenis"] == jenis:
            slot = totals.setdefault(t["kategori"].lower(), [t["kategori"], 0])
            slot[1] += t["nominal"]
    jumlah = sum(v[1] for v in totals.values()) or 1
    baris = [{"kategori": nama, "total": _int_jika_bulat(total), "persen": round(total / jumlah * 100, 1)}
             for nama, total in totals.values()]
    return sorted(baris, key=lambda b: b["total"], reverse=True)


def ringkasan_bulanan(transaksi: list[dict], n: int = 6) -> list[dict]:
    """Pemasukan dan pengeluaran per bulan (YYYY-MM) untuk n bulan terakhir."""
    per_bulan: dict[str, dict] = {}
    for t in transaksi:
        bulan = t["tanggal"][:7]
        d = per_bulan.setdefault(bulan, {"bulan": bulan, "masuk": 0, "keluar": 0})
        d[t["jenis"]] += t["nominal"]
    hasil = [per_bulan[b] for b in sorted(per_bulan)[-n:]]
    for d in hasil:
        d["masuk"], d["keluar"] = _int_jika_bulat(d["masuk"]), _int_jika_bulat(d["keluar"])
    return hasil


# ---------- Target tabungan ----------
# Setiap target adalah dict {id, nama, target, terkumpul}; semua target disimpan dalam satu list.
# `terkumpul` = dana yang dialokasikan ke target itu. Saldo bebas = saldo - total terkumpul.
def _rp(n: float) -> str:
    return "Rp " + f"{n:,.0f}".replace(",", ".")


def buat_target(payload: dict, id_tetap: str | None = None, terkumpul: float = 0) -> dict:
    nama = str(payload.get("nama", "") or "").strip() or "Target Tabungan"
    if len(nama) > 50:
        raise ValidationError("Nama target maksimal 50 karakter.")
    return {
        "id": id_tetap or uuid.uuid4().hex[:8],
        "nama": nama,
        "target": _parse_nominal(payload.get("target"), "Target"),
        "terkumpul": terkumpul,
    }


def perbarui_target(lama: dict, payload: dict) -> dict:
    return buat_target(payload, id_tetap=lama["id"], terkumpul=lama["terkumpul"])


def ubah_alokasi(goal: dict, aksi: str, nominal: Any, saldo_bebas: float) -> dict:
    """Setor dana dari saldo bebas ke target, atau tarik dari target kembali ke saldo bebas."""
    jumlah = _parse_nominal(nominal)
    if aksi == "setor":
        if jumlah > saldo_bebas:
            raise ValidationError(f"Saldo bebas tidak cukup (tersedia {_rp(max(saldo_bebas, 0))}).")
        baru = goal["terkumpul"] + jumlah
    elif aksi == "tarik":
        if jumlah > goal["terkumpul"]:
            raise ValidationError(f"Dana di target ini hanya {_rp(goal['terkumpul'])}.")
        baru = goal["terkumpul"] - jumlah
    else:
        raise ValidationError("Aksi harus 'setor' atau 'tarik'.")
    return {**goal, "terkumpul": _int_jika_bulat(baru)}


def hitung_progres_target(goal: dict) -> dict:
    target, terkumpul = goal["target"], goal["terkumpul"]
    return {
        **goal,
        "sisa": _int_jika_bulat(max(target - terkumpul, 0)),
        "persen": round(min(terkumpul / target * 100, 100), 1),
        "tercapai": terkumpul >= target,
    }


def ringkas_target(goals: list[dict], saldo: float) -> dict:
    daftar = [hitung_progres_target(g) for g in goals]
    total_target = sum(g["target"] for g in goals)
    total_kumpul = sum(g["terkumpul"] for g in goals)
    return {
        "daftar": daftar,
        "jumlah": len(daftar),
        "tercapai": sum(1 for g in daftar if g["tercapai"]),
        "total_target": _int_jika_bulat(total_target),
        "total_terkumpul": _int_jika_bulat(total_kumpul),
        "persen": round(min(total_kumpul / total_target * 100, 100), 1) if total_target else 0,
        "saldo_bebas": _int_jika_bulat(saldo - total_kumpul),
    }


# ---------- Impor ----------
def _id_impor(nilai: Any) -> str | None:
    teks = str(nilai or "").strip()
    return teks if _ID_VALID.match(teks) else None


def target_dari_impor(mentah: Any) -> list[dict]:
    """Data target dari berkas impor: satu objek (format lama) atau list target."""
    daftar = [mentah] if isinstance(mentah, dict) else mentah
    if not isinstance(daftar, list):
        raise ValidationError("format target tidak dikenali.")
    hasil: list[dict] = []
    id_terpakai: set[str] = set()
    for i, g in enumerate(daftar, 1):
        if not isinstance(g, dict):
            raise ValidationError(f"target ke-{i} bukan data yang valid.")
        terkumpul = _parse_nominal(g["terkumpul"], "Terkumpul") if g.get("terkumpul") else 0
        gid = _id_impor(g.get("id"))
        if gid in id_terpakai:
            gid = None  # id kembar: buat id baru
        t = buat_target(g, id_tetap=gid, terkumpul=terkumpul)
        id_terpakai.add(t["id"])
        hasil.append(t)
    return hasil


def transaksi_dari_baris(baris: dict) -> dict:
    jenis = _JENIS_ALIAS.get(str(baris.get("jenis", "")).strip().lower())
    if jenis is None:
        raise ValidationError("jenis harus 'masuk' atau 'keluar'.")
    return buat_transaksi({**baris, "jenis": jenis}, id_tetap=_id_impor(baris.get("id")))


def proses_impor(existing: list[dict], rows: list[tuple[str, Any]], mode: str) -> dict:
    """Gabungkan (mode "gabung") atau ganti ("ganti") data dengan baris dari berkas.

    Jika ada satu baris tidak valid, tidak ada yang diimpor; maksimal 8 alasan dikembalikan.
    """
    if not rows:
        raise ValidationError("Berkas tidak berisi transaksi.")
    baru, galat = [], []
    for label, baris in rows:
        if not isinstance(baris, dict):
            galat.append(f"{label}: bukan data transaksi yang valid.")
            continue
        try:
            baru.append(transaksi_dari_baris(baris))
        except ValidationError as e:
            galat.append(f"{label}: {e}")
    if galat:
        lebih = len(galat) - 8
        rincian = galat[:8] + ([f"…dan {lebih} masalah lain."] if lebih > 0 else [])
        raise ValidationError(
            f"{len(galat)} baris tidak valid, jadi tidak ada data yang diimpor.", rincian
        )

    dasar = [] if mode == "ganti" else list(existing)
    id_terpakai = {t["id"] for t in dasar}
    ditambah = dilewati = 0
    for t in baru:
        if t["id"] in id_terpakai:  # id sama = transaksi yang sudah ada
            dilewati += 1
            continue
        id_terpakai.add(t["id"])
        dasar.append(t)
        ditambah += 1
    return {"items": dasar, "ditambah": ditambah, "dilewati": dilewati}