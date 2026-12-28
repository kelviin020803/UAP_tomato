# Klasifikasi Kematangan Tomat dengan Transfer Learning

Proyek Ujian Akhir Praktikum Machine Learning, Laboratorium Informatika, Universitas Muhammadiyah Malang.
Aplikasi web yang menilai tingkat kematangan tomat dari satu foto, lengkap dengan peta panas Grad-CAM.

## 1. Deskripsi Proyek

**Latar belakang.** Menilai kematangan tomat biasanya dilakukan dengan mata, dan hasilnya berbeda antar orang. Dari foto saja, komputer bisa memberi penilaian yang konsisten, misalnya untuk menyortir hasil panen atau memutuskan kapan tomat harus segera diolah.

**Tujuan.**
- Membangun model klasifikasi citra empat kelas: Unripe (mentah), Ripe (matang), Old (terlalu matang), Damaged (rusak).
- Membandingkan dua model berbeda: CNN buatan sendiri dan EfficientNetB0 dengan transfer learning, ditambah gabungan keduanya.
- Menyajikan hasilnya lewat web yang responsif dan menjelaskan keputusan model dengan Grad-CAM.

**Dataset.** [Tomatoes Dataset](https://www.kaggle.com/datasets/enalis/tomatoes-dataset) oleh enalis (Kaggle): 7.226 foto, 256x256 piksel, empat kelas. Setelah 62 foto duplikat persis dibuang tersisa 7.164 foto, dibagi stratified 70/15/15 (latih 5.014, validasi 1.075, uji 1.075) dengan seed 42. Dataset asli tidak memiliki data uji, jadi pembagian dibuat ulang. Jumlah ini sudah di atas syarat modul (minimal 5.000 foto dan 3 kelas), sehingga tidak ada data tambahan hasil augmentasi. Augmentasi hanya diterapkan saat training (flip, rotasi kecil, zoom, kecerahan dan kontras ringan) dan tidak menambah jumlah data uji.

| Kelas | Jumlah (setelah dibersihkan) |
|---|---|
| Unripe | 1.741 |
| Ripe | 2.189 |
| Old | 2.213 |
| Damaged | 1.021 |

Kelas tidak seimbang, jadi training memakai class weight dan evaluasi melaporkan F1 makro, bukan hanya akurasi.

## 2. Langkah Instalasi

Butuh Python 3.10 atau lebih baru.

```bash
git clone <URL-REPO-INI>
cd <nama-folder>
pip install -r requirements.txt
```

Menjalankan web (Flask, memakai model di folder `models/`):

```bash
python -m webapp.app   # buka http://localhost:5000
```

Menjalankan versi Streamlit (siap deploy ke Streamlit Community Cloud):

```bash
streamlit run streamlit_app.py
```

### Catatan versi Keras / TensorFlow

Berkas model disimpan dengan **Keras 3.16.0 / TensorFlow 2.22.0** (sesuai `requirements.txt`).
Jika Python sistem memakai Keras lebih lama (mis. 3.13), saat memuat model akan muncul
`TypeError: GlorotUniform.__init__() got an unexpected keyword argument 'input_axes'`.
Pastikan dependensi terpasang di venv lalu jalankan perintah memakai Python venv tersebut:

```powershell
# PowerShell (Windows)
& "<path-ke-venv>\Scripts\python.exe" -m pip install -r requirements.txt
& "<path-ke-venv>\Scripts\python.exe" -m webapp.app                      # Flask
& "<path-ke-venv>\Scripts\python.exe" -m streamlit run streamlit_app.py  # Streamlit
```

Gunakan `python -m pip` (bukan `pip.exe` langsung) bila launcher venv bermasalah.
Tekan `Ctrl+C` untuk berhenti dan `Ctrl+F5` di browser setelah mengubah kode (Flask mem-cache template saat `debug=False`).

Mengulang seluruh eksperimen dari awal:

```bash
# 1. taruh dataset yang sudah diekstrak di data/raw/ (struktur: archive/content/ieee-mbl-cls/{train,val}/<kelas>/)
python -m src.siapkan_data                       # buang duplikat dan buat split
python -m src.tuning --model cnn --ukuran 128    # tuning lalu training final CNN
python -m src.tuning --model transfer --ukuran 224
python -m src.evaluasi                           # evaluasi di data uji, buat grafik
python -m src.isi_readme                         # isi bagian hasil README
```

Training penuh disarankan di GPU (Google Colab, lihat `notebooks/latih_colab.ipynb`).

## 3. Deskripsi Model

**CNN buatan sendiri** (`src/umum.py`, `bangun_cnn`). Empat blok konvolusi 3x3 dengan batch normalization dan ReLU (32, 64, 128, 192 filter), tiga kali max pooling, global average pooling, dropout, lalu lapisan softmax. Augmentasi dan penskalaan 1/255 ada di dalam model.

**EfficientNetB0 transfer learning** (`bangun_transfer`). Bobot ImageNet, kepala klasifikasi baru. Tahap 1: lapisan dasar dibekukan dan hanya kepala yang dilatih. Tahap 2: 40 lapisan teratas dibuka (BatchNorm tetap beku) dengan learning rate kecil.

**Gabungan.** Rata-rata probabilitas kedua model.

**Peningkatan akurasi.** Hyperparameter tuning (learning rate dan dropout) dengan grid kecil, dipilih berdasarkan F1 makro validasi. Data uji tidak dipakai untuk memilih apa pun. Selain itu dipakai class weight, ReduceLROnPlateau, dan early stopping.

**Grad-CAM.** Peta panas dihitung dari gradien probabilitas kelas terhadap fitur konvolusi terakhir (`aktivasi_akhir` untuk CNN, `top_activation` untuk EfficientNetB0).

## 4. Hasil dan Analisis

<!-- HASIL:MULAI -->

### Perbandingan model pada data uji

| Model | Akurasi | Precision makro | Recall makro | F1 makro | Parameter | Waktu per foto (ms) |
|---|---|---|---|---|---|---|
| CNN buatan sendiri | 0.9814 | 0.9754 | 0.9788 | 0.9770 | 797.156 | 4.78 |
| EfficientNetB0 (transfer learning) | 0.9860 | 0.9807 | 0.9878 | 0.9841 | 4.054.695 | 8.5 |
| Gabungan (rata-rata probabilitas) | 0.9935 | 0.9897 | 0.9938 | 0.9917 | - | - |

![Perbandingan metrik](results/gambar/perbandingan.png)

### Analisis

- Data uji berisi 1075 foto yang tidak dipakai saat training maupun tuning.
- Model dengan F1 makro tertinggi: **Gabungan (rata-rata probabilitas)** (0.9917).
- Urutan F1 makro: Gabungan (rata-rata probabilitas) (0.9917) > EfficientNetB0 (transfer learning) (0.9841) > CNN buatan sendiri (0.9770).
- Kelas tersulit untuk model terbaik adalah **Damaged** (F1 0.9775, 153 foto uji).
- Kesalahan paling sering: foto **Old** ditebak sebagai **Damaged** (6 foto).
- CNN buatan sendiri: 797.156 parameter, berkas 9.7 MB, 4.78 ms per foto (diukur di Colab, termasuk pembacaan data).
- EfficientNetB0 (transfer learning): 4.054.695 parameter, berkas 33.4 MB, 8.5 ms per foto (diukur di Colab, termasuk pembacaan data).

**Tuning CNN buatan sendiri** (dipilih berdasarkan F1 makro validasi; tiap percobaan hanya training pendek agar cepat, model final dilatih lebih lama dengan pengaturan terbaik)

| Percobaan | Pengaturan | Akurasi val | F1 makro val |
|---|---|---|---|
| 1 | lr=0.001, dropout=0.3 | 0.8344 | 0.8070 |
| 2 | lr=0.001, dropout=0.5 | 0.9079 | 0.8913 |
| 3 | lr=0.0005, dropout=0.3 | 0.8679 | 0.8203 |
| 4 (terpilih) | lr=0.0005, dropout=0.5 | 0.9033 | 0.8930 |

**Tuning EfficientNetB0 (transfer learning)** (dipilih berdasarkan F1 makro validasi; tiap percobaan hanya training pendek agar cepat, model final dilatih lebih lama dengan pengaturan terbaik)

| Percobaan | Pengaturan | Akurasi val | F1 makro val |
|---|---|---|---|
| 1 (terpilih) | lr_tahap2=0.0001, dropout=0.2 | 0.9647 | 0.9605 |
| 2 | lr_tahap2=0.0001, dropout=0.4 | 0.9637 | 0.9596 |
| 3 | lr_tahap2=3e-05, dropout=0.2 | 0.9414 | 0.9354 |
| 4 | lr_tahap2=3e-05, dropout=0.4 | 0.9395 | 0.9340 |

### Confusion matrix

![Confusion matrix](results/gambar/confusion_matrix.png)

### Kurva training

![Kurva training](results/gambar/kurva_latih.png)

### Contoh foto yang salah ditebak

![Contoh salah](results/gambar/contoh_salah.png)

<!-- HASIL:SELESAI -->

## 5. Live Demo

| Item | Tautan |
|---|---|
| **Aplikasi web (Streamlit Community Cloud)** | `https://<nama-app>.streamlit.app` _(diisi setelah deploy)_ |
| **Repositori GitHub** | `https://github.com/kelviin020803/<nama-repositori>` _(diisi setelah push)_ |
| **Aplikasi Flask (lokal)** | `http://localhost:5000` |

Cara deploy sendiri (butuh akun GitHub): lihat [`DEPLOY.md`](DEPLOY.md). Ringkasnya:
1. Buat repositori kosong di GitHub, lalu push seluruh isi folder proyek ini ke branch `main`.
2. Buka [share.streamlit.io](https://share.streamlit.io) → **Create app** → pilih repositori tersebut, branch `main`, file utama `streamlit_app.py`.
3. Setelah build selesai, salin URL `https://<nama-app>.streamlit.app` ke tabel di atas.

Versi Streamlit memakai `src/umum.py`, `models/`, `results/`, dan `contoh_uji/` yang sama dengan versi Flask, serta menyediakan sakelar mode terang/gelap, pilihan model, peta panas Grad-CAM, perbandingan semua model, dan tombol salin ringkasan.
