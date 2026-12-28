# Deploy ke GitHub dan Streamlit Community Cloud

Semua berkas yang dibutuhkan sudah ada di folder proyek ini dan sudah di-commit di branch `main`.
Ukuran total berkas yang di-tracked ±42 MB (model `transfer.keras` 31,9 MB dan `cnn.keras` 9,2 MB, keduanya di bawah batas 100 MB/file GitHub). `data/raw/` sengaja tidak ikut.

## 1. Upload ke GitHub (butuh akun GitHub)

Repositori yang dipakai: **`https://github.com/kelviin020803/UAP_tomato`** (Public). Dari folder proyek:

```powershell
cd C:\Users\kelviin\Downloads\proyek_tomat\proyek_tomat_final\tomat
git remote add origin https://github.com/kelviin020803/UAP_tomato.git
git push -u origin main
```

Kalau repo sudah punya commit awal (mis. README yang dibuat saat repo dibuat lalu dihapus), gabungkan dulu riwayatnya:
```powershell
git pull origin main --allow-unrelated-histories --no-edit
git push -u origin main
```

Kalau belum pernah login Git di komputer ini, GitHub akan meminta kredensial:
- **Cara paling aman:** install GitHub CLI (`winget install GitHub.cli`), lalu `gh auth login --web` dan ikuti autorisasi di browser. Setelah itu `gh repo create <NAMA-REPO> --public --source=. --remote=origin --push` sekaligus membuat repo dan push.
- **Alternatif:** buat *Personal Access Token* di GitHub → Settings → Developer settings → Personal access tokens (izin `repo`), lalu pakai token itu sebagai kata sandi saat `git push` (jangan menuliskannya di README atau perintah yang terekam di riwayat terminal).

## 2. Deploy ke Streamlit Community Cloud (gratis)

1. Buka https://share.streamlit.io dan login dengan akun GitHub yang sama.
2. Klik **Create app** → **Deploy from a repo**.
3. Isi:
   - Repository: `kelviin020803/UAP_tomato`
   - Branch: `main`
   - Main file path: `streamlit_app.py`
4. Klik **Deploy**. Build pertama biasanya 3–10 menit karena harus menginstal TensorFlow.
5. Setelah status *Running*, salin URL ke bagian **5. Live Demo** di `README.md`, commit, lalu push ulang. Demo proyek ini: **https://uaptomato.streamlit.app/**

Yang dipakai aplikasi Streamlit di Cloud: `streamlit_app.py`, `src/umum.py`, `requirements.txt`, `models/`, `results/`, `data/split.csv`, `contoh_uji/`, dan `.streamlit/config.toml`.
Contoh acak otomatis memakai `contoh_uji/` bila folder `data/raw/` tidak ada di Cloud (sudah dirancang demikian).

Catatan: paket gratis Streamlit Cloud memakai CPU, jadi satu prediksi dengan model gabungan bisa memakan waktu beberapa detik.

## 3. Alternatif: Hugging Face Spaces (Docker)

1. Buat Space baru di huggingface.co, pilih SDK **Docker**.
2. Salin isi proyek ke Space (tanpa `data/raw/`, `catatan/`, `.git/`).
3. Di `README.md` milik **Space** (bukan README GitHub), tambahkan di baris paling atas:
   ```
   ---
   title: Penilai Kematangan Tomat
   sdk: docker
   app_port: 7860
   ---
   ```
4. `git add . && git commit -m "deploy" && git push`. Build pertama beberapa menit.

Setelah link live demo jadi, isi bagian 5 `README.md` lalu cantumkan URL-nya di spreadsheet tugas.
