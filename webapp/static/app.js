const $ = (id) => document.getElementById(id);
const LABEL = { Unripe: "Mentah", Ripe: "Matang", Old: "Terlalu matang", Damaged: "Rusak" };
const WARNA = { Unripe: "--hijau", Ripe: "--merah", Old: "--jingga", Damaged: "--abu" };
const WARNA_LUNAK = { Unripe: "--hijau-soft", Ripe: "--merah-soft", Old: "--jingga-soft", Damaged: "--abu-soft" };
const URUTAN = ["Unripe", "Ripe", "Old", "Damaged"];
const SARAN = {
  Unripe: "Tomat masih hijau dan keras. Biarkan beberapa hari di suhu ruang.",
  Ripe: "Warnanya sudah merata. Tomat ini siap dimakan atau dimasak.",
  Old: "Sudah lewat puncak matangnya. Sebaiknya segera diolah, misalnya dijadikan saus.",
  Damaged: "Ada bagian yang memar atau busuk. Periksa langsung sebelum dipakai.",
};
const persen = (x) => (x * 100).toLocaleString("id-ID", { maximumFractionDigits: 1 }) + "%";
const desimal = (x, d = 1) => x.toLocaleString("id-ID", { minimumFractionDigits: d, maximumFractionDigits: d });
const bulat = (x) => x.toLocaleString("id-ID");
const kurangGerak = matchMedia("(prefers-reduced-motion: reduce)").matches;
const bingkai = $("bingkai"), asli = $("foto-asli"), peta = $("foto-peta"), video = $("video");
const BATAS_FOTO = 5 * 1024 * 1024, BATAS_TOTAL = 60 * 1024 * 1024;
let sibuk = false, kameraAktif = false, aliran = null, sumberSekarang = "unggah";
let berkasTerakhir = null, kelasAsliTerakhir = null, hasilTerakhir = null, modeTerakhir = null;

function tampilkanGalat(teks) { $("galat").textContent = teks; $("galat").hidden = !teks; }
function modelDipilih() {
  const r = document.querySelector('.kolom-hasil input[name="model"]:checked') || document.querySelector('.kolom-hasil input[name="model"]');
  return r ? r.value : "";
}
function namaModel(id) {
  const el = document.getElementById("m-" + id);
  if (el) { const lab = document.querySelector('label[for="m-' + id + '"]'); return lab ? lab.textContent.trim() : id; }
  return id || "Model";
}
function setGeser(v) { bingkai.style.setProperty("--geser", v + "%"); $("rentang").value = v; }
function aturSalin(aktif) { const b = $("tombol-salin"); if (b) b.disabled = !aktif; }
function teksSumber() {
  if (sumberSekarang === "dataset") return "Dataset";
  if (sumberSekarang === "kamera") return "Kamera";
  return "Unggah";
}

/* ---------- tampilan hasil satu foto ---------- */
function kosongkanHasil() {
  document.querySelectorAll(".baris").forEach((b) => {
    b.classList.remove("terpilih");
    b.querySelector(".isi").style.width = "0%";
    b.querySelector(".angka").textContent = "0%";
  });
  $("putusan").classList.remove("berwarna");
  $("putusan").style.removeProperty("--c"); $("putusan").style.removeProperty("--c-soft");
  $("saran").style.removeProperty("--c");
  document.querySelector(".kolom-hasil").removeAttribute("data-kelas");
  $("peringatan").hidden = true; $("info-asli").hidden = true;
  $("meta-nilai").hidden = true; $("meta-nilai").textContent = "";
  $("status-salin").textContent = "";
  aturSalin(false);
}
function isiBar(prob, kelas) {
  document.querySelectorAll(".baris").forEach((b) => {
    const k = b.dataset.kelas;
    b.classList.toggle("terpilih", k === kelas);
    b.querySelector(".isi").style.width = (prob[k] * 100).toFixed(1) + "%";
    b.querySelector(".angka").textContent = persen(prob[k]);
  });
  const p = $("putusan");
  p.style.setProperty("--c", `var(${WARNA[kelas]})`);
  p.style.setProperty("--c-soft", `var(${WARNA_LUNAK[kelas]})`);
  p.classList.remove("berwarna");
  void p.offsetWidth;
  p.classList.add("berwarna");
  p.textContent = LABEL[kelas];
  $("saran").style.setProperty("--c", `var(${WARNA[kelas]})`);
  $("saran").textContent = SARAN[kelas];
  document.querySelector(".kolom-hasil").dataset.kelas = kelas;
}
function isiHasil(d, kelasAsli) {
  isiBar(d.prob, d.kelas);
  $("yakin").textContent = `Keyakinan model ${persen(d.yakin)}`;
  const w = $("peringatan");
  w.hidden = !d.kurang_yakin;
  w.textContent = d.kurang_yakin ? "Model kurang yakin. Coba foto satu tomat saja, dengan cahaya cukup dan latar polos." : "";
  $("uji-coba").hidden = !d.uji_coba;
  const meta = $("meta-nilai");
  const bagian = [`Model: ${namaModel(d.model)}`, `Waktu: ${d.ms} ms`, `Sumber: ${teksSumber()}`];
  meta.textContent = bagian.join(" · ");
  meta.hidden = false;
  const ia = $("info-asli");
  if (kelasAsli) {
    const benar = kelasAsli === d.kelas;
    ia.hidden = false; ia.className = "info-asli " + (benar ? "benar" : "salah");
    ia.textContent = `Label sebenarnya: ${LABEL[kelasAsli]}. Tebakan model ${benar ? "benar" : "salah"}.`;
  } else ia.hidden = true;
  hasilTerakhir = d;
  aturSalin(true);
  const bb = $("tombol-banding"); if (bb) bb.disabled = !(berkasTerakhir && modeTerakhir === "satu");
  $("banding").hidden = true; $("banding").innerHTML = "";
}
function sapuPeta() {
  setGeser(0);
  if (kurangGerak) return setGeser(50);
  const mulai = performance.now();
  const langkah = (t) => {
    const x = Math.min((t - mulai) / 800, 1);
    setGeser(Math.round(55 * (1 - Math.pow(1 - x, 3))));
    if (x < 1) requestAnimationFrame(langkah);
  };
  requestAnimationFrame(langkah);
}

