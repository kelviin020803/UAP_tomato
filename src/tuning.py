"""Cari hyperparameter sederhana (grid kecil) berdasarkan F1 makro validasi, lalu latih final dengan yang terbaik.
  python -m src.tuning --model cnn --ukuran 128
  python -m src.tuning --model transfer --ukuran 224
"""
import argparse, itertools, json, shutil
from pathlib import Path
from src.latih import jalankan

a = argparse.ArgumentParser()
a.add_argument("--model", choices=["cnn", "transfer"], required=True)
a.add_argument("--ukuran", type=int, default=128)
a.add_argument("--per-kelas", type=int, default=None)
a.add_argument("--tanpa-pretrained", action="store_true")
a = a.parse_args()

if a.model == "cnn":
    grid = [dict(lr=lr, dropout=d) for lr, d in itertools.product([1e-3, 5e-4], [0.3, 0.5])]
    pendek = dict(epoch=10, sabar=4)
    final = dict(epoch=40, sabar=7)
else:
    grid = [dict(lr_tahap2=lr, dropout=d) for lr, d in itertools.product([1e-4, 3e-5], [0.2, 0.4])]
    pendek = dict(epoch=3, epoch_tahap2=4, sabar=3)
    final = dict(epoch=5, epoch_tahap2=15, sabar=5)

uji = []
for i, cfg in enumerate(grid):
    nama = f"{a.model}_tuning{i}"
    h = jalankan(a.model, a.ukuran, per_kelas=a.per_kelas, pretrained=not a.tanpa_pretrained, nama=nama, **cfg, **pendek)
    uji.append({**cfg, **h})
    for f in [f"models/{nama}.keras", f"models/{nama}.meta.json"]:
        Path(f).unlink(missing_ok=True)
terbaik = max(uji, key=lambda r: r["val_f1_makro"])
json.dump({"model": a.model, "percobaan": uji, "terbaik": terbaik}, open(f"results/tuning_{a.model}.json", "w"), indent=2)
print("terbaik:", terbaik)
cfg = {k: v for k, v in terbaik.items() if k in ("lr", "lr_tahap2", "dropout")}
jalankan(a.model, a.ukuran, per_kelas=a.per_kelas, pretrained=not a.tanpa_pretrained, **cfg, **final)
