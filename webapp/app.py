import base64, io, json, random, threading, time, zipfile
from pathlib import Path
import numpy as np
from flask import Flask, Response, jsonify, render_template, request
from PIL import Image, ImageOps

from src.umum import KELAS, buat_model_gradcam, peta_gradcam, keras, tf

ROOT = Path(__file__).resolve().parent.parent
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024  # batas satu permintaan (untuk unggah banyak foto atau ZIP)
BATAS_FOTO = 5 * 1024 * 1024        # satu foto
BATAS_FRAME = 2 * 1024 * 1024       # satu frame kamera
BATAS_BATCH = 100                   # foto per permintaan
BATAS_ZIP_TOTAL = 300 * 1024 * 1024  # total ukuran isi ZIP setelah dibuka
EKSTENSI = {".jpg", ".jpeg", ".jfif", ".png", ".webp", ".bmp"}
LABEL = {"Unripe": "Mentah", "Ripe": "Matang", "Old": "Terlalu matang", "Damaged": "Rusak"}
NAMA_MODEL = {"cnn": "CNN buatan sendiri", "transfer": "Transfer learning (EfficientNetB0)", "gabungan": "Gabungan keduanya"}
AMBANG_YAKIN = 0.55
kunci = threading.Lock()


def muat_semua():
    ada = {}
    for jenis in ("cnn", "transfer"):
        for nama in (jenis, f"{jenis}_sandbox"):  # versi sandbox hanya dipakai kalau model final belum ada
            m, meta = ROOT / "models" / f"{nama}.keras", ROOT / "models" / f"{nama}.meta.json"
            if m.exists() and meta.exists():
                meta = json.load(open(meta))
                model = keras.models.load_model(m)
                ada[jenis] = {"model": model, "meta": meta, "gm": buat_model_gradcam(model, meta["lapisan_gradcam"]),
                              "uji_coba": nama.endswith("_sandbox")}
                break
    return ada


MODEL = muat_semua()


def bangun_daftar_acak():
    """Foto acak hanya diambil dari DATA UJI (tidak dipakai saat training)."""
    split = ROOT / "data" / "split.csv"
    if split.exists():
        import csv
        baris = [(ROOT / r["path"], r["kelas"]) for r in csv.DictReader(open(split)) if r["split"] == "test"]
        ada = [(p, k) for p, k in baris if p.exists()]
        if len(ada) > 100:
            return ada, "data uji lengkap"
    contoh = ROOT / "contoh_uji"
    if contoh.exists():
        d = [(p, k) for k in KELAS for p in sorted((contoh / k).glob("*")) if p.suffix.lower() in EKSTENSI]
        if d:
            return d, "contoh bawaan dari data uji"
    return [], None


DAFTAR_ACAK, SUMBER_ACAK = bangun_daftar_acak()


def pilihan_tersedia():
    p = list(MODEL)
    if len(MODEL) == 2:
        p.append("gabungan")
    return p


def baca_gambar(sumber):
    return ImageOps.exif_transpose(Image.open(sumber)).convert("RGB")


def siapkan(im, ukuran):
    # sama dengan saat training: ke 256 px (ukuran asli dataset), lalu tf.image.resize ke ukuran model
    a = np.asarray(im.resize((256, 256), Image.BILINEAR), dtype=np.uint8)
    return tf.image.resize(a, (ukuran, ukuran)).numpy().round()[None].astype("float32")


def prob_rata(im, pakai):
    """Probabilitas tanpa Grad-CAM (cepat). Dipakai untuk kamera langsung dan banyak foto."""
    with kunci:
        return np.mean([MODEL[j]["model"](siapkan(im, MODEL[j]["meta"]["ukuran"]), training=False).numpy()[0] for j in pakai], axis=0)


def overlay(asli, cam):
    return np.asarray(Image.fromarray((cam * 255).astype("uint8")).resize(asli.size, Image.BICUBIC), dtype=np.float32) / 255


def warnai(asli, c):
    kuning, merah = np.array([242, 193, 78.]), np.array([212, 49, 30.])
    warna = kuning[None, None] * (1 - c[..., None]) + merah[None, None] * c[..., None]
    alpha = (np.clip((c - 0.15) / 0.85, 0, 1) ** 0.8 * 0.78)[..., None]
    gab = np.asarray(asli, dtype=np.float32) * (1 - alpha) + warna * alpha
    return Image.fromarray(gab.astype("uint8"))


def ke_data_url(im, fmt="JPEG", kualitas=86):
    b = io.BytesIO()
    im.save(b, fmt, quality=kualitas) if fmt == "JPEG" else im.save(b, fmt)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(b.getvalue()).decode()