/* ---------- area tampilan: kosong, foto, atau kamera ---------- */
function tampilan(mode) {
  $("kosong").hidden = mode !== "kosong";
  asli.hidden = mode !== "foto";
  if (mode !== "foto") { peta.hidden = true; bingkai.classList.remove("ada-peta"); $("geser").hidden = true; }
  video.hidden = $("panduan").hidden = mode !== "kamera";
  bingkai.classList.toggle("ada-foto", mode === "foto");
  bingkai.classList.toggle("kamera-aktif", mode === "kamera");
}

function resetSemua() {
  if (kameraAktif) matikanKamera();
  berkasTerakhir = null; kelasAsliTerakhir = null; hasilTerakhir = null; modeTerakhir = null; batchTerakhir = null;
  tampilkanGalat(""); kosongkanHasil();
  const inp = $("berkas"); if (inp) inp.value = "";
  $("batch").hidden = true; $("batch-isi").innerHTML = ""; $("ringkas").innerHTML = "";
  $("batch-status").textContent = ""; $("progres").hidden = true; $("progres-isi").style.width = "0%"; $("unduh-csv").hidden = true;
  $("putusan").textContent = "Belum ada foto"; $("yakin").textContent = "Pilih sumber foto untuk memulai."; $("saran").textContent = "";
  asli.removeAttribute("src"); peta.removeAttribute("src");
  tampilan("kosong");
  const teks = { unggah: ["Seret foto atau file ZIP ke sini", "Satu foto menampilkan peta panas. Beberapa foto atau ZIP diproses sekaligus."],
    dataset: ["Ambil foto acak dari dataset", "Pilih kelas dan jumlah foto, lalu tekan Ambil acak."],
    kamera: ["Kamera belum menyala", "Tekan Nyalakan kamera lalu izinkan akses kamera."] }[sumberSekarang] || ["Seret foto atau file ZIP ke sini", "Satu foto menampilkan peta panas. Beberapa foto atau ZIP diproses sekaligus."];
  $("kosong-judul").textContent = teks[0]; $("kosong-ket").textContent = teks[1];
  $("status-salin").textContent = "";
  const bb = $("tombol-banding"); if (bb) bb.disabled = true;
  const bd = $("banding"); if (bd) { bd.hidden = true; bd.innerHTML = ""; }
}

/* ---------- satu foto, lengkap dengan Grad-CAM ---------- */
async function nilai(berkas, kelasAsli, simpan = true) {
  if (!berkas || sibuk) return;
  tampilkanGalat("");
  if (berkas.size > BATAS_FOTO) return tampilkanGalat("Ukuran foto melebihi 5 MB. Perkecil foto lalu coba lagi.");
  if (simpan) { berkasTerakhir = berkas; kelasAsliTerakhir = kelasAsli || null; modeTerakhir = "satu"; }
  sibuk = true; kosongkanHasil(); tampilan("foto");
  $("batch").hidden = true;
  const pratinjau = URL.createObjectURL(berkas);
  asli.src = pratinjau;
  bingkai.setAttribute("aria-busy", "true"); $("menilai").hidden = false;
  $("putusan").textContent = "Memproses"; $("yakin").textContent = ""; $("saran").textContent = "";
  const data = new FormData();
  data.append("foto", berkas); data.append("model", modelDipilih());
  try {
    const r = await fetch("/api/prediksi", { method: "POST", body: data });
    const d = await r.json();
    if (!r.ok) throw new Error(d.pesan || "Penilaian gagal. Coba lagi.");
    asli.src = d.asli; peta.src = d.peta; peta.hidden = false;
    bingkai.classList.add("ada-peta"); $("geser").hidden = false;
    isiHasil(d, kelasAsli); sapuPeta();
  } catch (e) {
    tampilkanGalat(e.message === "Failed to fetch" ? "Tidak bisa terhubung ke server. Periksa koneksi lalu coba lagi." : e.message);
    $("putusan").textContent = "Belum bisa dinilai"; $("yakin").textContent = "";
  } finally { URL.revokeObjectURL(pratinjau); sibuk = false; $("menilai").hidden = true; bingkai.removeAttribute("aria-busy"); }
}

