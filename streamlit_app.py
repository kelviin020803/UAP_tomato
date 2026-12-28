import base64, io, json, random, time
from pathlib import Path

import numpy as np
import streamlit as st
from PIL import Image, ImageOps

from src.umum import KELAS, buat_model_gradcam, peta_gradcam, keras, tf

ROOT = Path(__file__).resolve().parent
LABEL = {"Unripe": "Mentah", "Ripe": "Matang", "Old": "Terlalu matang", "Damaged": "Rusak"}
NAMA_MODEL = {
    "cnn": "CNN buatan sendiri",
    "transfer": "Transfer learning (EfficientNetB0)",
    "gabungan": "Gabungan keduanya",
}
WARNA = {"Unripe": "#2fb450", "Ripe": "#e5392b", "Old": "#f0900a", "Damaged": "#8a8a8e"}
SARAN = {
    "Unripe": "Tomat masih hijau dan keras. Biarkan beberapa hari di suhu ruang.",
    "Ripe": "Warnanya sudah merata. Tomat ini siap dimakan atau dimasak.",
    "Old": "Sudah lewat puncak matangnya. Sebaiknya segera diolah, misalnya dijadikan saus.",
    "Damaged": "Ada bagian yang memar atau busuk. Periksa langsung sebelum dipakai.",
}
AMBANG_YAKIN = 0.55
EKSTENSI = {".jpg", ".jpeg", ".jfif", ".png", ".webp", ".bmp"}


st.set_page_config(page_title="Cek Tomat", layout="wide")

st.markdown("""
<style>
html, body, [class*="css"], .stApp {
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Helvetica Neue", Arial, sans-serif !important;
  -webkit-font-smoothing: antialiased;
  color: #1d1d1f;
}
.stApp {
  background:
    radial-gradient(58% 42% at 8% -4%, rgba(229,57,43,0.09), transparent 72%),
    radial-gradient(52% 40% at 95% 2%, rgba(0,113,227,0.10), transparent 74%),
    radial-gradient(46% 40% at 82% 96%, rgba(245,158,11,0.07), transparent 72%),
    #fff;
}
.block-container { max-width: 1120px; padding-top: 2.2rem; padding-bottom: 3rem; }
h1, h2, h3 { font-weight: 700 !important; letter-spacing: -0.025em !important; color: #1d1d1f !important; }
h1 { font-size: 2.75rem !important; line-height: 1.1 !important; }
h2 { font-size: 1.5rem !important; }
h3 { font-size: 1.1rem !important; }
[data-testid="stSidebar"] { background: #f5f5f7; border-right: 1px solid #e8e8ed; }
[data-testid="stSidebar"] * { font-size: 14px; }
.stButton > button {
  border-radius: 980px; border: 1px solid #d2d2d7; background: #fff; color: #0071e3;
  min-height: 40px; padding: 0.45rem 1.2rem; font-weight: 400;
  transition: background 0.2s, border-color 0.2s, transform 0.2s, box-shadow 0.2s;
}
.stButton > button:hover { background: rgba(0,113,227,0.08); border-color: #0071e3; color: #0071e3; transform: translateY(-1px); box-shadow: 0 4px 12px rgba(0,0,0,0.06); }
.stButton > button:active { transform: scale(0.97); }
.stButton > button[kind="primary"] { background: linear-gradient(180deg, #0077ed, #0071e3); border-color: #0071e3; color: #fff; box-shadow: 0 3px 12px rgba(0,113,227,0.24); }
.stButton > button[kind="primary"]:hover { background: #0077ed; border-color: #0077ed; color: #fff; box-shadow: 0 6px 18px rgba(0,113,227,0.32); }
[data-testid="stRadio"] label { border-radius: 10px; }
[data-testid="stFileUploader"] section {
  border-radius: 16px; border: 1px dashed #d2d2d7; background: #fbfbfd;
}
[data-testid="stImage"] img { border-radius: 16px; }
[data-testid="stMetric"] {
  background: rgba(251,251,253,0.9); border: 1px solid #e8e8ed; border-radius: 14px; padding: 12px 16px;
  transition: transform 0.2s, box-shadow 0.2s;
}
[data-testid="stMetric"]:hover { transform: translateY(-2px); box-shadow: 0 6px 18px rgba(0,0,0,0.06); }
[data-testid="stExpander"] { border: 1px solid #e8e8ed !important; border-radius: 14px; background: #fbfbfd; }
hr { border-color: #e8e8ed; }
</style>
""", unsafe_allow_html=True)


