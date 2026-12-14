# Berita Acara Pengujian Integrasi 5A–5C (`I1` – `I6`) — Sisi Kelas 5C

- **Pasangan Kelas 5A**: Kelompok `6` (`tenant = g06`, `device_id = g06-b01`, Tugas **P3 / D3**)
- **Perwakilan 5A / 5C**: Moreno Rizkihakiki (`2042241088`), Muhammad Alif Al Ayyubi (`2042241070`)
- **Kontrak Berlaku**: `kontrak/kontrak_mqtt_v1.0.md` & `kontrak/kontrak_ota_v1.0.md` (v1.0)

---

## Ringkasan Pelaksanaan Uji Integrasi (Gambar 13.1 & Tabel C.3)

| Kode | Skenario Uji | Tanggal & Jam (UTC) | Bukti Keluaran 5A | Bukti Keluaran 5C | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **I1** | Pemeriksaan silang kontrak + 15 muatan contoh (`penerbit_tiruan.py` via `broker.hivemq.com:1883`) | `2026-12-11 19:58:39` – `20:03:47 UTC` | `tools/penerbit_tiruan.py` (`synthetic: true`, 15 pesan) | `../4_Test_5C/laporan_I1.md`, `penghitung_penerimaan.csv` (15 valid, 0 ditolak, `resmi_valid=0`) | **LULUS** |
| **I2** | Telemetri papan fisik kontinu $\ge 30$ menit + rekonsiliasi selisih jumlah pesan | `[MENUNGGU SESI FISIK]` | Log serial papan + penghitung terbit 5A | Kueri basis data & `hasil/bukti_dedup.log` | **BELUM** |
| **I3** | Kampanye OTA normal berhasil (`IDLE` $\rightarrow$ `CONFIRMED`) | `[MENUNGGU SESI FISIK]` | `hasil/ota_status_T-OTA-01.log` | `hasil/registri_firmware.csv`, dasbor D2/D4 | **BELUM** |
| **I4** | Kampanye OTA gagal & rollback (`ROLLED_BACK`) | `[MENUNGGU SESI FISIK]` | `hasil/ota_status_T-OTA-04.log`, `T-OTA-05.log` | `hasil/registri_firmware.csv` (`ROLLED_BACK`) | **BELUM** |
| **I5** | Laporan PDF otomatis 5C atas data nyata I2–I4 (`synthetic` tersaring) | `[MENUNGGU SESI FISIK]` | `hasil/live_rekaman.csv` | `./laporan_otomatis/jalankan.sh` $\rightarrow$ `hasil/laporan_*.pdf` | **BELUM** |
| **I6** | Uji ketahanan (putus jaringan, restart broker, matikan papan paksa / LWT) | `[MENUNGGU SESI FISIK]` | Log reconnect & LWT `state/online` | Log broker & status `will` di dasbor D1 | **BELUM** |

## Temuan & Rekonsiliasi Tahap `I1` (Terselesaikan)
- Seluruh 15 muatan dari penerbit tiruan 5A (`state/online` 3, `ota/status` 1, `telemetry/health` 1, `telemetry/inference` 5, `telemetry/raw` 5) diterima 100% valid oleh platform 5C (`ditolak = 0`).
- Seluruh 15 muatan bertanda `"synthetic": true` tersimpan dengan benar dan menghasilkan `resmi_valid = 0` pada statistik laporan akhir (memenuhi Bagian 1.5 & `T-DB-02`).
