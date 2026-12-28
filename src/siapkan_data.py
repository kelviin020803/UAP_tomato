"""Bersihkan dataset (buang duplikat persis) lalu bagi stratified 70/15/15.
Keluaran: data/split.csv dan results/data_summary.json"""
import hashlib, json, os
from pathlib import Path
import pandas as pd
from sklearn.model_selection import train_test_split

SEED = 42
ROOT = Path("data/raw/archive/content/ieee-mbl-cls")
KELAS = ["Unripe", "Ripe", "Old", "Damaged"]  # urutan dari mentah sampai rusak

rows = []
for split_asal in ["train", "val"]:
    for k in KELAS:
        for p in sorted((ROOT / split_asal / k).iterdir()):
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".jfif"}:
                rows.append({"path": str(p), "kelas": k, "split_asal": split_asal,
                             "md5": hashlib.md5(p.read_bytes()).hexdigest()})
df = pd.DataFrame(rows)
total_awal = len(df)
df = df.drop_duplicates("md5", keep="first").reset_index(drop=True)
dup_dibuang = total_awal - len(df)

latih, sisa = train_test_split(df, test_size=0.30, stratify=df["kelas"], random_state=SEED)
val, uji = train_test_split(sisa, test_size=0.50, stratify=sisa["kelas"], random_state=SEED)
df["split"] = ""
df.loc[latih.index, "split"] = "train"
df.loc[val.index, "split"] = "val"
df.loc[uji.index, "split"] = "test"
df[["path", "kelas", "split"]].to_csv("data/split.csv", index=False)

ringkas = {
    "total_awal": int(total_awal),
    "duplikat_dibuang": int(dup_dibuang),
    "total_bersih": int(len(df)),
    "per_kelas": df["kelas"].value_counts().reindex(KELAS).astype(int).to_dict(),
    "per_split": df["split"].value_counts().astype(int).to_dict(),
    "per_split_kelas": {s: df[df.split == s]["kelas"].value_counts().reindex(KELAS).astype(int).to_dict()
                        for s in ["train", "val", "test"]},
}
json.dump(ringkas, open("results/data_summary.json", "w"), indent=2)
print(json.dumps(ringkas, indent=2))
