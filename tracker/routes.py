"""Routing Flask: halaman web dan REST API (JSON)."""
from __future__ import annotations

from datetime import datetime

from flask import Blueprint, Response, jsonify, render_template, request

from . import finance_logic as fl
from . import storage
from . import transfer

bp = Blueprint("tracker", __name__)

KATEGORI_UMUM = [
    "Gaji", "Uang Saku", "Makan", "Transport", "Belanja",
    "Tagihan", "Hiburan", "Pendidikan", "Kesehatan", "Lainnya",
]
# (kunci halaman, label menu, url)
MENU = [
    ("dashboard", "Dashboard", "/"),
    ("transaksi", "Transaksi", "/transaksi"),
    ("analitik", "Analitik", "/analitik"),
    ("target", "Target Tabungan", "/target"),
]
DESKRIPSI = {
    "dashboard": "Ringkasan saldo, pemasukan, dan pengeluaran.",
    "transaksi": "Daftar semua transaksi. Bisa dicari, difilter, diubah, dan dihapus.",
    "analitik": "Pengeluaran dan pemasukan per kategori serta per bulan.",
    "target": "Atur target tabungan dan pantau progresnya.",
}


def _halaman(kunci: str):
    judul = next(label for k, label, _ in MENU if k == kunci)
    return render_template(f"{kunci}.html", menu=MENU, halaman=kunci, judul=judul,
                           deskripsi=DESKRIPSI[kunci], kategori=KATEGORI_UMUM)


def _error(pesan: str, status: int = 400, rincian: list[str] | None = None):
    isi = {"error": pesan}
    if rincian:
        isi["rincian"] = rincian
    return jsonify(isi), status


@bp.errorhandler(fl.ValidationError)
def handle_validation(err: fl.ValidationError):
    return _error(str(err), 400, err.rincian)


# ---------- Halaman ----------
@bp.get("/")
def dashboard_page():
    return _halaman("dashboard")


@bp.get("/transaksi")
def transaksi_page():
    return _halaman("transaksi")


@bp.get("/analitik")
def analitik_page():
    return _halaman("analitik")


@bp.get("/target")
def target_page():
    return _halaman("target")


# ---------- API: ringkasan ----------
@bp.get("/api/dashboard")
def dashboard():
    ringkasan = fl.hitung_ringkasan(storage.load_transactions())
    goals = fl.ringkas_target(storage.load_goals(), ringkasan["saldo"])
    return jsonify({"ringkasan": ringkasan, "goals": goals})


@bp.get("/api/analytics")
def analytics():
    items = storage.load_transactions()
    return jsonify({
        "keluar": fl.total_per_kategori(items, "keluar"),
        "masuk": fl.total_per_kategori(items, "masuk"),
        "bulanan": fl.ringkasan_bulanan(items),
    })


# ---------- API: transaksi ----------
@bp.get("/api/transactions")
def list_transactions():
    items = fl.filter_transaksi(
        storage.load_transactions(),
        jenis=request.args.get("jenis", ""),
        kategori=request.args.get("kategori", "").strip(),
        q=request.args.get("q", "").strip(),
    )
    return jsonify(fl.urutkan_terbaru(items))


@bp.post("/api/transactions")
def add_transaction():
    baru = fl.buat_transaksi(request.get_json(silent=True) or {})
    with storage.lock:
        items = storage.load_transactions()
        items.append(baru)
        storage.save_transactions(items)
    return jsonify(baru), 201


@bp.put("/api/transactions/<tx_id>")
def update_transaction(tx_id: str):
    payload = request.get_json(silent=True) or {}
    with storage.lock:
        items = storage.load_transactions()
        idx = next((i for i, t in enumerate(items) if t["id"] == tx_id), None)
        if idx is None:
            return _error("Transaksi tidak ditemukan.", 404)
        items[idx] = fl.perbarui_transaksi(items[idx], payload)
        storage.save_transactions(items)
    return jsonify(items[idx])


@bp.delete("/api/transactions/<tx_id>")
def delete_transaction(tx_id: str):
    with storage.lock:
        items = storage.load_transactions()
        sisa = [t for t in items if t["id"] != tx_id]
        if len(sisa) == len(items):
            return _error("Transaksi tidak ditemukan.", 404)
        storage.save_transactions(sisa)
    return jsonify({"ok": True})


# ---------- API: target tabungan ----------
def _saldo() -> float:
    return fl.hitung_ringkasan(storage.load_transactions())["saldo"]


