"""Isi bagian hasil di README dari results/hasil_uji.json (angka tidak diketik manual).
  python -m src.isi_readme
"""
import argparse, json
from pathlib import Path

a = argparse.ArgumentParser()
a.add_argument("--hasil", default="results/hasil_uji.json")
a.add_argument("--readme", default="README.md")
a.add_argument("--keluaran", default=None)
a = a.parse_args()

h = json.load(open(a.hasil))
NAMA = {"cnn": "CNN buatan sendiri", "transfer": "EfficientNetB0 (transfer learning)", "gabungan": "Gabungan (rata-rata probabilitas)"}
m = h["model"]
f = lambda x, d=4: f"{x:.{d}f}"

baris = ["| Model | Akurasi | Precision makro | Recall makro | F1 makro | Parameter | Waktu per foto (ms) |", "|---|---|---|---|---|---|---|"]
for k, v in m.items():
    baris.append(f"| {NAMA.get(k, k)} | {f(v['akurasi'])} | {f(v['precision_makro'])} | {f(v['recall_makro'])} | {f(v['f1_makro'])} | "
                 f"{v['parameter']:,} | {v.get('ms_per_gambar', '-')} |".replace(",", ".") if "parameter" in v else
                 f"| {NAMA.get(k, k)} | {f(v['akurasi'])} | {f(v['precision_makro'])} | {f(v['recall_makro'])} | {f(v['f1_makro'])} | - | - |")
terbaik = max(m, key=lambda k: m[k]["f1_makro"])
kelas = h["kelas"]

analisis = [f"- Data uji berisi {h['jumlah_uji']} foto yang tidak dipakai saat training maupun tuning.",
            f"- Model dengan F1 makro tertinggi: **{NAMA.get(terbaik, terbaik)}** ({f(m[terbaik]['f1_makro'])})."]
if len(m) > 1:
    urut = sorted(m, key=lambda k: -m[k]["f1_makro"])
    analisis.append("- Urutan F1 makro: " + " > ".join(f"{NAMA.get(k, k)} ({f(m[k]['f1_makro'])})" for k in urut) + ".")
pk = m[terbaik]["per_kelas"]
lemah = min(kelas, key=lambda c: pk[c]["f1"])
analisis.append(f"- Kelas tersulit untuk model terbaik adalah **{lemah}** (F1 {f(pk[lemah]['f1'])}, {pk[lemah]['jumlah']} foto uji).")
cm = m[terbaik]["confusion_matrix"]
salah = max(((i, j, cm[i][j]) for i in range(4) for j in range(4) if i != j), key=lambda t: t[2])
analisis.append(f"- Kesalahan paling sering: foto **{kelas[salah[0]]}** ditebak sebagai **{kelas[salah[1]]}** ({salah[2]} foto).")
for k in ("cnn", "transfer"):
    if k in m and "parameter" in m[k]:
        par = f"{m[k]['parameter']:,}".replace(",", ".")
        analisis.append(f"- {NAMA[k]}: {par} parameter, berkas {m[k]['ukuran_mb']} MB, {m[k]['ms_per_gambar']} ms per foto (diukur di Colab, termasuk pembacaan data).")

tun = []
for k in ("cnn", "transfer"):
    p = Path(f"results/tuning_{k}.json")
    if p.exists():
        t = json.load(open(p))
        tun += [f"\n**Tuning {NAMA[k]}** (dipilih berdasarkan F1 makro validasi; tiap percobaan hanya training pendek agar cepat, model final dilatih lebih lama dengan pengaturan terbaik)\n", "| Percobaan | Pengaturan | Akurasi val | F1 makro val |", "|---|---|---|---|"]
        for i, r in enumerate(t["percobaan"], 1):
            atur = ", ".join(f"{x}={r[x]}" for x in ("lr", "lr_tahap2", "dropout") if x in r)
            tun.append(f"| {i}{' (terpilih)' if r == t['terbaik'] else ''} | {atur} | {f(r['val_acc'])} | {f(r['val_f1_makro'])} |")

isi = "\n".join(["### Perbandingan model pada data uji\n", *baris, "", "![Perbandingan metrik](results/gambar/perbandingan.png)", "",
                 "### Analisis\n", *analisis, *tun, "", "### Confusion matrix\n", "![Confusion matrix](results/gambar/confusion_matrix.png)", "",
                 "### Kurva training\n", "![Kurva training](results/gambar/kurva_latih.png)", "",
                 "### Contoh foto yang salah ditebak\n", "![Contoh salah](results/gambar/contoh_salah.png)"])

r = Path(a.readme).read_text()
awal, akhir = "<!-- HASIL:MULAI -->", "<!-- HASIL:SELESAI -->"
baru = r[:r.index(awal) + len(awal)] + "\n\n" + isi + "\n\n" + r[r.index(akhir):]
Path(a.keluaran or a.readme).write_text(baru)
print("README terisi dari", a.hasil)
