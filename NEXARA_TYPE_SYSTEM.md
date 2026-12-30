# NEXARA TYPE SYSTEM
## Spesifikasi Sistem Tipe Data — Draft v1.0

### 1. Tujuan
Sistem tipe data menentukan jenis nilai yang dapat disimpan,
dihitung, dibandingkan, dan diproses oleh program NEXARA.

### 2. Tipe Data Dasar

| Tipe | Fungsi |
|---|---|
| NUMBER | Bilangan bulat dan desimal |
| STRING | Teks |
| BOOLEAN | True atau False |
| LIST | Kumpulan nilai berurutan |
| OBJECT | Kumpulan properti dan nilai |

### 3. Aturan Nilai
1. Setiap nilai harus memiliki tipe yang dapat dikenali.
2. Variabel memperoleh tipe berdasarkan nilai awalnya.
3. Perubahan nilai variabel harus mengikuti aturan tipe.
4. Konversi tipe tidak dilakukan secara diam-diam.
5. Kesalahan tipe harus menghasilkan pesan kesalahan yang jelas.

### 4. Aturan Operasi
- NUMBER mendukung operasi matematika.
- STRING mendukung penggabungan teks.
- BOOLEAN mendukung operasi logika.
- LIST mendukung akses dan perubahan elemen.
- OBJECT mendukung akses dan perubahan properti.
- Operasi yang tidak sesuai tipe harus ditolak.

### 5. Perbandingan
- NUMBER dapat dibandingkan dengan NUMBER.
- STRING dapat dibandingkan dengan STRING.
- BOOLEAN dapat dibandingkan dengan BOOLEAN.
- Tipe berbeda tidak otomatis dikonversi untuk perbandingan.

### 6. LIST dan OBJECT
LIST menyimpan kumpulan nilai berdasarkan indeks.
OBJECT menyimpan nilai berdasarkan nama properti.

Pada tahap awal, LIST dan OBJECT dapat berisi nilai
dengan tipe berbeda. Aturan tipe yang lebih ketat dapat
ditambahkan pada versi berikutnya.

### 7. Kesalahan Tipe
Sistem harus dapat mendeteksi:
- Operasi matematika terhadap tipe yang tidak sesuai.
- Penggunaan nilai yang belum tersedia.
- Perubahan tipe variabel yang tidak diizinkan.
- Akses indeks atau properti yang tidak valid.
- Pemanggilan fungsi dengan argumen yang salah.

### 8. Pengembangan Selanjutnya
- Tipe data desimal.
- Tipe data khusus dan buatan pengguna.
- Deklarasi tipe eksplisit.
- Pemeriksaan tipe sebelum program dijalankan.
- Sistem memori dan pengelolaan nilai.
- Tipe data untuk kriptografi dan jaringan.

### 9. Status
Dokumen ini adalah rancangan awal.
Aturan final harus disesuaikan dengan implementasi interpreter,
pengujian regresi, dan keputusan desain NEXARA.

Tidak ada klaim bahwa seluruh fitur di atas sudah diterapkan.