/* ---------- banyak foto / ZIP / acak dari dataset ---------- */
let hasilBatch = [];
async function bacaAliran(resp, perBaris) {
  const pembaca = resp.body.getReader(), dec = new TextDecoder();
  let sisa = "";
  for (;;) {
    const { done, value } = await pembaca.read();
    if (done) break;
    sisa += dec.decode(value, { stream: true });
    let i;
    while ((i = sisa.indexOf("\n")) >= 0) { const baris = sisa.slice(0, i).trim(); sisa = sisa.slice(i + 1); if (baris) perBaris(JSON.parse(baris)); }
  }
  if (sisa.trim()) perBaris(JSON.parse(sisa));
}
function ringkasBatch(selesai) {
  const sah = hasilBatch.filter((r) => r.kelas), hitung = {};
  sah.forEach((r) => (hitung[r.kelas] = (hitung[r.kelas] || 0) + 1));
  let h = URUTAN.filter((k) => hitung[k]).map((k) => `<span class="chip" style="--c: var(${WARNA[k]})">${LABEL[k]} <b>${hitung[k]}</b></span>`).join("");
  const berLabel = sah.filter((r) => r.asli);
  if (berLabel.length) {
    const b = berLabel.filter((r) => r.benar).length;
    h += `<span class="chip tanpa">Cocok dengan label sebenarnya <b>${b} dari ${berLabel.length} (${desimal((b / berLabel.length) * 100, 1)}%)</b></span>`;
  }
  const rendah = sah.filter((r) => r.kurang_yakin).length;
  if (rendah) h += `<span class="chip tanpa">Keyakinan di bawah 55% <b>${rendah}</b></span>`;
  const gagal = hasilBatch.filter((r) => r.galat).length;
  if (gagal) h += `<span class="chip tanpa">Tidak terbaca <b>${gagal}</b></span>`;
  $("ringkas").innerHTML = h;
}
function tambahBaris(r) {
  const tr = document.createElement("tr");
  const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  if (r.galat) tr.innerHTML = `<td></td><td class="nama-foto" title="${esc(r.nama)}">${esc(r.nama)}</td><td colspan="${$("kolom-asli").hidden ? 2 : 3}" class="salah">${esc(r.galat)}</td>`;
  else {
    const asliSel = r.asli ? `<td class="${r.benar ? "benar" : "salah"}">${LABEL[r.asli]} (${r.benar ? "cocok" : "beda"})</td>` : "";
    tr.innerHTML = `<td><img src="${r.mini}" alt=""></td><td class="nama-foto" title="${esc(r.nama)}">${esc(r.nama)}</td>
      <td><span class="titik" style="--c: var(${WARNA[r.kelas]})">${LABEL[r.kelas]}</span></td><td>${persen(r.yakin)}</td>${asliSel}`;
  }
  $("batch-isi").appendChild(tr);
}
async function jalankanBatch(permintaan, adaLabel) {
  if (sibuk) return;
  sibuk = true; tampilkanGalat(""); kosongkanHasil(); hasilBatch = [];
  $("batch-isi").innerHTML = ""; $("ringkas").innerHTML = ""; $("unduh-csv").hidden = true;
  $("kolom-asli").hidden = !adaLabel;
  $("batch").hidden = false; $("progres").hidden = false; $("progres-isi").style.width = "0%"; $("batch-status").textContent = "Memulai\u2026";
  $("putusan").textContent = "Banyak foto"; $("yakin").textContent = "Ringkasan dan daftar hasil ada di bagian bawah."; $("saran").textContent = "";
  $("batch").scrollIntoView({ behavior: kurangGerak ? "auto" : "smooth", block: "start" });
  let total = 0;
  try {
    const resp = await permintaan();
    if (!resp.ok) { const d = await resp.json(); throw new Error(d.pesan || "Pemrosesan gagal."); }
    await bacaAliran(resp, (b) => {
      if (b.total !== undefined) { total = b.total; $("batch-status").textContent = `Memproses ${total} foto` + (b.dilewati ? `. ${b.dilewati} foto lain dilewati karena batas 100 foto per unggahan.` : "."); }
      else if (b.selesai) {
        $("progres").hidden = true; $("unduh-csv").hidden = false;
        $("batch-status").textContent += ` Selesai dalam ${desimal(b.ms / 1000, 1)} detik.`;
      } else {
        hasilBatch.push(b); tambahBaris(b); ringkasBatch();
        $("progres-isi").style.width = (hasilBatch.length / total) * 100 + "%";
      }
    });
  } catch (e) {
    $("batch-status").textContent = ""; $("progres").hidden = true;
    tampilkanGalat(e.message === "Failed to fetch" ? "Tidak bisa terhubung ke server. Periksa koneksi lalu coba lagi." : e.message);
    $("putusan").textContent = "Belum bisa dinilai"; $("yakin").textContent = "";
  } finally { sibuk = false; }
}
$("unduh-csv").addEventListener("click", () => {
  const kolom = ["nama", "penilaian", "keyakinan", ...URUTAN.map((k) => "prob_" + k), "label_sebenarnya", "cocok"];
  const q = (s) => `"${String(s).replace(/"/g, '""')}"`;
  const baris = hasilBatch.map((r) => r.galat ? [q(r.nama), q("tidak terbaca")] : [q(r.nama), q(LABEL[r.kelas]), r.yakin.toFixed(4), ...URUTAN.map((k) => r.prob[k].toFixed(4)), q(r.asli ? LABEL[r.asli] : ""), r.asli ? (r.benar ? "ya" : "tidak") : ""]);
  const blob = new Blob(["\ufeff" + [kolom.join(","), ...baris.map((b) => b.join(","))].join("\n")], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "hasil_cek_tomat.csv"; a.click();
});

/* ---------- unggah: satu foto, banyak foto, atau ZIP ---------- */
let batchTerakhir = null; // {mode:'upload'|'acak', fd?:FormData, n?:number, kelas?:string}
function tanganiBerkas(daftar) {
  const f = [...daftar];
  if (!f.length) return;
  const zip = f.filter((x) => /\.zip$/i.test(x.name) || x.type === "application/zip" || x.type === "application/x-zip-compressed");
  const gambar = f.filter((x) => x.type.startsWith("image/"));
  if (!zip.length && !gambar.length) return tampilkanGalat("Berkas harus berupa gambar (JPG atau PNG) atau ZIP berisi gambar.");
  if (zip.length > 1) return tampilkanGalat("Unggah satu berkas ZIP saja per kali proses.");
  if (f.reduce((a, x) => a + x.size, 0) > BATAS_TOTAL) return tampilkanGalat("Total ukuran melebihi 60 MB. Kurangi jumlah foto atau perkecil ZIP.");
  if (gambar.length === 1 && !zip.length) { modeTerakhir = "satu"; batchTerakhir = null; return nilai(gambar[0]); }
  const fd = new FormData();
  gambar.filter((x) => x.size <= BATAS_FOTO).forEach((x) => fd.append("foto", x, x.name));
  if (zip.length) fd.append("arsip", zip[0], zip[0].name);
  batchTerakhir = { mode: "upload", fd };
  modeTerakhir = "batch";
  tampilan("kosong"); $("kosong-judul").textContent = "Memproses banyak foto"; $("kosong-ket").textContent = "Hasilnya muncul di bagian bawah.";
  jalankanBatch(() => { const kirim = new FormData(); for (const [k, v] of batchTerakhir.fd.entries()) kirim.append(k, v); kirim.append("model", modelDipilih()); return fetch("/api/batch", { method: "POST", body: kirim }); }, false);
}
$("berkas").addEventListener("change", (e) => { tanganiBerkas(e.target.files); e.target.value = ""; });
$("rentang").addEventListener("input", (e) => setGeser(e.target.value));
["dragenter", "dragover"].forEach((n) => bingkai.addEventListener(n, (e) => { e.preventDefault(); bingkai.classList.add("seret"); }));
["dragleave", "drop"].forEach((n) => bingkai.addEventListener(n, (e) => { e.preventDefault(); bingkai.classList.remove("seret"); }));
bingkai.addEventListener("drop", (e) => { if (sumberSekarang === "unggah") tanganiBerkas(e.dataTransfer.files); });

/* ---------- dataset: acak dari data uji ---------- */
$("acak-tombol").addEventListener("click", async () => {
  if (sibuk) return;
  const kelas = $("acak-kelas").value, n = Number($("acak-jumlah").value);
  tampilkanGalat("");
  if (n > 1) {
    batchTerakhir = { mode: "acak", n, kelas };
    modeTerakhir = "batch";
    tampilan("kosong"); $("kosong-judul").textContent = `Menilai ${n} foto acak`; $("kosong-ket").textContent = "Hasilnya muncul di bagian bawah.";
    return jalankanBatch(() => fetch(`/api/batch-acak?n=${batchTerakhir.n}&kelas=${encodeURIComponent(batchTerakhir.kelas || "")}&model=${encodeURIComponent(modelDipilih())}`), true);
  }
  try {
    const r = await fetch(`/api/acak?kelas=${encodeURIComponent(kelas)}`);
    if (!r.ok) throw new Error((await r.json()).pesan || "Gagal mengambil foto.");
    const kelasAsli = r.headers.get("X-Kelas-Asli");
    const blob = await r.blob();
    batchTerakhir = null; modeTerakhir = "satu";
    await nilai(new File([blob], r.headers.get("X-Nama") || "dataset.jpg", { type: blob.type }), kelasAsli);
  } catch (e) { tampilkanGalat(e.message); }
});

/* ---------- kamera langsung ---------- */
function potongFrame(ukuran) {
  const s = Math.min(video.videoWidth, video.videoHeight), c = document.createElement("canvas");
  c.width = c.height = ukuran;
  c.getContext("2d").drawImage(video, (video.videoWidth - s) / 2, (video.videoHeight - s) / 2, s, s, 0, 0, ukuran, ukuran);
  return c;
}
const keBlob = (c, mutu) => new Promise((r) => c.toBlob(r, "image/jpeg", mutu));
function atur(tombol) { ["kamera-nyala", "kamera-tangkap", "kamera-mati"].forEach((id) => ($(id).hidden = !tombol.includes(id))); }
async function nyalakanKamera() {
  tampilkanGalat("");
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return tampilkanGalat("Kamera tidak tersedia di browser ini. Buka halaman lewat localhost atau HTTPS.");
  try {
    aliran = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false });
  } catch (e) {
    return tampilkanGalat(e.name === "NotAllowedError" ? "Izin kamera ditolak. Aktifkan izin kamera untuk situs ini di pengaturan browser."
      : e.name === "NotFoundError" ? "Kamera tidak ditemukan di perangkat ini." : "Kamera tidak bisa dibuka: " + e.message);
  }
  video.srcObject = aliran; await video.play();
  kosongkanHasil(); $("batch").hidden = true; tampilan("kamera"); atur(["kamera-tangkap", "kamera-mati"]);
  $("yakin").textContent = "Mengarahkan kamera\u2026"; $("putusan").textContent = "Langsung";
  kameraAktif = true; putaranKamera();
}
function matikanKamera() {
  kameraAktif = false;
  if (aliran) aliran.getTracks().forEach((t) => t.stop());
  aliran = null; video.srcObject = null;
  if (!$("panel-kamera").hidden) atur(["kamera-nyala"]);
  if (!video.hidden) tampilan("kosong");
}
async function putaranKamera() {
  let halus = null;
  while (kameraAktif) {
    if (!document.hidden && video.readyState >= 2 && video.videoWidth) {
      try {
        const fd = new FormData();
        fd.append("foto", await keBlob(potongFrame(256), 0.85), "frame.jpg"); fd.append("model", modelDipilih());
        const r = await fetch("/api/cepat", { method: "POST", body: fd });
        const d = await r.json();
        if (!kameraAktif) break;
        if (r.ok) {
          halus = halus ? URUTAN.map((k, i) => 0.55 * d.prob[k] + 0.45 * halus[i]) : URUTAN.map((k) => d.prob[k]);
          const prob = Object.fromEntries(URUTAN.map((k, i) => [k, halus[i]])), terbaik = URUTAN[halus.indexOf(Math.max(...halus))];
          isiBar(prob, terbaik);
          $("yakin").textContent = `Langsung, keyakinan ${persen(prob[terbaik])}`;
          $("peringatan").hidden = prob[terbaik] >= 0.55;
          $("peringatan").textContent = "Model kurang yakin. Dekatkan satu tomat ke dalam kotak dengan cahaya cukup.";
        }
      } catch (_) { /* lewati frame yang gagal */ }
    }
    await new Promise((r) => setTimeout(r, 150));
  }
}
$("kamera-nyala").addEventListener("click", nyalakanKamera);
$("kamera-mati").addEventListener("click", matikanKamera);
$("kamera-tangkap").addEventListener("click", async () => {
  if (!kameraAktif) return;
  const blob = await keBlob(potongFrame(512), 0.92);
  matikanKamera(); atur(["kamera-nyala"]);
  await nilai(new File([blob], "tangkapan-kamera.jpg", { type: "image/jpeg" }));
});
document.addEventListener("visibilitychange", () => { if (document.hidden && kameraAktif) matikanKamera(); });