def galat(pesan, kode=400):
    return jsonify({"pesan": pesan}), kode


def ringkas(prob):
    k = int(prob.argmax())
    return {"kelas": KELAS[k], "label": LABEL[KELAS[k]], "yakin": float(prob[k]), "kurang_yakin": bool(prob[k] < AMBANG_YAKIN),
            "prob": {c: float(p) for c, p in zip(KELAS, prob)}}


def ambil_pilihan():
    pilih = request.values.get("model") or pilihan_tersedia()[0]
    return (pilih, list(MODEL) if pilih == "gabungan" else [pilih]) if pilih in pilihan_tersedia() else (None, None)


@app.errorhandler(413)
def terlalu_besar(_):
    return galat("Ukuran unggahan melebihi 60 MB. Kurangi jumlah foto atau perkecil ZIP.", 413)


@app.get("/")
def beranda():
    f = ROOT / "webapp" / "profil.json"
    profil = json.load(open(f, encoding="utf-8")) if f.exists() else {}
    return render_template("index.html", pilihan=[(p, NAMA_MODEL[p]) for p in pilihan_tersedia()], profil=profil)


@app.get("/api/info")
def info():
    hasil, data = ROOT / "results" / "hasil_uji.json", ROOT / "results" / "data_summary.json"
    return jsonify({"data": json.load(open(data)) if data.exists() else None,
                    "pilihan": [{"id": p, "nama": NAMA_MODEL[p]} for p in pilihan_tersedia()],
                    "uji_coba": any(m["uji_coba"] for m in MODEL.values()),
                    "acak": {"jumlah": len(DAFTAR_ACAK), "sumber": SUMBER_ACAK},
                    "hasil": json.load(open(hasil)) if hasil.exists() else None})


@app.get("/kesehatan")
def kesehatan():
    return {"status": "ok", "model": list(MODEL)}


@app.post("/api/prediksi")
def prediksi():
    if not MODEL:
        return galat("Model belum tersedia di server.", 503)
    berkas = request.files.get("foto")
    if berkas is None or berkas.filename == "":
        return galat("Belum ada foto. Pilih atau ambil foto tomat dulu.")
    pilih, pakai = ambil_pilihan()
    if pilih is None:
        return galat("Model yang dipilih tidak tersedia.")
    data = berkas.read(BATAS_FOTO + 1)
    if len(data) > BATAS_FOTO:
        return galat("Ukuran foto melebihi 5 MB. Perkecil foto lalu coba lagi.", 413)
    try:
        im = baca_gambar(io.BytesIO(data))
    except Exception:
        return galat("Berkas tidak bisa dibaca sebagai gambar. Gunakan JPG atau PNG.")
    if min(im.size) < 32:
        return galat("Foto terlalu kecil. Gunakan foto minimal 32 piksel pada sisi terpendek.")

    t0 = time.time()
    with kunci:
        prob = np.mean([MODEL[j]["model"].predict(siapkan(im, MODEL[j]["meta"]["ukuran"]), verbose=0)[0] for j in pakai], axis=0)
        k = int(prob.argmax())
        tampil = im.copy()
        tampil.thumbnail((512, 512))
        peta = np.mean([overlay(tampil, peta_gradcam(MODEL[j]["gm"], siapkan(im, MODEL[j]["meta"]["ukuran"]), k)) for j in pakai], axis=0)
    return jsonify({**ringkas(prob), "model": pilih, "asli": ke_data_url(tampil), "peta": ke_data_url(warnai(tampil, peta)),
                    "ms": int((time.time() - t0) * 1000), "uji_coba": any(MODEL[j]["uji_coba"] for j in pakai)})


@app.post("/api/cepat")
def cepat():
    """Satu frame kamera: hanya probabilitas, tanpa Grad-CAM, agar bisa dipanggil berulang."""
    if not MODEL:
        return galat("Model belum tersedia di server.", 503)
    berkas = request.files.get("foto")
    pilih, pakai = ambil_pilihan()
    if berkas is None or pilih is None:
        return galat("Permintaan tidak lengkap.")
    data = berkas.read(BATAS_FRAME + 1)
    if len(data) > BATAS_FRAME:
        return galat("Frame terlalu besar.", 413)
    try:
        im = baca_gambar(io.BytesIO(data))
    except Exception:
        return galat("Frame tidak bisa dibaca.")
    return jsonify(ringkas(prob_rata(im, pakai)))


def baris_json(d):
    return (json.dumps(d, ensure_ascii=False) + "\n").encode()


