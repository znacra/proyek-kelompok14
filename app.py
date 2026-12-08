"""Financial Tracker. Jalankan dengan `python app.py`, lalu buka http://127.0.0.1:5000"""
import os
import socket
from pathlib import Path

from flask import Flask, jsonify, url_for

from tracker import storage
from tracker.routes import bp

VERSI = "9.2"


def port_terpakai(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # batas ukuran file impor: 2 MB
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
    app.config["TEMPLATES_AUTO_RELOAD"] = True
    app.json.ensure_ascii = False

    storage.init_storage()
    app.register_blueprint(bp)

    @app.context_processor
    def variabel_template():
        def aset(nama):
            # waktu ubah file ditambahkan ke URL supaya browser tidak memakai cache lama
            try:
                v = int((Path(app.static_folder) / nama).stat().st_mtime)
            except OSError:
                v = 0
            return url_for("static", filename=nama, v=v)

        return {"aset": aset, "versi": VERSI}

    @app.errorhandler(413)
    def file_terlalu_besar(_err):
        return jsonify({"error": "Berkas terlalu besar. Maksimal 2 MB."}), 413

    return app


if __name__ == "__main__":
    port = int(os.environ.get("FT_PORT", "5000"))
    debug = os.environ.get("FT_DEBUG") == "1"
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true" and port_terpakai(port):
        raise SystemExit(
            f"\n  Port {port} sudah dipakai. Kemungkinan versi lama masih berjalan,\n"
            "  sehingga browser tetap menampilkan versi lama.\n"
            "  Tutup terminal yang lama (Ctrl + C di sana), lalu coba lagi.\n"
        )
    print(f"\n  Financial Tracker v{VERSI}  ·  folder: {Path(__file__).resolve().parent}")
    print(f"  Berjalan di http://127.0.0.1:{port}")
    print("  Tekan Ctrl + C untuk menghentikan.\n")
    create_app().run(host="127.0.0.1", port=port, debug=debug)