/* ---------- pindah sumber foto ---------- */
document.querySelectorAll('input[name="sumber"]').forEach((r) => r.addEventListener("change", () => {
  if (!r.checked) return;
  if (sumberSekarang === "kamera") matikanKamera();
  sumberSekarang = r.value; tampilkanGalat("");
  ["unggah", "dataset", "kamera"].forEach((s) => ($("panel-" + s).hidden = s !== r.value));
  if (r.value === "kamera") atur(["kamera-nyala"]);
  resetSemua();
}));

/* ---------- ganti model: nilai ulang foto yang sudah ada ---------- */
document.querySelectorAll('input[name="model"]').forEach((r) => r.addEventListener("change", async () => {
  if (!r.checked || sibuk) return;
  tampilkanGalat("");
  if (modeTerakhir === "satu" && berkasTerakhir) {
    await nilai(berkasTerakhir, kelasAsliTerakhir, false);
    return;
  }
  if (modeTerakhir === "batch" && batchTerakhir) {
    if (batchTerakhir.mode === "upload") {
      tampilan("kosong"); $("kosong-judul").textContent = "Memproses ulang dengan model lain"; $("kosong-ket").textContent = "Hasilnya muncul di bagian bawah.";
      jalankanBatch(() => { const kirim = new FormData(); for (const [k, v] of batchTerakhir.fd.entries()) kirim.append(k, v); kirim.append("model", modelDipilih()); return fetch("/api/batch", { method: "POST", body: kirim }); }, false);
    } else if (batchTerakhir.mode === "acak") {
      tampilan("kosong"); $("kosong-judul").textContent = `Menilai ${batchTerakhir.n} foto acak`; $("kosong-ket").textContent = "Hasilnya muncul di bagian bawah.";
      jalankanBatch(() => fetch(`/api/batch-acak?n=${batchTerakhir.n}&kelas=${encodeURIComponent(batchTerakhir.kelas || "")}&model=${encodeURIComponent(modelDipilih())}`), true);
    }
  }
}));

