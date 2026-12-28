"""Evaluasi akhir di data UJI (dipakai sekali). Hasil: results/hasil_uji.json + grafik."""
import json, time
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
from src.umum import *

WARNA = {"tinta": "#16271C", "merah": "#D4311E", "daun": "#86AE35", "kertas": "#E4EADC", "pudar": "#4C5C50"}
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": WARNA["tinta"], "axes.labelcolor": WARNA["tinta"],
                     "text.color": WARNA["tinta"], "xtick.color": WARNA["tinta"], "ytick.color": WARNA["tinta"],
                     "figure.facecolor": WARNA["kertas"], "axes.facecolor": "#F2F5EC", "axes.spines.top": False,
                     "axes.spines.right": False})
Path("results/gambar").mkdir(parents=True, exist_ok=True)

df = muat_split()
uji = df[df.split == "test"].reset_index(drop=True)
y = uji["kelas"].map(KELAS.index).values

# model yang ditemukan di folder models/ (abaikan berkas tuning/uji)
ditemukan = {}
for jenis in ["cnn", "transfer"]:
    for nama in [jenis, f"{jenis}_sandbox"]:
        if Path(f"models/{nama}.keras").exists():
            ditemukan[jenis] = nama
            break

prob, info = {}, {}
for jenis, nama in ditemukan.items():
    meta = json.load(open(f"models/{nama}.meta.json"))
    model = keras.models.load_model(f"models/{nama}.keras")
    ds = buat_dataset(uji, meta["ukuran"], 32)
    t0 = time.time()
    prob[jenis] = model.predict(ds, verbose=0)
    info[jenis] = {"nama_berkas": nama, "ukuran_gambar": meta["ukuran"], "parameter": int(model.count_params()),
                   "ukuran_mb": round(Path(f"models/{nama}.keras").stat().st_size / 1e6, 1),
                   "ms_per_gambar": round((time.time() - t0) / len(uji) * 1000, 2),
                   "uji_cepat": meta.get("uji_cepat", False)}
if len(prob) == 2:
    prob["gabungan"] = (prob["cnn"] + prob["transfer"]) / 2
    info["gabungan"] = {"nama_berkas": "rata-rata probabilitas cnn dan transfer"}

hasil = {"jumlah_uji": int(len(uji)), "kelas": KELAS, "model": {}}
for jenis, p in prob.items():
    pred = p.argmax(1)
    pr, rc, f1, sup = precision_recall_fscore_support(y, pred, labels=range(len(KELAS)), zero_division=0)
    hasil["model"][jenis] = {
        **info[jenis], "akurasi": float(accuracy_score(y, pred)),
        "precision_makro": float(pr.mean()), "recall_makro": float(rc.mean()), "f1_makro": float(f1.mean()),
        "per_kelas": {k: {"precision": float(pr[i]), "recall": float(rc[i]), "f1": float(f1[i]), "jumlah": int(sup[i])}
                      for i, k in enumerate(KELAS)},
        "confusion_matrix": confusion_matrix(y, pred, labels=range(len(KELAS))).tolist()}
json.dump(hasil, open("results/hasil_uji.json", "w"), indent=2)

# --- grafik ---
nama_tampil = {"cnn": "CNN buatan sendiri", "transfer": "EfficientNetB0 (transfer)", "gabungan": "Gabungan keduanya"}
n = len(prob)
fig, ax = plt.subplots(1, n, figsize=(4.6 * n, 4.4), squeeze=False)
for a_, (jenis, p) in zip(ax[0], prob.items()):
    cm = np.array(hasil["model"][jenis]["confusion_matrix"])
    a_.imshow(cm / cm.sum(1, keepdims=True), cmap=matplotlib.colors.LinearSegmentedColormap.from_list("t", ["#F2F5EC", WARNA["merah"]]), vmin=0, vmax=1)
    for i in range(4):
        for j in range(4):
            a_.text(j, i, cm[i, j], ha="center", va="center", color="white" if cm[i, j] / cm[i].sum() > .5 else WARNA["tinta"])
    a_.set_xticks(range(4), KELAS, rotation=30); a_.set_yticks(range(4), KELAS)
    a_.set_xlabel("Prediksi"); a_.set_ylabel("Sebenarnya"); a_.set_title(nama_tampil[jenis], fontsize=11)
plt.tight_layout(); plt.savefig("results/gambar/confusion_matrix.png", dpi=150); plt.close()

fig, ax = plt.subplots(1, 2, figsize=(9, 3.6))
for jenis in ditemukan:
    r = json.load(open(f"results/riwayat_{ditemukan[jenis]}.json"))
    ax[0].plot([e["loss"] for e in r], label=f"{nama_tampil[jenis]} (latih)")
    ax[0].plot([e["val_loss"] for e in r], "--", label=f"{nama_tampil[jenis]} (val)")
    ax[1].plot([e["accuracy"] for e in r]); ax[1].plot([e["val_accuracy"] for e in r], "--")
ax[0].set_title("Loss"); ax[1].set_title("Akurasi"); ax[0].set_xlabel("Epoch"); ax[1].set_xlabel("Epoch")
ax[0].legend(fontsize=7); plt.tight_layout(); plt.savefig("results/gambar/kurva_latih.png", dpi=150); plt.close()

fig, ax = plt.subplots(figsize=(6.5, 3.6))
metrik = ["akurasi", "precision_makro", "recall_makro", "f1_makro"]
lebar = 0.8 / n
for i, (jenis, _) in enumerate(prob.items()):
    v = [hasil["model"][jenis][m] for m in metrik]
    b = ax.bar(np.arange(4) + i * lebar, v, lebar, label=nama_tampil[jenis], color=[WARNA["daun"], WARNA["merah"], WARNA["tinta"]][i])
    ax.bar_label(b, fmt="%.3f", fontsize=7)
ax.set_xticks(np.arange(4) + lebar * (n - 1) / 2, ["Akurasi", "Precision", "Recall", "F1"])
ax.set_ylim(0, 1.08); ax.legend(fontsize=8); plt.tight_layout(); plt.savefig("results/gambar/perbandingan.png", dpi=150); plt.close()

# contoh kesalahan model terbaik
terbaik = max(hasil["model"], key=lambda k: hasil["model"][k]["f1_makro"])
salah = np.where(prob[terbaik].argmax(1) != y)[0][:8]
if len(salah):
    from PIL import Image
    fig, ax = plt.subplots(2, 4, figsize=(8, 4.4), squeeze=False)
    for a_ in ax.ravel(): a_.axis("off")
    for a_, i in zip(ax.ravel(), salah):
        a_.imshow(Image.open(uji.path[i]).convert("RGB"))
        a_.set_title(f"asli {KELAS[y[i]]}\ntebakan {KELAS[prob[terbaik][i].argmax()]}", fontsize=8)
    plt.tight_layout(); plt.savefig("results/gambar/contoh_salah.png", dpi=150); plt.close()
print(json.dumps({k: {m: round(v[m], 4) for m in metrik} for k, v in hasil["model"].items()}, indent=1))
