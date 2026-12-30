# NEXARA — Official Grammar Specification
Version: 1.0
Date: 2026-12-28
Status: Draft — foundational specification

## 1. Identitas bahasa

NEXARA adalah bahasa pemrograman berbasis glyph asli.
Kode sumber kanonis menggunakan karakter NEXARA, bukan
kata kunci atau operator ASCII sebagai pengganti.

## 2. Prinsip penulisan

1. Spasi bersifat opsional jika batas token tetap jelas.
2. Baris baru dan indentasi digunakan untuk keterbacaan.
3. Simbol operasi menggunakan glyph native NEXARA.
4. Struktur blok harus memiliki pembuka dan penutup.
5. Setiap pernyataan diakhiri NX-P01.
6. Teks literal berada di antara NX-P08.
7. Nama identifier dibentuk dari glyph alfabet NEXARA.
8. Kode sumber tidak boleh bergantung pada transliterasi Latin.

## 3. Batas token

Lexer mengenali:
- NUMBER
- STRING
- IDENT
- MATHEMATICS
- LOGIC
- PUNCTUATION
- PROGRAMMING
- CONTROL

Spasi diabaikan di luar teks literal.
Rangkaian glyph alfabet membentuk satu IDENT.
Batas identifier harus dapat dikenali secara deterministik.

## 4. Struktur program

PROGRAM:
    NX-E01 STATEMENT* NX-E02

STATEMENT:
    VARIABLE
    LIST
    OBJECT
    PROPERTY_ASSIGNMENT
    LIST_ASSIGNMENT
    OUTPUT
    FUNCTION
    RETURN
    LOOP
    BREAK
    CONDITIONAL

## 5. Variabel

Bentuk saat ini:

NX-C01 IDENT NX-M08 EXPRESSION NX-P01

NX-C01 = Azhora
NX-M08 = Hyrak
NX-P01 = Arel

## 6. LIST

Bentuk saat ini:

NX-C12 IDENT NX-M08
NX-P04 EXPRESSION_LIST NX-P05 NX-P01

NX-C12 = Lhyven
NX-P04 = Durel
NX-P05 = Eshar
NX-P10 = Javel

Catatan:
Penggunaan NX-C12 untuk LIST masih bersifat sementara.
Makna final type_declare akan ditetapkan dalam revisi grammar.

## 7. OBJECT

Bentuk saat ini:

NX-C13 IDENT NX-M08
NX-P04 PROPERTY_LIST NX-P05 NX-P01

Setiap property:
IDENT NX-M08 EXPRESSION

Property tidak boleh memiliki nama duplikat.

## 8. PROPERTY

Pembacaan:
NX-C14 IDENT NX-P04 IDENT NX-P05

Perubahan:
NX-C14 IDENT NX-P04 IDENT NX-P05
NX-M08 EXPRESSION NX-P01

## 9. LIST INDEX

Pembacaan:
NX-C15 IDENT NX-P04 EXPRESSION NX-P05

Perubahan:
NX-C15 IDENT NX-P04 EXPRESSION NX-P05
NX-M08 EXPRESSION NX-P01

## 10. OUTPUT

NX-C27 EXPRESSION NX-P01

## 11. FUNCTION

Deklarasi:
NX-C03 IDENT NX-P04 PARAMETER_LIST NX-P05 BLOCK

Pemanggilan:
NX-C04 IDENT NX-P04 ARGUMENT_LIST NX-P05

Pengembalian:
NX-C05 EXPRESSION NX-P01

Parameter duplikat tidak diperbolehkan.

## 12. BLOCK

BLOCK:
    NX-C10 STATEMENT* NX-C11

NX-C10 = Jhyra
NX-C11 = Khezon

Blok bersarang harus diproses dengan kedalaman yang benar.

## 13. LOOP

NX-C06 EXPRESSION BLOCK

NX-C07 NX-P01 digunakan untuk menghentikan loop.

## 14. CONDITIONAL

NX-L13 EXPRESSION BLOCK
[ NX-L14 BLOCK ]

NX-L13 = Mhyron
NX-L14 = Nhekar

## 15. Operator dan prioritas

Prioritas dari terendah ke tertinggi:

1. NX-L04 — OR
2. NX-L06 — XOR
3. NX-L03 — AND
4. NX-M08 sampai NX-M13 — perbandingan
5. NX-M01 dan NX-M02 — tambah dan kurang
6. NX-M03, NX-M04, NX-M07 — kali, bagi, modulo
7. NX-M05 — pangkat
8. NX-M19 — negasi numerik

Prioritas dan associativity harus diuji sebelum dinyatakan final.

## 16. Aturan glyph

Setiap glyph memiliki:
- ID unik
- codepoint
- bentuk visual
- nama resmi
- pengucapan
- fungsi
- kategori
- contoh pemakaian

Glyph yang belum didukung parser tidak boleh dianggap
sudah menjadi fitur bahasa.

## 17. Sistem tipe data

Target tipe dasar:
- NUMBER
- STRING
- BOOLEAN
- LIST
- OBJECT

Aturan konversi, kompatibilitas operasi, deklarasi tipe,
dan validasi assignment akan ditentukan dalam Type System
Specification tersendiri.

## 18. Struktur dan format

Format terstruktur merupakan standar resmi.
Indentasi membantu manusia membaca kode, tetapi bukan
pengganti glyph pembuka dan penutup blok.

Spasi opsional tidak berarti pemisahan token boleh ambigu.

## 19. Kompatibilitas

Grammar ini mendokumentasikan perilaku interpreter saat ini.
Perubahan grammar harus:
1. Mempertahankan program lama yang valid.
2. Memiliki pengujian regresi.
3. Memiliki contoh program.
4. Memiliki catatan perubahan.
5. Tidak mengubah ID atau arti glyph secara diam-diam.

## 20. Status implementasi

Grammar dasar: terdokumentasi.
Lexer: sudah tersedia, perlu penguatan.
Parser: sudah mendukung fitur dasar.
Type System: belum selesai.
Compiler mandiri: belum selesai.
Font dan editor native: belum selesai.

Dokumen ini adalah fondasi spesifikasi, bukan klaim
bahwa seluruh grammar sudah selesai diimplementasikan.
