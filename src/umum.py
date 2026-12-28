"""Bagian yang dipakai bersama: data, arsitektur model, Grad-CAM."""
import os
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import numpy as np
import tensorflow as tf
import keras
from keras import layers

KELAS = ["Unripe", "Ripe", "Old", "Damaged"]  # dari mentah sampai rusak
SEED = 42


# ---------- data ----------
def muat_split(per_kelas=None):
    import pandas as pd
    df = pd.read_csv("data/split.csv")
    if per_kelas:  # dipakai untuk uji cepat saja
        df = df.groupby(["split", "kelas"]).head(per_kelas).reset_index(drop=True)
    return df


def _baca(path, label, ukuran):
    g = tf.io.decode_image(tf.io.read_file(path), channels=3, expand_animations=False)
    g = tf.image.resize(g, (ukuran, ukuran))
    return tf.cast(tf.round(g), tf.uint8), label


def buat_dataset(df, ukuran, batch, acak=False):
    label = df["kelas"].map(KELAS.index).values.astype("int32")
    ds = tf.data.Dataset.from_tensor_slices((df["path"].values, label))
    ds = ds.map(lambda p, l: _baca(p, l, ukuran), num_parallel_calls=tf.data.AUTOTUNE).cache()
    if acak:
        ds = ds.shuffle(len(df), seed=SEED, reshuffle_each_iteration=True)
    ds = ds.batch(batch).map(lambda x, y: (tf.cast(x, tf.float32), y))
    return ds.prefetch(tf.data.AUTOTUNE)


# ---------- model ----------
def _augmentasi():
    # hanya aktif saat training. Warna tidak diubah ekstrem karena warna = penanda kematangan.
    return keras.Sequential([
        layers.RandomFlip("horizontal_and_vertical"),
        layers.RandomRotation(0.06),
        layers.RandomZoom(0.1),
        layers.RandomBrightness(0.1, value_range=(0, 255)),
        layers.RandomContrast(0.1),
    ], name="augmentasi")


def bangun_cnn(ukuran, dropout=0.3):
    """CNN buatan sendiri: 4 blok konvolusi + batch norm, lalu global pooling."""
    inp = keras.Input((ukuran, ukuran, 3))
    x = _augmentasi()(inp)
    x = layers.Rescaling(1 / 255)(x)
    # (jumlah filter, jumlah konvolusi, pakai pooling)
    for i, (f, n, pool) in enumerate([(32, 1, True), (64, 1, True), (128, 2, True), (192, 2, False)]):
        for j in range(n):
            x = layers.Conv2D(f, 3, padding="same", use_bias=False)(x)
            x = layers.BatchNormalization()(x)
            nama = "aktivasi_akhir" if (i == 3 and j == n - 1) else None
            x = layers.Activation("relu", name=nama)(x)
        if pool:
            x = layers.MaxPooling2D()(x)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dropout(dropout)(x)
    out = layers.Dense(len(KELAS), activation="softmax")(x)
    return keras.Model(inp, out, name="cnn_sendiri"), None


def bangun_transfer(ukuran, dropout=0.3, pretrained=True):
    """EfficientNetB0 (ImageNet) + kepala klasifikasi baru. Input 0-255, normalisasi ada di dalam model."""
    inp = keras.Input((ukuran, ukuran, 3))
    x = _augmentasi()(inp)
    dasar = keras.applications.EfficientNetB0(include_top=False, weights="imagenet" if pretrained else None,
                                              input_tensor=x)
    x = layers.GlobalAveragePooling2D()(dasar.output)
    x = layers.Dropout(dropout)(x)
    out = layers.Dense(len(KELAS), activation="softmax")(x)
    return keras.Model(inp, out, name="efficientnetb0_transfer"), dasar


LAPISAN_GRADCAM = {"cnn": "aktivasi_akhir", "transfer": "top_activation"}


# ---------- Grad-CAM ----------
def buat_model_gradcam(model, nama_lapisan):
    return keras.Model(model.inputs, [model.get_layer(nama_lapisan).output, model.output])


def peta_gradcam(gm, x, indeks=None):
    """x: batch (1,H,W,3) skala 0-255. Mengembalikan peta 2D bernilai 0..1."""
    with tf.GradientTape() as tape:
        fitur, prob = gm([x], training=False)
        if indeks is None:
            indeks = int(tf.argmax(prob[0]))
        skor = prob[:, indeks]
    g = tape.gradient(skor, fitur)
    bobot = tf.reduce_mean(g, axis=(1, 2))
    cam = tf.nn.relu(tf.reduce_sum(fitur * bobot[:, None, None, :], axis=-1))[0].numpy()
    return cam / (cam.max() + 1e-8)


def prediksi(model, ds):
    p = model.predict(ds, verbose=0)
    return p
