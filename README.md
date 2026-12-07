# 🎙️ SuaraKita — Studio Suara Human-Interest Unlimited

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/akdesain/suarakita/blob/main/Voice_Studio_Colab.ipynb)

**SuaraKita** mengubah tulisan, dongeng anak, materi ajar guru, dan narasi konten menjadi audio hangat menggunakan **suaramu sendiri** — mudah dipahami siapa saja, **100% unlimited**, dan siap dijalankan di **Windows (`.exe`)**, **Google Colab (GPU T4 Gratis)**, maupun dibungkus menjadi aplikasi **Android (Google Play Store)**.

---

## ✨ Keunggulan Utama
- **Desain Human-Interest & Ramah Pemula**: Alur 3 langkah sederhana (Rekam Suara → Tulis Cerita → Dengarkan & Bagikan), lengkap dengan mode Terang/Gelap.
- **Rekam Mikrofon Langsung + Template 1-Klik**: Tersedia panduan baca 10 detik dan template *Dongeng Anak*, *Materi Guru*, *Narasi Konten*, dan *Ucapan Keluarga*.
- **Tombol Suasana Manusiawi**: 😊 Ceria, 🌙 Tenang, 🤫 Berbisik, 🎭 Dramatis, ⏸ Jeda Napas, 🐢 Pelan.
- **GPU Batching Turbo & Aman 4 GB VRAM**: Otomatis membatasi sampel suara 15 detik & memproses kalimat per batch agar cepat di RTX 3050 4 GB maupun Colab T4 16 GB.
- **Siap Rilis Google Play Store**: Dilengkapi project Android Capacitor (`android-app/`), persetujuan etika suara, serta halaman Kebijakan Privasi (`docs/privacy.html`).

---

## 💻 1. Jalankan di Windows (Aplikasi Desktop)
- Klik 2× **`SuaraKita.exe`** (langsung membuka jendela aplikasi desktop tanpa jendela CMD hitam).
- Atau jalankan **`setup_and_run.bat`** untuk instalasi pertama kali di komputer baru.

## ☁️ 2. Jalankan Cepat di Google Colab (Gratis GPU T4 16 GB)
1. Klik tombol **Open in Colab** di atas (atau unggah `Voice_Studio_Colab.ipynb` ke Google Colab).
2. Aktifkan **Runtime → Change runtime type → T4 GPU**.
3. Jalankan Sel 1 & Sel 2 — cache model otomatis tersimpan di Google Drive Anda.

## 📱 3. Rilis ke Google Play Store (Android `.aab` / `.apk`)
Lihat panduan lengkap & teks listing Play Store siap pakai di **[android-app/PLAY_STORE_GUIDE.md](android-app/PLAY_STORE_GUIDE.md)**.

## 🌐 4. Rilis ke GitHub & Aktifkan Halaman Privacy Policy
```powershell
cd voice-studio
git config user.name "NAMA_ANDA"
git config user.email "EMAIL_GITHUB"
git add .
git commit -m "Release SuaraKita v2.0 (Human-Interest UI + Android Play Store + Colab)"
git remote add origin https://github.com/akdesain/suarakita.git
git branch -M main
git push -u origin main
```
Lalu buka **Settings → Pages** di GitHub Anda → pilih branch `main` dan folder `/docs` untuk mengaktifkan link Kebijakan Privasi Play Store (`https://akdesain.github.io/suarakita/privacy.html`).
