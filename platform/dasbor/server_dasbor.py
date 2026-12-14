#!/usr/bin/env python3
"""Dasbor Pemantauan Platform Kelas 5C (Bagian 11.4, butir D1-D6).

Menampilkan secara waktu nyata:
- D1: Daftar perangkat dengan 3 keadaan (daring, luring shutdown, luring will/hilang kontak)
- D2: Versi firmware berjalan dari telemetri nyata (bukan catatan unggahan)
- D3: Deret waktu hasil inferensi terakhir per perangkat dengan penyaring rentang waktu
- D4: Kemajuan kampanye OTA per perangkat + deteksi perangkat mandek (> 300 detik)
- D5: Penghitung kesehatan penerimaan (diterima, ditolak, duplikat)
- D6: Daftar alarm aktif dan riwayatnya
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT_DIR / "platform" / "basisdata" / "iot5_5c.db"

HTML_DASBOR = """<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <title>Dasbor Platform IoT5 — Kelas 5C</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 20px; background: #0f172a; color: #e2e8f0; }
    h1, h2 { margin-top: 0; color: #f8fafc; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; margin-bottom: 20px; }
    .card { background: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 14px; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }
    th, td { border-bottom: 1px solid #334155; padding: 6px 8px; text-align: left; }
    th { color: #94a3b8; font-weight: 600; }
    .badge { padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; display: inline-block; }
    .online { background: #14532d; color: #86efac; }
    .shutdown { background: #334155; color: #cbd5e1; }
    .will { background: #7f1d1d; color: #fca5a5; }
    .mandek { background: #78350f; color: #fde68a; }
    .toolbar { margin-bottom: 14px; display: flex; gap: 12px; align-items: center; }
    select { background: #1e293b; color: #f8fafc; border: 1px solid #475569; padding: 5px 8px; border-radius: 4px; }
    .meta { font-size: 12px; color: #94a3b8; }
  </style>
</head>
<body>
  <h1>Dasbor Pemantauan IoT5 — Kelas 5C</h1>
  <div class="toolbar">
    <span class="meta">Catatan: Angka laporan resmi berasal dari kueri basis data (bukan dasbor ini).</span>
    <label for="rentang">Rentang Deret Waktu:</label>
    <select id="rentang" onchange="muat()">
      <option value="15">15 menit terakhir</option>
      <option value="60" selected>60 menit terakhir</option>
      <option value="1440">24 jam terakhir</option>
      <option value="0">Semua waktu</option>
    </select>
  </div>

  <div class="card" style="margin-bottom: 20px;">
    <h2>MQTT Broker Settings (Cloud Analytics)</h2>
    <div style="display:flex; gap:10px; flex-wrap:wrap; align-items:center;">
      <label>Preset:</label>
      <select id="preset-broker" onchange="terapkanPreset()">
        <option value="broker.hivemq.com">Beda jaringan — broker.hivemq.com:1883</option>
        <option value="192.168.1.41">Satu Wi-Fi/LAN — 192.168.1.41:1883</option>
        <option value="127.0.0.1">Broker lokal — 127.0.0.1:1883</option>
      </select>
      <label>Host:</label><input id="mqtt-host" type="text" value="broker.hivemq.com" style="background:#0f172a;color:#f8fafc;border:1px solid #475569;padding:4px 8px;border-radius:4px;">
      <label>Port:</label><input id="mqtt-port" type="number" value="1883" style="width:80px;background:#0f172a;color:#f8fafc;border:1px solid #475569;padding:4px 8px;border-radius:4px;">
      <button onclick="simpanBroker()" style="background:#2563eb;color:#fff;border:none;padding:6px 12px;border-radius:4px;cursor:pointer;">Simpan Pengaturan</button>
      <span id="status-broker" class="meta"></span>
    </div>
  </div>

  <div class="grid" id="ringkasan-penerimaan"></div>

  <div class="card" style="margin-bottom: 20px;">
    <h2>D1 &amp; D2 — Perangkat Terdaftar &amp; Versi Firmware (dari Telemetri)</h2>
    <table id="tbl-perangkat"><thead><tr>
      <th>Device ID</th><th>Keadaan (3 Status)</th><th>Alasan</th><th>FW Telemetri</th><th>Slot</th><th>Terakhir Dilihat</th>
    </tr></thead><tbody></tbody></table>
  </div>

  <div class="card" style="margin-bottom: 20px;">
    <h2>D4 — Kemajuan Kampanye OTA &amp; Deteksi Mandek</h2>
    <table id="tbl-ota"><thead><tr>
      <th>Device ID</th><th>Campaign</th><th>Keadaan</th><th>Potongan</th><th>Lama di Keadaan (dtk)</th><th>Status</th>
    </tr></thead><tbody></tbody></table>
  </div>

  <div class="card" style="margin-bottom: 20px;">
    <h2>D3 — Deret Waktu Inferensi Terakhir (P3/D3)</h2>
    <table id="tbl-inf"><thead><tr>
      <th>Waktu Efektif</th><th>Device ID</th><th>Mode</th><th>Synthetic</th><th>CO (ppm)</th><th>CH4 (ppm)</th><th>C2H4 (ppm)</th><th>Latensi (us)</th>
    </tr></thead><tbody></tbody></table>
  </div>

  <div class="card">
    <h2>D6 — Daftar Alarm Aktif &amp; Riwayat</h2>
    <table id="tbl-alarm"><thead><tr>
      <th>Waktu</th><th>Device ID</th><th>Jenis</th><th>Tingkat</th><th>Nilai / Ambang</th><th>Pesan</th>
    </tr></thead><tbody></tbody></table>
  </div>

<script>
function terapkanPreset() {
  const p = document.getElementById("preset-broker").value;
  document.getElementById("mqtt-host").value = p;
  document.getElementById("mqtt-port").value = 1883;
}
async function simpanBroker() {
  const host = document.getElementById("mqtt-host").value.trim();
  const port = Number(document.getElementById("mqtt-port").value || 1883);
  const res = await fetch("/api/mqtt-settings", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({host, port})
  });
  const d = await res.json();
  document.getElementById("status-broker").textContent = "Tersimpan: " + d.host + ":" + d.port;
}
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
function badgeStatus(st, al) {
  if (st === "online") return '<span class="badge online">daring</span>';
  if (al === "will") return '<span class="badge will">luring (hilang kontak / will)</span>';
  return '<span class="badge shutdown">luring (shutdown)</span>';
}
async function muat() {
  const menit = document.getElementById("rentang").value;
  const res = await fetch("/api/ringkasan?menit=" + encodeURIComponent(menit));
  const d = await res.json();

  const p = d.penerimaan;
  document.getElementById("ringkasan-penerimaan").innerHTML = `
    <div class="card"><h2>D5 — Pesan Diterima</h2><div style="font-size:28px;font-weight:700">${esc(p.diterima)}</div></div>
    <div class="card"><h2>D5 — Ditolak (Surat Mati)</h2><div style="font-size:28px;font-weight:700;color:#fca5a5">${esc(p.ditolak)}</div></div>
    <div class="card"><h2>D5 — Duplikat Dibuang</h2><div style="font-size:28px;font-weight:700;color:#fde68a">${esc(p.duplikat)}</div></div>
    <div class="card"><h2>Laju Penolakan</h2><div style="font-size:28px;font-weight:700">${esc(p.laju_penolakan_persen)}%</div></div>
  `;

  document.querySelector("#tbl-perangkat tbody").innerHTML = d.perangkat.map(r => `
    <tr>
      <td>${esc(r.device_id)}</td>
      <td>${badgeStatus(r.status_online, r.alasan_online)}</td>
      <td>${esc(r.alasan_online)}</td>
      <td>${esc(r.fw_version_telemetri || "-")}</td>
      <td>${esc(r.slot_aktif || "-")}</td>
      <td>${esc(r.terakhir_dilihat)}</td>
    </tr>
  `).join("");

  document.querySelector("#tbl-ota tbody").innerHTML = d.ota.map(r => `
    <tr>
      <td>${esc(r.device_id)}</td>
      <td>${esc(r.campaign_id)}</td>
      <td>${esc(r.state)}</td>
      <td>${esc(r.chunk_diterima ?? "-")} / ${esc(r.chunk_total ?? "-")}</td>
      <td>${esc(r.lama_detik)}</td>
      <td>${r.mandek ? '<span class="badge mandek">MANDEK</span>' : 'normal'}</td>
    </tr>
  `).join("");

  document.querySelector("#tbl-inf tbody").innerHTML = d.inferensi.map(r => `
    <tr>
      <td>${esc(r.ts_efektif)}</td>
      <td>${esc(r.device_id)}</td>
      <td>${esc(r.mode)}</td>
      <td>${r.synthetic ? "true" : "false"}</td>
      <td>${esc(r.co_ppm)}</td>
      <td>${esc(r.methane_ppm)}</td>
      <td>${esc(r.ethylene_ppm)}</td>
      <td>${esc(r.latensi_inferensi_us)}</td>
    </tr>
  `).join("");

  document.querySelector("#tbl-alarm tbody").innerHTML = d.alarm.map(r => `
    <tr>
      <td>${esc(r.ts_efektif)}</td>
      <td>${esc(r.device_id)}</td>
      <td>${esc(r.jenis)}</td>
      <td>${esc(r.tingkat)}</td>
      <td>${esc(r.nilai_pemicu)} / ${esc(r.ambang)}</td>
      <td>${esc(r.pesan_bersih)}</td>
    </tr>
  `).join("");
}
muat();
setInterval(muat, 3000);
</script>
</body>
</html>
"""


def ambil_ringkasan(path_db: Path, menit: int = 60, batas_mandek_s: int = 300) -> dict[str, Any]:
    if not path_db.exists():
        return {
            "penerimaan": {"diterima": 0, "ditolak": 0, "duplikat": 0, "laju_penolakan_persen": 0.0},
            "perangkat": [],
            "ota": [],
            "inferensi": [],
            "alarm": [],
        }

    conn = sqlite3.connect(str(path_db))
    conn.row_factory = sqlite3.Row
    try:
        # D5: Penghitung kesehatan penerimaan
        cnt = {"diterima": 0, "ditolak": 0, "duplikat": 0}
        for row in conn.execute("SELECT hasil, COUNT(*) AS jml FROM penghitung_penerimaan GROUP BY hasil"):
            cnt[row["hasil"]] = int(row["jml"])
        total = cnt["diterima"] + cnt["ditolak"] + cnt["duplikat"]
        laju = round((cnt["ditolak"] / total) * 100.0, 2) if total > 0 else 0.0

        # D1 & D2: Perangkat + versi FW dari telemetri
        perangkat = [dict(r) for r in conn.execute("SELECT * FROM perangkat ORDER BY device_id ASC")]

        # D3: Deret waktu inferensi dengan filter rentang waktu
        if menit > 0:
            batas_iso = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=menit)).strftime("%Y-%m-%dT%H:%M:%SZ")
            inf_rows = conn.execute(
                """
                SELECT ts_efektif, device_id, mode, synthetic, co_ppm, methane_ppm, ethylene_ppm, latensi_inferensi_us
                FROM telemetri_inferensi
                WHERE ts_efektif >= ?
                ORDER BY ts_efektif DESC LIMIT 50
                """,
                (batas_iso,),
            ).fetchall()
        else:
            inf_rows = conn.execute(
                """
                SELECT ts_efektif, device_id, mode, synthetic, co_ppm, methane_ppm, ethylene_ppm, latensi_inferensi_us
                FROM telemetri_inferensi
                ORDER BY ts_efektif DESC LIMIT 50
                """
            ).fetchall()

        # D4: Status OTA terakhir per perangkat + deteksi mandek
        ota_rows = conn.execute(
            """
            SELECT o1.device_id, o1.campaign_id, o1.state, o1.chunk_diterima, o1.chunk_total, o1.ts_terima
            FROM ota_status_riwayat o1
            INNER JOIN (
                SELECT device_id, MAX(id) AS max_id FROM ota_status_riwayat GROUP BY device_id
            ) o2 ON o1.id = o2.max_id
            ORDER BY o1.device_id ASC
            """
        ).fetchall()
        sekarang = dt.datetime.now(dt.timezone.utc)
        ota_list = []
        for r in ota_rows:
            d = dict(r)
            try:
                t_st = dt.datetime.strptime(d["ts_terima"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
                lama = int((sekarang - t_st).total_seconds())
            except ValueError:
                lama = 0
            d["lama_detik"] = max(lama, 0)
            d["mandek"] = d["state"] in ("DOWNLOADING", "VERIFYING", "SELF_TEST") and lama > batas_mandek_s
            ota_list.append(d)

        # D6: Alarm
        alarm_rows = conn.execute(
            """
            SELECT ts_efektif, device_id, jenis, tingkat, nilai_pemicu, ambang, pesan_bersih
            FROM kejadian_alarm ORDER BY id DESC LIMIT 50
            """
        ).fetchall()

        return {
            "penerimaan": {**cnt, "laju_penolakan_persen": laju},
            "perangkat": perangkat,
            "ota": ota_list,
            "inferensi": [dict(r) for r in inf_rows],
            "alarm": [dict(r) for r in alarm_rows],
        }
    finally:
        conn.close()


def buat_handler(path_db: Path):
    cfg_broker = path_db.parent / "mqtt_settings.json"

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            parsed = urlparse(self.path)
            if parsed.path == "/api/mqtt-settings":
                ln = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(ln)
                try:
                    data = json.loads(raw.decode("utf-8"))
                except Exception:
                    data = {}
                host = str(data.get("host", "broker.hivemq.com")).strip() or "broker.hivemq.com"
                port = int(data.get("port", 1883))
                cfg = {"host": host, "port": port}
                cfg_broker.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
                out = json.dumps(cfg).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)
                return

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/api/mqtt-settings":
                if cfg_broker.exists():
                    out = cfg_broker.read_bytes()
                else:
                    out = json.dumps({"host": os.getenv("IOT5_MQTT_HOST", "broker.hivemq.com"), "port": int(os.getenv("IOT5_MQTT_PORT", "1883"))}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)
                return
            if parsed.path == "/api/ringkasan":
                qs = parse_qs(parsed.query)
                menit = int(qs.get("menit", ["60"])[0])
                data = json.dumps(ambil_ringkasan(path_db, menit=menit)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return

            body = HTML_DASBOR.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            return

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser(description="Dasbor Pemantauan Kelas 5C")
    parser.add_argument("--host", default=os.getenv("IOT5_DASBOR_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("IOT5_DASBOR_PORT", "8080")))
    parser.add_argument("--db", default=os.getenv("IOT5_DB_PATH", str(DEFAULT_DB)))
    args = parser.parse_args()

    srv = ThreadingHTTPServer((args.host, args.port), buat_handler(Path(args.db)))
    print(f"[DASBOR] Berjalan di http://{args.host}:{args.port} (DB: {args.db})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n[DASBOR] Dihentikan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
