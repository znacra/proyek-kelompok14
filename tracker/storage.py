"""Baca dan tulis data ke file JSON di folder data/."""
from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
TRANSACTIONS_FILE = DATA_DIR / "transactions.json"
GOAL_FILE = DATA_DIR / "savings_goal.json"

# dipakai routes saat membaca lalu menulis, supaya dua request tidak saling menimpa
lock = threading.RLock()


def read_json(path: Path, default: Any) -> Any:
    """Baca file JSON. Jika file rusak, namanya diganti (.rusak-<waktu>) dan `default` dipakai."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except (json.JSONDecodeError, UnicodeDecodeError):
        waktu = datetime.now().strftime("%Y%m%d-%H%M%S")
        try:
            os.replace(path, path.with_name(f"{path.stem}.rusak-{waktu}{path.suffix}"))
        except OSError:
            pass
        return default


def write_json(path: Path, data: Any) -> None:
    """Tulis ke file sementara dulu, baru ganti file asli, agar data tidak setengah tertulis."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def init_storage() -> None:
    with lock:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not TRANSACTIONS_FILE.exists():
            write_json(TRANSACTIONS_FILE, [])
        if not GOAL_FILE.exists():
            write_json(GOAL_FILE, [])


def adalah_angka(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def cek_transaksi(t: Any) -> dict | None:
    """Kembalikan transaksi yang sudah dirapikan, atau None bila datanya tidak valid."""
    if not isinstance(t, dict):
        return None
    if (
        not isinstance(t.get("id"), str)
        or t.get("jenis") not in ("masuk", "keluar")
        or not adalah_angka(t.get("nominal"))
        or not isinstance(t.get("tanggal"), str)
        or len(t["tanggal"]) < 10
    ):
        return None
    return {
        "id": t["id"],
        "nominal": t["nominal"],
        "jenis": t["jenis"],
        "kategori": str(t.get("kategori") or "Lainnya"),
        "catatan": str(t.get("catatan") or ""),
        "tanggal": t["tanggal"],
    }


def load_transactions() -> list[dict]:
    data = read_json(TRANSACTIONS_FILE, [])
    if not isinstance(data, list):
        return []
    return [t for t in (cek_transaksi(x) for x in data) if t]


def save_transactions(items: list[dict]) -> None:
    with lock:
        write_json(TRANSACTIONS_FILE, items)


def cek_target(g: Any, urutan: int) -> dict | None:
    if not isinstance(g, dict) or not adalah_angka(g.get("target")) or g["target"] <= 0:
        return None
    terkumpul = g.get("terkumpul", 0)
    return {
        # target dari versi lama tidak punya id, jadi diberi id sementara
        "id": str(g.get("id") or ("utama" if urutan == 0 else f"t{urutan}")),
        "nama": str(g.get("nama") or "Target Tabungan"),
        "target": g["target"],
        "terkumpul": terkumpul if adalah_angka(terkumpul) and terkumpul >= 0 else 0,
    }


def load_goals() -> list[dict]:
    """Daftar target tabungan. File versi lama (satu objek, bukan list) dibaca sebagai satu target."""
    data = read_json(GOAL_FILE, [])
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return []
    return [g for g in (cek_target(x, i) for i, x in enumerate(data)) if g]


def save_goals(goals: list[dict]) -> None:
    with lock:
        write_json(GOAL_FILE, goals)