/* ---------- reset ---------- */
function pasangReset(id) { const el = $(id); if (el) el.addEventListener("click", resetSemua); }
pasangReset("tombol-reset"); pasangReset("tombol-reset-dataset"); pasangReset("tombol-reset-kamera");

/* ---------- salin ringkasan ---------- */
$("tombol-salin").addEventListener("click", async () => {
  if (!hasilTerakhir) return;
  const d = hasilTerakhir;
  const baris = [
    `Hasil Cek Tomat`,
    `Penilaian: ${LABEL[d.kelas] || d.kelas}`,
    `Keyakinan: ${persen(d.yakin)}`,
    `Model: ${namaModel(d.model)}`,
    `Waktu: ${d.ms} ms`,
    ...URUTAN.map((k) => `- ${LABEL[k]}: ${persen(d.prob[k])}`)
  ];
  if (kelasAsliTerakhir) baris.push(`Label sebenarnya: ${LABEL[kelasAsliTerakhir] || kelasAsliTerakhir}`);
  const teks = baris.join("\n");
  try {
    await navigator.clipboard.writeText(teks);
    $("status-salin").textContent = "Ringkasan disalin.";
  } catch (_) {
    const ta = document.createElement("textarea"); ta.value = teks; ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove();
    $("status-salin").textContent = "Ringkasan disalin.";
  }
  const b = $("tombol-salin");
  b.textContent = "Tersalin ✓"; b.classList.add("berhasil");
  setTimeout(() => {
    b.textContent = "Salin ringkasan"; b.classList.remove("berhasil");
    if ($("status-salin").textContent === "Ringkasan disalin.") $("status-salin").textContent = "";
  }, 1800);
});