def _cari_target(goals: list[dict], goal_id: str) -> int | None:
    return next((i for i, g in enumerate(goals) if g["id"] == goal_id), None)


@bp.get("/api/goals")
def list_goals():
    return jsonify(fl.ringkas_target(storage.load_goals(), _saldo()))


@bp.post("/api/goals")
def add_goal():
    payload = request.get_json(silent=True) or {}
    with storage.lock:
        goals = storage.load_goals()
        if len(goals) >= fl.GOAL_MAKS:
            raise fl.ValidationError(f"Maksimal {fl.GOAL_MAKS} target tabungan.")
        baru = fl.buat_target(payload)
        goals.append(baru)  # ditambahkan ke list, target lama tidak disentuh
        storage.save_goals(goals)
    return jsonify(baru), 201


@bp.put("/api/goals/<goal_id>")
def update_goal(goal_id: str):
    payload = request.get_json(silent=True) or {}
    with storage.lock:
        goals = storage.load_goals()
        idx = _cari_target(goals, goal_id)
        if idx is None:
            return _error("Target tidak ditemukan.", 404)
        goals[idx] = fl.perbarui_target(goals[idx], payload)
        storage.save_goals(goals)
    return jsonify(goals[idx])


@bp.delete("/api/goals/<goal_id>")
def delete_goal(goal_id: str):
    # dana yang sudah dialokasikan otomatis kembali menjadi saldo bebas
    with storage.lock:
        goals = storage.load_goals()
        sisa = [g for g in goals if g["id"] != goal_id]
        if len(sisa) == len(goals):
            return _error("Target tidak ditemukan.", 404)
        storage.save_goals(sisa)
    return jsonify({"ok": True})


@bp.post("/api/goals/<goal_id>/alokasi")
def allocate_goal(goal_id: str):
    """Setor ('setor') atau tarik ('tarik') dana antara saldo bebas dan satu target."""
    payload = request.get_json(silent=True) or {}
    with storage.lock:
        goals = storage.load_goals()
        idx = _cari_target(goals, goal_id)
        if idx is None:
            return _error("Target tidak ditemukan.", 404)
        saldo_bebas = _saldo() - sum(g["terkumpul"] for g in goals)
        goals[idx] = fl.ubah_alokasi(goals[idx], payload.get("aksi", ""),
                                     payload.get("nominal"), saldo_bebas)
        storage.save_goals(goals)
    return jsonify(fl.hitung_progres_target(goals[idx]))


# ---------- API: ekspor & impor ----------
@bp.get("/api/export/<fmt>")
def export_data(fmt: str):
    if fmt not in ("csv", "json"):
        return _error("Format ekspor harus csv atau json.", 404)
    items = fl.urutkan_terbaru(storage.load_transactions())
    if fmt == "csv":
        isi, mime = transfer.ke_csv(items), "text/csv; charset=utf-8"
    else:
        isi, mime = transfer.ke_json(items, storage.load_goals()), "application/json; charset=utf-8"
    nama = f"financial-tracker-{datetime.now():%Y%m%d-%H%M}.{fmt}"
    resp = Response(isi, mimetype=mime)
    resp.headers["Content-Disposition"] = f'attachment; filename="{nama}"'
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.post("/api/import")
def import_data():
    berkas = request.files.get("berkas")
    if berkas is None or not berkas.filename:
        raise fl.ValidationError("Pilih berkas .csv atau .json terlebih dahulu.")
    mode = request.form.get("mode", "gabung")
    if mode not in ("gabung", "ganti"):
        raise fl.ValidationError("Mode impor harus 'gabung' atau 'ganti'.")

    rows, target_berkas = transfer.baca_berkas(berkas.filename, berkas.read())

    goals_baru = None
    if target_berkas:  # hanya berkas JSON yang bisa membawa target tabungan
        try:
            goals_baru = fl.target_dari_impor(target_berkas)
        except fl.ValidationError as e:
            raise fl.ValidationError(f"Target pada berkas tidak valid: {e}") from None

    with storage.lock:
        hasil = fl.proses_impor(storage.load_transactions(), rows, mode)
        storage.save_transactions(hasil["items"])
        if goals_baru:
            storage.save_goals(goals_baru)  # target di berkas menggantikan daftar target saat ini

    return jsonify({
        "ok": True,
        "ditambah": hasil["ditambah"],
        "dilewati": hasil["dilewati"],
        "total": len(hasil["items"]),
        "target_diperbarui": bool(goals_baru),
        "mode": mode,
    })