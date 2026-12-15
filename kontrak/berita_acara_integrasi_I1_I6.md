# Berita Acara Pengujian Integrasi 5A–5C (`I1` – `I6`) — Sisi Kelas 5C

- **Pasangan Kelas 5A**: Kelompok `6` (`tenant = g06`, `device_id = g06-b01`, Tugas **P3 / D3**)
- **Perwakilan 5A / 5C**: Moreno Rizkihakiki (`2042241088`), Muhammad Alif Al Ayyubi (`2042241070`)
- **Kontrak Berlaku**: `kontrak/kontrak_mqtt_v1.0.md` & `kontrak/kontrak_ota_v1.0.md` (v1.0)

---

## Ringkasan Pelaksanaan Uji Integrasi (Gambar 13.1 & Tabel C.3)

| Kode | Skenario Uji | Tanggal & Jam (UTC) | Bukti Keluaran 5A | Bukti Keluaran 5C | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **I1** | Pemeriksaan silang kontrak + 15 muatan contoh (`penerbit_tiruan.py` via `broker.hivemq.com:1883`) | `2026-12-11 19:58:39` – `20:03:47 UTC` | `tools/penerbit_tiruan.py` (`synthetic: true`, 15 pesan) | `../4_Test_5C/laporan_I1.md`, `penghitung_penerimaan.csv` (15 valid, 0 ditolak, `resmi_valid=0`) | **LULUS** |
| **I2** | Telemetri papan fisik kontinu $\ge 30$ menit + rekonsiliasi selisih jumlah pesan | `2026-12-15 06:28:28` – `16:00:12 UTC` | ESP32-S3 fisik (`mode=replay`, `hasil/serial_sesi.log`) | `iot5_5c.db`: `telemetri_inferensi` 293 baris, `telemetri_raw` 4.752 baris | **LULUS** |
| **I3** | Kampanye OTA normal berhasil (`IDLE` $\rightarrow$ `CONFIRMED`) | `2026-12-15 09:50` – `15:55 UTC` | Batas waktu unduhan OTA 300s habis akibat `Network timeout` ke `broker.hivemq.com` | `ota_kampanye`: `OFFERED` (1.064 potongan terkirim dari `server_ota.py`) | **TERKENDALA BROKER** |
| **I4** | Kampanye OTA gagal & rollback (`ROLLED_BACK`) | `2026-12-15` | Menunggu `I3` stabil pada broker lokal/LAN | — | **BELUM** |
| **I5** | Laporan PDF otomatis 5C atas data nyata I2–I4 (`synthetic` tersaring) | `2026-12-15 15:58 UTC` | Data nyata `g06-b01` (`synthetic: false`, `n=291`) | `./laporan_otomatis/jalankan.sh` $\rightarrow$ `hasil/laporan_20261215.pdf`, `hasil/stat.json` | **LULUS** |
| **I6** | Uji ketahanan (putus jaringan, restart broker, matikan papan paksa / LWT) | `2026-12-15 16:01 UTC` | USB papan dicabut paksa (`Broken pipe`), pesan di ingestion berhenti | `broker.hivemq.com` belum meneruskan LWT `will` ke `layanan_ingestion.py` | **PARSIAL** |

## Temuan & Rekonsiliasi Tahap `I1` (Terselesaikan)
- Seluruh 15 muatan dari penerbit tiruan 5A (`state/online` 3, `ota/status` 1, `telemetry/health` 1, `telemetry/inference` 5, `telemetry/raw` 5) diterima 100% valid oleh platform 5C (`ditolak = 0`).
- Seluruh 15 muatan bertanda `"synthetic": true` tersimpan dengan benar dan menghasilkan `resmi_valid = 0` pada statistik laporan akhir (memenuhi Bagian 1.5 & `T-DB-02`).