/* ---------- bandingkan semua model pada foto yang sama ---------- */
$("tombol-banding").addEventListener("click", async () => {
  if (!berkasTerakhir || sibuk || modeTerakhir !== "satu") return;
  const daftar = [...document.querySelectorAll('input[name="model"]')].map((r) => r.value);
  const unik = [...new Set(daftar)].filter(Boolean);
  if (unik.length < 2) { tampilkanGalat("Hanya satu model yang tersedia untuk dibandingkan."); return; }
  const btn = $("tombol-banding");
  btn.disabled = true; btn.textContent = "Membandingkan…"; tampilkanGalat("");
  try {
    const hasil = await Promise.all(unik.map(async (m) => {
      const fd = new FormData(); fd.append("foto", berkasTerakhir); fd.append("model", m);
      const r = await fetch("/api/prediksi", { method: "POST", body: fd });
      const d = await r.json();
      if (!r.ok) throw new Error(d.pesan || "Gagal menilai.");
      return d;
    }));
    const wadah = $("banding");
    wadah.hidden = false;
    wadah.innerHTML = `<h3>Perbandingan model pada foto ini</h3><div class="banding-grid">${hasil.map((d) => {
      const warna = `var(${WARNA[d.kelas] || "--biru"})`;
      return `<div class="banding-item">
        <div class="banding-atas"><span>${namaModel(d.model)}</span><b>${LABEL[d.kelas]} (${persen(d.yakin)})</b></div>
        <div class="banding-batang"><span style="width:${(d.yakin * 100).toFixed(1)}%; --c:${warna}"></span></div>
      </div>`;
    }).join("")}</div><p class="banding-ket">Setiap model dinilai pada foto yang sama. Perbedaan kecil tidak selalu berarti satu model lebih benar.</p>`;
  } catch (e) {
    tampilkanGalat(e.message || "Gagal membandingkan model.");
  } finally {
    btn.textContent = "Bandingkan semua model";
    btn.disabled = !(berkasTerakhir && modeTerakhir === "satu");
  }
});

/* ---------- tabel data, hasil uji, matriks kebingungan ---------- */
const NAMA = { cnn: "CNN", transfer: "EfficientNetB0", gabungan: "Gabungan" };
function tabelData(d) {
  const baris = URUTAN.map((k) => `<tr><th scope="row"><span class="tabel-titik" style="--c: var(${WARNA[k]}); --c-soft: var(${WARNA_LUNAK[k]})">${LABEL[k]} (${k})</span></th><td>${bulat(d.per_kelas[k])}</td><td>${bulat(d.per_split_kelas.train[k])}</td><td>${bulat(d.per_split_kelas.val[k])}</td><td>${bulat(d.per_split_kelas.test[k])}</td></tr>`).join("");
  $("tabel-data").innerHTML = `<table><thead><tr><th>Kelas</th><th>Jumlah</th><th>Latih</th><th>Validasi</th><th>Uji</th></tr></thead><tbody>${baris}
    <tr class="jumlah"><th scope="row">Total</th><td>${bulat(d.total_bersih)}</td><td>${bulat(d.per_split.train)}</td><td>${bulat(d.per_split.val)}</td><td>${bulat(d.per_split.test)}</td></tr></tbody></table>`;
}
function tabelModel(h) {
  const m = h.model, urut = ["cnn", "transfer", "gabungan"].filter((k) => m[k]);
  const maks = (f, k) => urut.reduce((a, b) => (m[a][f] >= m[b][f] ? a : b)) === k;
  const sel = (f, fmt, utama) => urut.map((k) => `<td class="${utama && maks(f, k) ? "unggul" : ""}">${m[k][f] != null ? fmt(m[k][f]) : "\u2013"}</td>`).join("");
  $("tabel-model").innerHTML = `<table><thead><tr><th></th>${urut.map((k) => `<th scope="col">${NAMA[k]}</th>`).join("")}</tr></thead><tbody>
    <tr><th scope="row">Akurasi</th>${sel("akurasi", (x) => desimal(x * 100, 2) + "%", true)}</tr>
    <tr><th scope="row">Precision makro</th>${sel("precision_makro", (x) => desimal(x, 4), true)}</tr>
    <tr><th scope="row">Recall makro</th>${sel("recall_makro", (x) => desimal(x, 4), true)}</tr>
    <tr><th scope="row">F1 makro</th>${sel("f1_makro", (x) => desimal(x, 4), true)}</tr>
    <tr><th scope="row">Parameter</th>${sel("parameter", bulat)}</tr>
    <tr><th scope="row">Ukuran berkas</th>${sel("ukuran_mb", (x) => desimal(x, 1) + " MB")}</tr>
    <tr><th scope="row">Waktu per foto (ms)</th>${sel("ms_per_gambar", (x) => desimal(x, 1))}</tr></tbody></table>`;
  const pilih = $("pilih-cm");
  pilih.innerHTML = urut.map((k, i) => `<input type="radio" name="cm" id="cm-${k}" value="${k}" class="sr" ${i === urut.length - 1 ? "checked" : ""}><label for="cm-${k}">${NAMA[k]}</label>`).join("");
  const gambar = (k) => {
    const cm = m[k].confusion_matrix, tot = (i) => cm[i].reduce((a, b) => a + b, 0);
    const isi = cm.map((baris, i) => `<tr><th scope="row">${LABEL[URUTAN[i]]}</th>${baris.map((v, j) => {
      const a = (v / tot(i)).toFixed(2);
      const judul = `Sebenarnya ${LABEL[URUTAN[i]]}, ditebak ${LABEL[URUTAN[j]]}: ${v} foto`;
      return `<td class="${i === j ? "benar" : ""}" title="${judul}" style="background: rgba(0,113,227,${i === j ? a * 0.55 : Math.min(a * 3, 0.5)})">${v}</td>`;
    }).join("")}<td>${tot(i)}</td></tr>`).join("");
    $("tabel-cm").innerHTML = `<table class="cm"><thead><tr><th>Sebenarnya \\ Tebakan</th>${URUTAN.map((k2) => `<th>${LABEL[k2]}</th>`).join("")}<th>Jumlah</th></tr></thead><tbody>${isi}</tbody></table>`;
  };
  pasangSegmen();
  pilih.addEventListener("change", (e) => gambar(e.target.value));
  gambar(urut[urut.length - 1]);
}