@st.cache_resource(show_spinner="Memuat model...")
def muat_semua():
    ada = {}
    for jenis in ("cnn", "transfer"):
        for nama in (jenis, f"{jenis}_sandbox"):
            m, meta = ROOT / "models" / f"{nama}.keras", ROOT / "models" / f"{nama}.meta.json"
            if m.exists() and meta.exists():
                meta = json.load(open(meta))
                model = keras.models.load_model(m)
                ada[jenis] = {
                    "model": model,
                    "meta": meta,
                    "gm": buat_model_gradcam(model, meta["lapisan_gradcam"]),
                    "uji_coba": nama.endswith("_sandbox"),
                }
                break
    return ada


@st.cache_data(show_spinner=False)
def muat_info():
    hasil = ROOT / "results" / "hasil_uji.json"
    data = ROOT / "results" / "data_summary.json"
    return {
        "hasil": json.load(open(hasil)) if hasil.exists() else None,
        "data": json.load(open(data)) if data.exists() else None,
    }


@st.cache_data(show_spinner=False)
def daftar_acak():
    split = ROOT / "data" / "split.csv"
    if split.exists():
        import csv

        baris = [(str(ROOT / r["path"]), r["kelas"]) for r in csv.DictReader(open(split)) if r["split"] == "test"]
        ada = [(p, k) for p, k in baris if Path(p).exists()]
        if len(ada) > 100:
            return ada, "data uji lengkap"
    contoh = ROOT / "contoh_uji"
    if contoh.exists():
        d = [(str(p), k) for k in KELAS for p in sorted((contoh / k).glob("*")) if p.suffix.lower() in EKSTENSI]
        if d:
            return d, "contoh bawaan dari data uji"
    return [], None


def baca_gambar(sumber):
    return ImageOps.exif_transpose(Image.open(sumber)).convert("RGB")


def siapkan(im, ukuran):
    a = np.asarray(im.resize((256, 256), Image.BILINEAR), dtype=np.uint8)
    return tf.image.resize(a, (ukuran, ukuran)).numpy().round()[None].astype("float32")


def nilai_gambar(im, pakai, model_map):
    t0 = time.time()
    prob = np.mean([model_map[j]["model"].predict(siapkan(im, model_map[j]["meta"]["ukuran"]), verbose=0)[0] for j in pakai], axis=0)
    k = int(prob.argmax())
    tampil = im.copy()
    tampil.thumbnail((512, 512))
    peta = np.mean([overlay(tampil, peta_gradcam(model_map[j]["gm"], siapkan(im, model_map[j]["meta"]["ukuran"]), k)) for j in pakai], axis=0)
    hasil = {
        "kelas": KELAS[k],
        "label": LABEL[KELAS[k]],
        "yakin": float(prob[k]),
        "kurang_yakin": bool(prob[k] < AMBANG_YAKIN),
        "prob": {c: float(p) for c, p in zip(KELAS, prob)},
        "ms": int((time.time() - t0) * 1000),
        "asli": tampil,
        "peta": warnai(tampil, peta),
    }
    return hasil


def overlay(asli_im, cam):
    return np.asarray(Image.fromarray((cam * 255).astype("uint8")).resize(asli_im.size, Image.BICUBIC), dtype=np.float32) / 255


def warnai(asli_im, c):
    kuning, merah = np.array([242, 193, 78.0]), np.array([212, 49, 30.0])
    warna = kuning[None, None] * (1 - c[..., None]) + merah[None, None] * c[..., None]
    alpha = (np.clip((c - 0.15) / 0.85, 0, 1) ** 0.8 * 0.78)[..., None]
    gab = np.asarray(asli_im, dtype=np.float32) * (1 - alpha) + warna * alpha
    return Image.fromarray(gab.astype("uint8"))


