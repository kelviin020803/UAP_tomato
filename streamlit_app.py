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

TEMA = {
    "terang": {
        "skema": "light",
        "ink": "#1d1d1f", "abu": "#6e6e73", "abu-tua": "#424245",
        "permukaan": "#ffffff", "latar": "#f5f5f7", "kartu": "#fbfbfd",
        "garis": "#d2d2d7", "garis-halus": "#e8e8ed",
        "biru": "#0071e3", "biru-2": "#0077ed", "biru-soft": "rgba(0,113,227,0.10)",
        "bayang": "rgba(0,0,0,0.07)",
        "cahaya": "radial-gradient(58% 42% at 8% -4%, rgba(229,57,43,0.08), transparent 72%), radial-gradient(52% 40% at 95% 2%, rgba(0,113,227,0.09), transparent 74%), radial-gradient(46% 40% at 82% 96%, rgba(245,158,11,0.06), transparent 72%)",
        "alerta_info": "rgba(0,113,227,0.08)", "alerta_warn": "#fff7e6",
        "alerta_ok": "rgba(47,180,80,0.10)", "alerta_galat": "#fff1f0",
    },
    "gelap": {
        "skema": "dark",
        "ink": "#f5f5f7", "abu": "#98989d", "abu-tua": "#d2d2d7",
        "permukaan": "#161617", "latar": "#1c1c1e", "kartu": "#242426",
        "garis": "#3a3a3c", "garis-halus": "#2c2c2e",
        "biru": "#2997ff", "biru-2": "#47a6ff", "biru-soft": "rgba(41,151,255,0.16)",
        "bayang": "rgba(0,0,0,0.45)",
        "cahaya": "radial-gradient(58% 42% at 8% -4%, rgba(229,57,43,0.13), transparent 72%), radial-gradient(52% 40% at 95% 2%, rgba(41,151,255,0.14), transparent 74%), radial-gradient(46% 40% at 82% 96%, rgba(245,158,11,0.09), transparent 72%)",
        "alerta_info": "rgba(41,151,255,0.14)", "alerta_warn": "rgba(255,159,10,0.14)",
        "alerta_ok": "rgba(48,209,88,0.14)", "alerta_galat": "rgba(255,69,58,0.14)",
    },
}