/* ---------- kartu spesifikasi mengikuti model yang dipilih ---------- */
let infoServer = null;
const UKURAN_MODEL = { cnn: "128 × 128 px", transfer: "224 × 224 px", gabungan: "128 & 224 px" };
const KETERANGAN_MODEL = {
  cnn: "CNN buatan sendiri, empat blok konvolusi, dilatih dari awal.",
  transfer: "EfficientNetB0 dengan bobot ImageNet, disesuaikan pada dataset ini.",
  gabungan: "Rata-rata probabilitas dari CNN dan EfficientNetB0."
};
function isiSpesifikasi() {
  if (!$("spes-nama")) return;
  const id = modelDipilih() || "gabungan";
  $("spesifikasi-model").dataset.model = id;
  $("spes-nama").textContent = namaModel(id);
  $("spes-ukuran").textContent = UKURAN_MODEL[id] || "\u2013";
  $("spes-catatan").textContent = KETERANGAN_MODEL[id] || "";
  const m = infoServer && infoServer.hasil && infoServer.hasil.model ? infoServer.hasil.model[id] : null;
  $("spes-akurasi").textContent = m && m.akurasi != null ? desimal(m.akurasi * 100, 2) + "%" : "\u2013";
  $("spes-f1").textContent = m && m.f1_makro != null ? desimal(m.f1_makro, 4) : "\u2013";
  $("spes-parameter").textContent = m && m.parameter != null ? bulat(m.parameter) : "\u2013";
}
document.querySelectorAll('input[name="model"]').forEach((r) => r.addEventListener("change", isiSpesifikasi));

fetch("/api/info").then((r) => r.json()).then((info) => {
  infoServer = info;
  if (info.data) tabelData(info.data); else $("tabel-data").innerHTML = '<p class="catatan" style="padding:12px 16px">Data belum tersedia.</p>';
  if (info.hasil) tabelModel(info.hasil); else $("tabel-model").innerHTML = '<p class="catatan" style="padding:12px 16px">Hasil pengujian belum tersedia.</p>';
  if (info.acak && info.acak.jumlah) $("acak-ket").textContent = `Foto diambil acak dari ${info.acak.sumber} (${bulat(info.acak.jumlah)} foto), yaitu foto yang tidak dipakai saat training.`;
  else { $("acak-tombol").disabled = true; $("acak-ket").textContent = "Dataset belum tersedia di server ini."; }
  isiSpesifikasi();
}).catch(() => { ["tabel-data", "tabel-model"].forEach((i) => ($(i).innerHTML = '<p class="catatan" style="padding:12px 16px">Data belum bisa dimuat.</p>')); });

/* ---------- tema terang / gelap ---------- */
const tombolTema = $("tema-tombol");
if (tombolTema) tombolTema.addEventListener("click", () => {
  const gelap = document.documentElement.dataset.tema !== "gelap";
  if (gelap) document.documentElement.dataset.tema = "gelap";
  else delete document.documentElement.dataset.tema;
  try { localStorage.setItem("tema", gelap ? "gelap" : "terang"); } catch (e) {}
});