def format_persen(x):
    return f"{x * 100:.1f}%"


def reset_hasil():
    for k in ["foto_bytes", "foto_nama", "kelas_asli", "hasil_cache_key"]:
        st.session_state.pop(k, None)
    st.session_state["uploader_key"] = st.session_state.get("uploader_key", 0) + 1
    st.rerun()


MODEL = muat_semua()
INFO = muat_info()
DAFTAR, SUMBER = daftar_acak()

st.markdown('<p style="color:#bf4800;font-size:12px;font-weight:600;letter-spacing:0.08em;text-transform:uppercase;margin-bottom:6px;">Ujian Akhir Praktikum &middot; Machine Learning</p>', unsafe_allow_html=True)
st.title("Kematangan tomat, jelas dari satu foto.")
st.caption("Unggah foto satu tomat untuk mengetahui apakah tomat itu mentah, matang, terlalu matang, atau rusak. Penilaian dibuat oleh model klasifikasi citra yang dilatih dengan 7.164 foto tomat, lengkap dengan peta panas Grad-CAM.")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Foto setelah dibersihkan", "7.164")
m2.metric("Kelas kematangan", "4")
m3.metric("Pilihan model", "3")
m4.metric("Akurasi uji (gabungan)", "99,35%")

if not MODEL:
    st.error("Model belum tersedia. Pastikan folder models/ berisi file model .keras dan .meta.json.")
    st.stop()

pilihan = list(MODEL.keys())
if len(MODEL) == 2:
    pilihan.append("gabungan")

with st.sidebar:
    st.header("Pengaturan")
    model_pilih = st.radio("Model", pilihan, format_func=lambda x: NAMA_MODEL.get(x, x), index=len(pilihan) - 1)
    st.divider()
    st.subheader("Sumber foto")
    sumber = st.radio("Pilih sumber", ["Unggah foto", "Contoh acak (data uji)"], label_visibility="collapsed")
    if sumber == "Contoh acak (data uji)":
        kelas_filter = st.selectbox("Kelas contoh", ["(Semua)"] + KELAS, format_func=lambda x: {"(Semua)": "Semua kelas", **LABEL}.get(x, x))
        if st.button("Ambil contoh acak", use_container_width=True):
            kolam = [(p, k) for p, k in DAFTAR if kelas_filter == "(Semua)" or k == kelas_filter]
            if kolam:
                p, k = random.choice(kolam)
                st.session_state["foto_bytes"] = Path(p).read_bytes()
                st.session_state["foto_nama"] = Path(p).name
                st.session_state["kelas_asli"] = k
            else:
                st.warning("Contoh tidak tersedia.")
    st.divider()
    if st.button("Reset", use_container_width=True):
        reset_hasil()
    st.caption("Tip: ganti model setelah foto dipilih untuk melihat hasilnya ikut berubah.")

kol1, kol2 = st.columns([1.05, 1])

with kol1:
    st.subheader("Foto")
    uploader_key = f"uploader_{st.session_state.get('uploader_key', 0)}"
    unggah = st.file_uploader("Unggah foto tomat (JPG/PNG)", type=["jpg", "jpeg", "png", "webp", "bmp"], label_visibility="collapsed", key=uploader_key)
    if unggah is not None:
        st.session_state["foto_bytes"] = unggah.getvalue()
        st.session_state["foto_nama"] = unggah.name
        st.session_state["kelas_asli"] = None

    if "foto_bytes" in st.session_state:
        im = baca_gambar(io.BytesIO(st.session_state["foto_bytes"]))
        st.image(im, caption=st.session_state.get("foto_nama", "foto"), use_container_width=True)
        kelas_asli = st.session_state.get("kelas_asli")
        if kelas_asli:
            st.info(f"Label sebenarnya (dari data uji): **{LABEL.get(kelas_asli, kelas_asli)}**")
    else:
        im = None
        st.info("Unggah foto tomat atau ambil contoh acak dari sidebar.")

