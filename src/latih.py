"""Latih satu model (cnn atau transfer). Contoh:
  python src/latih.py --model cnn --ukuran 128 --epoch 40
  python src/latih.py --model transfer --ukuran 224 --epoch 5 --epoch-tahap2 12
"""
import argparse, json, time
from pathlib import Path
import numpy as np
from sklearn.metrics import f1_score
from sklearn.utils.class_weight import compute_class_weight
from src.umum import *

Path("models").mkdir(exist_ok=True)
Path("results").mkdir(exist_ok=True)


class CatatRiwayat(keras.callbacks.Callback):
    """Simpan riwayat tiap epoch ke json supaya tidak hilang kalau proses berhenti."""
    def __init__(self, berkas, batas_detik=None):
        super().__init__()
        self.berkas, self.batas, self.mulai = Path(berkas), batas_detik, time.time()
        self.riwayat = json.load(open(berkas)) if self.berkas.exists() else []

    def on_epoch_end(self, epoch, logs=None):
        self.riwayat.append({k: float(v) for k, v in logs.items()})
        json.dump(self.riwayat, open(self.berkas, "w"))
        if self.batas and time.time() - self.mulai > self.batas:
            self.model.stop_training = True


def _kompilasi(model, lr):
    model.compile(optimizer=keras.optimizers.Adam(lr),
                  loss="sparse_categorical_crossentropy", metrics=["accuracy"])


def _callback(nama, batas, sabar):
    return [keras.callbacks.ModelCheckpoint(f"models/{nama}.keras", monitor="val_loss", save_best_only=True),
            keras.callbacks.EarlyStopping(monitor="val_loss", patience=sabar, restore_best_weights=True),
            keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=max(1, sabar // 2)),
            CatatRiwayat(f"results/riwayat_{nama}.json", batas)]


def jalankan(model_jenis, ukuran=128, epoch=30, epoch_tahap2=10, lr=1e-3, lr_tahap2=1e-4, dropout=0.3,
             batch=32, per_kelas=None, pretrained=True, lanjut=False, batas_detik=None, nama=None, sabar=6):
    keras.utils.set_random_seed(SEED)
    nama = nama or model_jenis
    df = muat_split(per_kelas)
    ds_latih = buat_dataset(df[df.split == "train"], ukuran, batch, acak=True)
    ds_val = buat_dataset(df[df.split == "val"], ukuran, batch)
    bobot = compute_class_weight("balanced", classes=np.arange(len(KELAS)),
                                 y=df[df.split == "train"]["kelas"].map(KELAS.index))
    bobot = dict(enumerate(bobot))

    awal = 0
    if model_jenis == "cnn":
        if lanjut and Path(f"models/{nama}.keras").exists():
            model = keras.models.load_model(f"models/{nama}.keras")
            awal = len(json.load(open(f"results/riwayat_{nama}.json")))
        else:
            Path(f"results/riwayat_{nama}.json").unlink(missing_ok=True)
            model, _ = bangun_cnn(ukuran, dropout)
            _kompilasi(model, lr)
        model.fit(ds_latih, validation_data=ds_val, epochs=epoch, initial_epoch=awal,
                  class_weight=bobot, shuffle=False, callbacks=_callback(nama, batas_detik, sabar), verbose=2)
    else:
        Path(f"results/riwayat_{nama}.json").unlink(missing_ok=True)
        model, dasar = bangun_transfer(ukuran, dropout, pretrained)
        # tahap 1: dasar dibekukan, hanya kepala baru yang dilatih
        dasar.trainable = False
        _kompilasi(model, lr)
        model.fit(ds_latih, validation_data=ds_val, epochs=epoch, class_weight=bobot,
                  callbacks=_callback(nama, batas_detik, sabar), verbose=2)
        # tahap 2: buka ~40 lapisan teratas (BatchNorm tetap beku), lr kecil
        dasar.trainable = True
        for l in dasar.layers[:-40]:
            l.trainable = False
        for l in dasar.layers:
            if isinstance(l, layers.BatchNormalization):
                l.trainable = False
        _kompilasi(model, lr_tahap2)
        model.fit(ds_latih, validation_data=ds_val, epochs=epoch + epoch_tahap2, initial_epoch=epoch,
                  class_weight=bobot, shuffle=False, callbacks=_callback(nama, batas_detik, sabar), verbose=2)

    model = keras.models.load_model(f"models/{nama}.keras")  # bobot terbaik menurut val_loss
    p = model.predict(ds_val, verbose=0)
    y = df[df.split == "val"]["kelas"].map(KELAS.index).values
    hasil = {"val_acc": float((p.argmax(1) == y).mean()), "val_f1_makro": float(f1_score(y, p.argmax(1), average="macro"))}
    meta = {"nama": nama, "jenis": model_jenis, "ukuran": ukuran, "kelas": KELAS,
            "lapisan_gradcam": LAPISAN_GRADCAM[model_jenis], "pretrained": bool(pretrained) if model_jenis == "transfer" else False,
            "hyperparameter": {"lr": lr, "lr_tahap2": lr_tahap2 if model_jenis == "transfer" else None,
                               "dropout": dropout, "batch": batch, "epoch": epoch,
                               "epoch_tahap2": epoch_tahap2 if model_jenis == "transfer" else None},
            "hasil_val": hasil, "uji_cepat": bool(per_kelas)}
    json.dump(meta, open(f"models/{nama}.meta.json", "w"), indent=2)
    print("selesai", nama, hasil)
    return hasil


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--model", choices=["cnn", "transfer"], required=True)
    a.add_argument("--ukuran", type=int, default=128)
    a.add_argument("--epoch", type=int, default=30)
    a.add_argument("--epoch-tahap2", type=int, default=10)
    a.add_argument("--lr", type=float, default=1e-3)
    a.add_argument("--lr-tahap2", type=float, default=1e-4)
    a.add_argument("--dropout", type=float, default=0.3)
    a.add_argument("--batch", type=int, default=32)
    a.add_argument("--per-kelas", type=int, default=None, help="batasi data per kelas (uji cepat)")
    a.add_argument("--tanpa-pretrained", action="store_true")
    a.add_argument("--lanjut", action="store_true")
    a.add_argument("--batas-detik", type=int, default=None)
    a.add_argument("--nama", default=None)
    a = a.parse_args()
    jalankan(a.model, a.ukuran, a.epoch, a.epoch_tahap2, a.lr, a.lr_tahap2, a.dropout, a.batch, a.per_kelas,
             not a.tanpa_pretrained, a.lanjut, a.batas_detik, a.nama)