/* ---------- navigasi aktif & kemunculan bagian ---------- */
if ("IntersectionObserver" in window) {
  const px = new IntersectionObserver((entri) => {
    entri.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("terlihat"); px.unobserve(e.target); } });
  }, { threshold: 0.08 });
  document.querySelectorAll(".muncul").forEach((el) => px.observe(el));

  const pandu = new IntersectionObserver((entri) => {
    entri.forEach((e) => {
      if (!e.isIntersecting) return;
      document.querySelectorAll(".atas nav ul a").forEach((a) => a.classList.toggle("aktif", a.getAttribute("href") === "#" + e.target.id));
    });
  }, { rootMargin: "-20% 0px -65% 0px" });
  ["periksa", "dataset", "model", "batasan", "tentang"].forEach((id) => { const el = $(id); if (el) pandu.observe(el); });
} else {
  document.querySelectorAll(".muncul").forEach((el) => el.classList.add("terlihat"));
}

/* ---------- pintasan papan ketik ---------- */
document.addEventListener("keydown", (e) => {
  if (e.altKey || e.ctrlKey || e.metaKey) return;
  const tag = (e.target.tagName || "").toLowerCase();
  if (tag === "input" || tag === "select" || tag === "textarea") return;
  const model = [...document.querySelectorAll('.kolom-hasil input[name="model"]')];
  if (["1", "2", "3"].includes(e.key) && model[Number(e.key) - 1]) {
    const r = model[Number(e.key) - 1]; r.checked = true; r.dispatchEvent(new Event("change"));
  } else if (e.key.toLowerCase() === "r") {
    resetSemua();
  }
});

/* ---------- detail mikro: riak tombol, segmen meluncur, progres gulir, sorotan kartu ---------- */
document.addEventListener("pointerdown", (e) => {
  if (kurangGerak) return;
  const b = e.target.closest(".btn");
  if (!b || b.disabled) return;
  const r = b.getBoundingClientRect(), s = Math.max(r.width, r.height) * 2;
  const riak = document.createElement("span");
  riak.className = "ripple";
  riak.style.width = riak.style.height = s + "px";
  riak.style.left = (e.clientX - r.left - s / 2) + "px";
  riak.style.top = (e.clientY - r.top - s / 2) + "px";
  b.appendChild(riak);
  riak.addEventListener("animationend", () => riak.remove());
});

function pasangSegmen() {
  document.querySelectorAll(".segmen").forEach((seg) => {
    if (seg.querySelector(".segmen-pilih")) return;
    const penanda = document.createElement("span");
    penanda.className = "segmen-pilih";
    seg.insertBefore(penanda, seg.firstChild);
    seg.classList.add("segmen-hidup");
    const gerak = () => {
      const cek = seg.querySelector("input:checked");
      const lab = cek ? seg.querySelector('label[for="' + cek.id + '"]') : null;
      if (!lab) { penanda.style.opacity = "0"; return; }
      const s = seg.getBoundingClientRect(), r = lab.getBoundingClientRect();
      penanda.style.opacity = "1";
      penanda.style.setProperty("--x", (r.left - s.left) + "px");
      penanda.style.setProperty("--w", r.width + "px");
      penanda.style.setProperty("--h", r.height + "px");
    };
    seg.addEventListener("change", gerak);
    addEventListener("resize", gerak);
    requestAnimationFrame(gerak);
  });
}
pasangSegmen();

const garisProgres = $("garis-progres");
if (garisProgres) {
  const perbaruiProgres = () => {
    const maks = document.documentElement.scrollHeight - innerHeight;
    garisProgres.style.width = (maks > 0 ? Math.min(100, (scrollY / maks) * 100) : 0) + "%";
  };
  addEventListener("scroll", perbaruiProgres, { passive: true });
  addEventListener("resize", perbaruiProgres);
  perbaruiProgres();
}

const kartuAlat = document.querySelector(".alat");
if (kartuAlat && !kurangGerak) kartuAlat.addEventListener("pointermove", (e) => {
  const r = kartuAlat.getBoundingClientRect();
  kartuAlat.style.setProperty("--mx", (e.clientX - r.left) + "px");
  kartuAlat.style.setProperty("--my", (e.clientY - r.top) + "px");
});

const angkaUtama = $("angka-utama");
if (angkaUtama && !kurangGerak) {
  const hitungAngka = () => {
    angkaUtama.classList.add("terlihat");
    angkaUtama.querySelectorAll("b[data-hitung]").forEach((el, i) => {
      const nilai = Number(el.dataset.hitung.replace(",", "."));
      const ribu = el.hasAttribute("data-ribu"), persen = el.hasAttribute("data-persen");
      const mulai = performance.now() + i * 90, lama = 850;
      const langkah = (t) => {
        const x = Math.min(Math.max((t - mulai) / lama, 0), 1);
        const v = nilai * (1 - Math.pow(1 - x, 3));
        el.textContent = ribu ? bulat(Math.round(v))
          : persen ? desimal(v, 2) + "%" : String(Math.round(v));
        if (x < 1) requestAnimationFrame(langkah);
        else el.textContent = ribu ? "7.164" : persen ? "99,35%" : String(nilai);
      };
      requestAnimationFrame(langkah);
    });
  };
  if ("IntersectionObserver" in window) {
    const px = new IntersectionObserver((entri) => {
      entri.forEach((e) => { if (e.isIntersecting) { hitungAngka(); px.disconnect(); } });
    }, { threshold: 0.3 });
    px.observe(angkaUtama);
  } else hitungAngka();
} else if (angkaUtama) angkaUtama.classList.add("terlihat");