with kol2:
    st.subheader("Hasil penilaian")
    if im is None:
        st.write("Belum ada foto.")
    else:
        pakai = list(MODEL.keys()) if model_pilih == "gabungan" else [model_pilih]
        hasil = nilai_gambar(im, pakai, MODEL)
        st.markdown(f"## {hasil['label']}")
        st.write(f"Keyakinan: **{format_persen(hasil['yakin'])}** · Model: **{NAMA_MODEL.get(model_pilih, model_pilih)}** · Waktu: **{hasil['ms']} ms**")

        if hasil["kurang_yakin"]:
            st.warning("Model kurang yakin. Coba foto satu tomat saja, dengan cahaya cukup dan latar polos.")

        # bar probabilitas
        for k in KELAS:
            p = hasil["prob"][k]
            st.write(f"{LABEL[k]}")
            st.progress(min(max(p, 0.0), 1.0), text=f"{format_persen(p)}")

        st.write(f"**Saran:** {SARAN[hasil['kelas']]}")

        kelas_asli = st.session_state.get("kelas_asli")
        if kelas_asli:
            benar = kelas_asli == hasil["kelas"]
            if benar:
                st.success(f"Tebakan cocok dengan label sebenarnya ({LABEL[kelas_asli]}).")
            else:
                st.error(f"Tebakan berbeda dari label sebenarnya ({LABEL[kelas_asli]}).")

        with st.expander("Lihat Grad-CAM (area yang diperhatikan model)"):
            c1, c2 = st.columns(2)
            c1.image(hasil["asli"], caption="Foto", use_container_width=True)
            c2.image(hasil["peta"], caption="Grad-CAM (overlay)", use_container_width=True)
            st.caption("Area kuning/merah adalah bagian yang paling memengaruhi keputusan model.")

        # fitur kreatif: bandingkan semua model
        with st.expander("Bandingkan semua model pada foto ini"):
            if len(pilihan) < 2:
                st.write("Hanya satu model tersedia.")
            else:
                rows = []
                for m in pilihan:
                    pakai_m = list(MODEL.keys()) if m == "gabungan" else [m]
                    h = nilai_gambar(im, pakai_m, MODEL)
                    rows.append({"Model": NAMA_MODEL.get(m, m), "Penilaian": h["label"], "Keyakinan": format_persen(h["yakin"]), "Waktu (ms)": h["ms"]})
                st.table(rows)
                st.caption("Perbedaan kecil antar model tidak selalu berarti satu model lebih benar.")

        # ringkasan salin
        ringkasan = [
            "Hasil Cek Tomat",
            f"Penilaian: {hasil['label']}",
            f"Keyakinan: {format_persen(hasil['yakin'])}",
            f"Model: {NAMA_MODEL.get(model_pilih, model_pilih)}",
            f"Waktu: {hasil['ms']} ms",
        ] + [f"- {LABEL[k]}: {format_persen(hasil['prob'][k])}" for k in KELAS]
        if kelas_asli:
            ringkasan.append(f"Label sebenarnya: {LABEL[kelas_asli]}")
        st.text_area("Ringkasan (bisa disalin)", "\n".join(ringkasan), height=180)

st.divider()
with st.expander("Info dataset & hasil evaluasi"):
    if INFO.get("data"):
        d = INFO["data"]
        st.write(f"Total foto (bersih): {d.get('total_bersih', '-')}")
        st.write("Jumlah per kelas:", d.get("per_kelas", {}))
    else:
        st.write("Ringkasan data tidak tersedia.")
    if INFO.get("hasil"):
        h = INFO["hasil"].get("model", {})
        if h:
            rows = []
            for k, v in h.items():
                rows.append({
                    "Model": k,
                    "Akurasi": v.get("akurasi"),
                    "F1 makro": v.get("f1_makro"),
                    "Precision makro": v.get("precision_makro"),
                    "Recall makro": v.get("recall_makro"),
                })
            st.dataframe(rows, use_container_width=True)
    else:
        st.write("Hasil evaluasi belum tersedia.")

st.caption("Catatan: model dilatih pada foto satu tomat dengan latar sederhana. Hasil bersifat perkiraan.")
