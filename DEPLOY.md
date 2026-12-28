# Deploy dan push ke GitHub (dikerjakan sendiri, butuh akun)

## GitHub
```bash
git init
git add .
git commit -m "proyek klasifikasi kematangan tomat"
git branch -M main
git remote add origin https://github.com/<USERNAME>/<NAMA-REPO>.git
git push -u origin main
```
Pastikan `data/raw/` tidak ikut (sudah ada di `.gitignore`). Berkas model di `models/` harus ikut, tetapi tiap berkas harus di bawah 100 MB.

## Live demo di Streamlit Community Cloud (disarankan)
1. Pastikan repo GitHub sudah berisi `streamlit_app.py`, `requirements.txt`, folder `models/`, `src/`, dan `contoh_uji/` (opsional tapi berguna untuk contoh acak).
2. Buka https://share.streamlit.io, login dengan GitHub.
3. Klik **Create app** → pilih repo, branch `main`, dan file utama `streamlit_app.py`.
4. Deploy. Build pertama bisa beberapa menit (install TensorFlow).
5. Link demo akan berbentuk `https://<nama-app>.streamlit.app`.

Catatan: server gratis hanya punya CPU, jadi prediksi butuh sekitar 1–3 detik per foto.

## Alternatif: Hugging Face Spaces (Docker)
1. Buat Space baru di huggingface.co, pilih SDK **Docker**.
2. Clone Space-nya, salin isi proyek ke sana (tanpa `data/`, `catatan/`, `notebooks/`).
3. Di `README.md` milik **Space** (bukan yang di GitHub), tambahkan di baris paling atas:
```
---
title: Penilai Kematangan Tomat
sdk: docker
app_port: 7860
---
```
4. `git add . && git commit -m "deploy" && git push`. Build pertama beberapa menit.

Setelah link jadi: isi bagian 5 README, lalu isi kolom GitHub dan live demo di spreadsheet.