def suntik_css(nama_tema):
    t = TEMA[nama_tema]
    st.markdown(f"""
<style>
:root, .stApp {{
  --ink: {t['ink']}; --abu: {t['abu']}; --abu-tua: {t['abu-tua']};
  --permukaan: {t['permukaan']}; --latar: {t['latar']}; --kartu: {t['kartu']};
  --garis: {t['garis']}; --garis-halus: {t['garis-halus']};
  --biru: {t['biru']}; --biru-2: {t['biru-2']}; --biru-soft: {t['biru-soft']};
  --bayang: {t['bayang']};
  --background-color: {t['permukaan']};
  --secondary-background-color: {t['latar']};
  --text-color: {t['ink']};
  --primary-color: {t['biru']};
  color-scheme: {t['skema']};
}}
html, body, [class*="css"], .stApp {{
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Helvetica Neue", Arial, sans-serif !important;
  -webkit-font-smoothing: antialiased;
  color: var(--ink) !important;
}}
.stApp {{ background: {t['cahaya']}, var(--permukaan) !important; }}
[data-testid="stHeader"] {{ background: transparent !important; }}
.block-container {{ max-width: 1120px; padding-top: 2.2rem; padding-bottom: 3rem; }}
h1, h2, h3, h4, h5, h6 {{ font-weight: 700 !important; letter-spacing: -0.025em !important; color: var(--ink) !important; }}
h1 {{ font-size: 2.75rem !important; line-height: 1.1 !important; }}
h2 {{ font-size: 1.5rem !important; }}
h3 {{ font-size: 1.1rem !important; }}
p, label, li, span, div, small, th, td {{ color: var(--ink); }}
.stCaption, [data-testid="stCaptionContainer"] p, small {{ color: var(--abu) !important; }}
a {{ color: var(--biru) !important; }}
hr {{ border-color: var(--garis-halus) !important; }}
[data-testid="stSidebar"] {{
  background: var(--latar) !important;
  border-right: 1px solid var(--garis-halus) !important;
}}
[data-testid="stSidebar"] * {{ font-size: 14px; color: var(--ink); }}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{ color: var(--abu) !important; }}

.stButton > button {{
  border-radius: 980px !important; border: 1px solid var(--garis) !important;
  background: var(--permukaan) !important; color: var(--biru) !important;
  min-height: 40px; padding: 0.45rem 1.2rem; font-weight: 400 !important;
  transition: background 0.2s, border-color 0.2s, transform 0.2s, box-shadow 0.2s;
}}
.stButton > button:hover {{
  background: var(--biru-soft) !important; border-color: var(--biru) !important;
  color: var(--biru) !important; transform: translateY(-1px);
  box-shadow: 0 4px 12px var(--bayang);
}}
.stButton > button:active {{ transform: scale(0.97); }}
.stButton > button[kind="primary"], .stButton > button[data-testid="stBaseButton-primary"] {{
  background: linear-gradient(180deg, var(--biru-2), var(--biru)) !important;
  border-color: var(--biru) !important; color: #fff !important;
  box-shadow: 0 3px 12px var(--biru-soft);
}}
.stButton > button[kind="primary"]:hover {{ background: var(--biru-2) !important; color: #fff !important; box-shadow: 0 6px 18px var(--biru-soft); }}

[data-testid="stRadio"] label, [data-testid="stSelectbox"] > div,
[data-testid="stTextArea"] textarea, [data-testid="stFileUploader"] section,
[data-testid="stExpander"], [data-testid="stMetric"], [data-testid="stAlert"] {{
  background: var(--kartu) !important;
  border-color: var(--garis-halus) !important;
  color: var(--ink) !important;
  border-radius: 14px !important;
}}
[data-testid="stFileUploader"] section {{ border: 1px dashed var(--garis) !important; }}
[data-testid="stRadio"] label p, [data-testid="stSelectbox"] span, [data-testid="stTextArea"] textarea,
[data-testid="stFileUploader"] span, [data-testid="stFileUploader"] small {{ color: var(--ink) !important; }}
[data-testid="stMetric"] label, [data-testid="stMetricLabel"] {{ color: var(--abu) !important; }}
[data-testid="stMetric"] [data-testid="stMetricValue"] {{ color: var(--ink) !important; }}
[data-testid="stMetric"] {{ transition: transform 0.2s, box-shadow 0.2s; }}
[data-testid="stMetric"]:hover {{ transform: translateY(-2px); box-shadow: 0 6px 18px var(--bayang); }}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary p {{ color: var(--ink) !important; }}
[data-testid="stImage"] img {{ border-radius: 16px; }}
.stProgress > div > div > div > div {{ background: linear-gradient(90deg, var(--biru), var(--biru-2)) !important; border-radius: 980px; }}
[data-testid="stTable"], table {{ color: var(--ink) !important; border-color: var(--garis-halus) !important; }}
thead th {{ background: var(--latar) !important; color: var(--abu-tua) !important; }}
tbody tr:nth-child(even) {{ background: var(--kartu) !important; }}
tbody td, tbody th {{ border-color: var(--garis-halus) !important; }}
[data-testid="stAlert"] {{ background: transparent !important; border: 1px solid var(--garis-halus) !important; border-radius: 12px !important; overflow: hidden; padding: 0 !important; }}
[data-testid^="stAlertContent"] {{ padding: 0.7rem 1rem !important; color: var(--ink) !important; border-left: 3px solid var(--biru) !important; }}
[data-testid="stAlertContentInfo"] {{ background: {t['alerta_info']} !important; }}
[data-testid="stAlertContentWarning"] {{ background: {t['alerta_warn']} !important; border-left-color: #f59e0b !important; }}
[data-testid="stAlertContentSuccess"] {{ background: {t['alerta_ok']} !important; border-left-color: #30b050 !important; }}
[data-testid="stAlertContentError"] {{ background: {t['alerta_galat']} !important; border-left-color: #ff453a !important; }}
</style>
""", unsafe_allow_html=True)


if "tema" not in st.session_state:
    st.session_state["tema"] = "terang"
suntik_css(st.session_state["tema"])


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
    gelap = st.session_state["tema"] == "gelap"
    if st.button("☀️ Mode terang" if gelap else "🌙 Mode gelap", use_container_width=True, key="tema_tombol"):
        st.session_state["tema"] = "terang" if gelap else "gelap"
        st.rerun()
    st.divider()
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