def alirkan(item, pilih, pakai, dilewati=0):
    """Proses banyak foto satu per satu dan kirim hasilnya per baris (NDJSON) supaya progres terlihat."""
    def gen():
        yield baris_json({"total": len(item), "dilewati": dilewati})
        mulai, benar, nilai_asli = time.time(), 0, 0
        for nama, baca, asli in item:
            try:
                im = baca_gambar(io.BytesIO(baca()))
                if min(im.size) < 32:
                    raise ValueError("terlalu kecil")
                r = ringkas(prob_rata(im, pakai))
                kecil = im.copy()
                kecil.thumbnail((112, 112))
                baris = {"nama": nama, **r, "mini": ke_data_url(kecil, kualitas=80)}
                if asli:
                    baris.update({"asli": asli, "benar": asli == r["kelas"]})
                    nilai_asli += 1
                    benar += baris["benar"]
            except Exception:
                baris = {"nama": nama, "galat": "Tidak bisa dibaca sebagai gambar"}
            yield baris_json(baris)
        yield baris_json({"selesai": True, "ms": int((time.time() - mulai) * 1000), "model": pilih,
                          "diberi_label": nilai_asli, "benar": benar})
    return Response(gen(), mimetype="application/x-ndjson", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@app.post("/api/batch")
def batch():
    """Banyak foto sekaligus, dan atau satu berkas ZIP berisi foto."""
    if not MODEL:
        return galat("Model belum tersedia di server.", 503)
    pilih, pakai = ambil_pilihan()
    if pilih is None:
        return galat("Model yang dipilih tidak tersedia.")
    item = []
    for f in request.files.getlist("foto"):
        data = f.read(BATAS_FOTO + 1)
        if len(data) <= BATAS_FOTO and Path(f.filename or "").suffix.lower() in EKSTENSI:
            item.append((f.filename, (lambda d=data: d), None))
    arsip = request.files.get("arsip")
    if arsip is not None and arsip.filename:
        data = arsip.read()
        try:
            z = zipfile.ZipFile(io.BytesIO(data))
            layak = [i for i in z.infolist() if not i.is_dir() and not i.filename.startswith("__MACOSX")
                     and not Path(i.filename).name.startswith(".") and Path(i.filename).suffix.lower() in EKSTENSI
                     and 0 < i.file_size <= BATAS_FOTO * 2]
            if sum(i.file_size for i in layak) > BATAS_ZIP_TOTAL:
                return galat("Isi ZIP terlalu besar setelah dibuka (maksimal 300 MB).", 413)
        except zipfile.BadZipFile:
            return galat("Berkas ZIP rusak atau bukan ZIP yang valid.")
        item += [(i.filename, (lambda n=i.filename: z.read(n)), None) for i in layak]
    if not item:
        return galat("Tidak ada foto yang bisa diproses. Gunakan JPG, PNG, atau ZIP berisi foto.")
    dilewati = max(0, len(item) - BATAS_BATCH)
    return alirkan(item[:BATAS_BATCH], pilih, pakai, dilewati)


def ambil_acak(n, kelas):
    kolam = [x for x in DAFTAR_ACAK if not kelas or x[1] == kelas]
    return random.sample(kolam, min(n, len(kolam)))


@app.get("/api/acak")
def acak():
    """Satu foto acak dari data uji beserta label sebenarnya."""
    kelas = request.args.get("kelas", "")
    if kelas and kelas not in KELAS:
        return galat("Kelas tidak dikenal.")
    p = ambil_acak(1, kelas)
    if not p:
        return galat("Dataset belum tersedia di server ini.", 404)
    path, k = p[0]
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return Response(path.read_bytes(), mimetype=mime, headers={"X-Kelas-Asli": k, "X-Nama": path.name, "Cache-Control": "no-store"})


@app.get("/api/batch-acak")
def batch_acak():
    """Beberapa foto acak dari data uji, dinilai sekaligus dan dibandingkan dengan label sebenarnya."""
    if not MODEL:
        return galat("Model belum tersedia di server.", 503)
    pilih, pakai = ambil_pilihan()
    if pilih is None:
        return galat("Model yang dipilih tidak tersedia.")
    kelas = request.args.get("kelas", "")
    if kelas and kelas not in KELAS:
        return galat("Kelas tidak dikenal.")
    try:
        n = min(max(int(request.args.get("n", 10)), 1), 50)
    except ValueError:
        return galat("Jumlah foto tidak valid.")
    p = ambil_acak(n, kelas)
    if not p:
        return galat("Dataset belum tersedia di server ini.", 404)
    return alirkan([(f"{k}/{path.name}", (lambda q=path: q.read_bytes()), k) for path, k in p], pilih, pakai)


if __name__ == "__main__":
    app.run(debug=False, port=5000)
