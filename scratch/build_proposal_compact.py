import docx
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def set_cell_margins(cell, top=40, bottom=40, left=70, right=70):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('w:top', top), ('w:bottom', bottom), ('w:left', left), ('w:right', right)]:
        node = OxmlElement(m)
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def set_cell_shading(cell, color_hex):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)

def set_table_borders(table, color="A0A0A0"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'  <w:insideV w:val="none"/>'
        f'  <w:left w:val="none"/>'
        f'  <w:right w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)

doc = docx.Document()

# Margin Standar Proposal: Kiri 4cm, Atas 4cm, Kanan 3cm, Bawah 3cm (Letter 21.59 x 27.94 cm)
section = doc.sections[0]
section.page_width = Cm(21.59)
section.page_height = Cm(27.94)
section.top_margin = Cm(4.0)
section.bottom_margin = Cm(3.0)
section.left_margin = Cm(4.0)
section.right_margin = Cm(3.0)

# Base Normal Style
style_normal = doc.styles['Normal']
style_normal.font.name = 'Times New Roman'
style_normal.font.size = Pt(12)
style_normal.font.color.rgb = RGBColor(0, 0, 0)

def add_title(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.15
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(13)
    run.bold = True
    return p

def add_subtitle(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.15
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(11)
    run.bold = True
    return p

def add_h1(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.space_before = Pt(5)
    pf.space_after = Pt(1)
    pf.line_spacing = 1.15
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(12)
    run.bold = True
    return p

def add_h2(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.space_before = Pt(3)
    pf.space_after = Pt(1)
    pf.line_spacing = 1.15
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(12)
    run.bold = True
    return p

def add_body(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.15
    pf.first_line_indent = Cm(0.75)
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(12)
    return p

def add_item(label, title, desc):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(1.5)
    pf.line_spacing = 1.15
    pf.left_indent = Cm(0.75)
    pf.first_line_indent = Cm(-0.5)
    
    rl = p.add_run(f"{label} ")
    rl.font.name = 'Times New Roman'
    rl.font.size = Pt(12)
    rl.bold = True
    
    if title:
        rt = p.add_run(f"{title}: ")
        rt.font.name = 'Times New Roman'
        rt.font.size = Pt(12)
        rt.bold = True
        
    rd = p.add_run(desc)
    rd.font.name = 'Times New Roman'
    rd.font.size = Pt(12)
    return p

# ==================== KONTEN DOKUMEN PROPOSAL ====================

add_title("PROPOSAL PROYEK AKHIR PEMROGRAMAN MOBILE 2")
add_subtitle("KAWANGIZI: APLIKASI MOBILE SKRINING KELAYAKAN KONSUMSI DAN PEMINDAI NUTRISI MAKANAN BERGIZI BERBASIS FLUTTER DAN COMPUTER VISION YOLOV8")

# 1. Judul dan Identitas Proyek
add_h1("1. Judul dan Identitas Proyek")
add_item("a.", "Nama Aplikasi", "KawanGizi (Mobile Validator Pangan Bergizi).")
add_item("b.", "Pengusul & NIM", "Ayip Muhammad (2305059) & Muhammad Ihya 'Ulumuddin (2305073) – S1 Informatika, Fakultas Teknik, Universitas Siliwangi.")
add_item("c.", "Deskripsi Singkat", 
    "KawanGizi adalah aplikasi mobile Android berbasis Flutter dan Dart sebagai instrumen validasi tahap akhir (last-mile validation) program Makanan Bergizi Gratis (MBG) di sekolah. "
    "Aplikasi mengintegrasikan Computer Vision YOLOv8 dan basis data nutrisi Kementerian Kesehatan untuk memverifikasi mutu kelayakan fisik boks makanan secara instan, mendeteksi anomali kebusukan visual, "
    "serta menaksir estimasi makronutrisi per porsi. KawanGizi dilengkapi fitur pemantau batas aman konsumsi (holding timer 4 jam), rekonsiliasi presensi siswa, pengesahan Berita Acara Serah Terima (BAST) digital, "
    "pelaporan insiden pangan darurat ke Satgas, serta forum komunitas kolaboratif antarguru validator sekolah.")

# 2. Latar Belakang dan Permasalahan
add_h1("2. Latar Belakang dan Permasalahan")

add_h2("a. Permasalahan yang Ingin Diselesaikan")
add_body(
    "Rentetan insiden keracunan pangan massal pada program makanan bergizi anak sekolah—seperti kasus keracunan lebih dari 140 siswa di SMAN 1 Tukdana Kabupaten Indramayu akibat lauk katering yang berbau tak sedap—menunjukkan celah kritis pada rantai pasok makanan. "
    "Penurunan kualitas makanan umumnya bermula dari lamanya durasi pengiriman dari dapur penyedia (SPPG), temperatur boks yang tidak terjaga selama transit, serta kelembapan wadah yang memicu kolonisasi bakteri patogen. Masalah mendasar di lapangan adalah ketiadaan alat validasi tahap akhir (last-mile validation) yang objektif, cepat, dan terstandarisasi sebelum makanan dibagikan kepada para siswa.")

add_h2("b. Alasan Aplikasi Perlu Dikembangkan")
add_body(
    "Pemeriksaan makanan di sekolah selama ini hanya mengandalkan observasi visual manual dengan mata telanjang oleh guru piket. Cara konvensional ini memiliki subjektivitas tinggi, memakan waktu, dan rentan kelalaian manusia (human error), sehingga tanda awal pembusukan mikrobiologis kerap lolos dari pengamatan. Selain itu, sekolah tidak memiliki instrumen saintifik untuk mengukur pemenuhan Angka Kecukupan Gizi (AKG). "
    "KawanGizi hadir memberikan otomasi skrining cerdas melalui kamera smartphone dan algoritma YOLOv8. Verifikasi fisik hidangan dan estimasi gizi dapat dilakukan dalam hitungan detik secara objektif guna mencegah bahaya keracunan pangan sekaligus mendokumentasikan serah terima logistik secara transparan.")

add_h2("c. Target Pengguna Aplikasi")
add_body(
    "Target pengguna KawanGizi meliputi: (1) Guru Validator Sekolah sebagai operator penerima makanan yang memindai boks dengan kamera AI, memantau holding time, merekap presensi per kelas, dan menandatangani BAST digital; "
    "(2) SPPG / Vendor Katering yang menerima bukti rekonsiliasi porsi riil dan umpan balik kelayakan makanan secara seketika; serta (3) Satgas MBG & Dinas Terkait yang menerima sinyal eskalasi darurat bilamana ditemukan makanan rusak untuk tindakan karantina preventif.")

# 3. Tujuan dan Fitur Aplikasi
add_h1("3. Tujuan dan Fitur Aplikasi")

add_h2("a. Tujuan Pengembangan Aplikasi")
add_body(
    "Tujuan proyek ini adalah: (1) Membangun aplikasi mobile berbasis Flutter yang ringan, responsif, dan mudah dioperasikan oleh validator sekolah; "
    "(2) Mengintegrasikan model Computer Vision YOLOv8 untuk memverifikasi mutu kelayakan fisik makanan dan menaksir nilai nutrisi makro per porsi; "
    "(3) Menyediakan digitalisasi logistik yang mencakup pemantau holding time, rekonsiliasi presensi siswa, dan BAST digital nir-kertas; serta "
    "(4) Menyediakan kanal pelaporan darurat pangan yang terhubung langsung ke Satgas dan forum komunitas validator.")

add_h2("b. Daftar Fitur Utama dan Fungsionalitas")
add_item("1.", "Holding Timer Countdown", "Penghitung mundur sirkular 4 jam sejak makanan matang di dapur katering (status Aman, Waspada, Kedaluwarsa) guna mencegah makanan dikonsumsi melewati batas aman bakteriologis.")
add_item("2.", "AI Food Quality Scanner", "Pemindai kamera berbasis YOLOv8 dengan visual bounding box yang menyajikan rekomendasi status kelayakan (Layak/Basi) dan kartu estimasi nutrisi (energi, protein, karbohidrat, lemak, serat).")
add_item("3.", "Rekonsiliasi Distribusi & BAST", "Pencatatan presensi siswa per rombel (kuota, hadir, sakit, izin), penghitungan sisa porsi dan alokasi surplus (staf/sore), serta pengesahan dokumen BAST via tanda tangan digital layar sentuh.")
add_item("4.", "Lapor Insiden Darurat", "Formulir cepat pelaporan anomali makanan (berlendir, asam, benda asing) disertai bukti foto yang langsung meneruskan alert ke Satgas BGN.")
add_item("5.", "Forum Komunitas Validator", "Ruang diskusi antarguru validator se-wilayah dengan filter kategori topik (SOP Suhu Holding, Presensi, Menu Alergi) guna memperkuat mitigasi kendala lapangan.")

add_h2("c. Gambaran Alur Penggunaan Aplikasi (Workflow)")
add_body(
    "Alur kerja operasional aplikasi KawanGizi: (1) Validator login menggunakan akun resmi sekolah; (2) Pada beranda, validator memeriksa status sesi distribusi dan batas holding time boks yang tiba; "
    "(3) Validator membuka menu Skrining untuk memotret boks makanan sampel dan memperoleh status kelayakan AI beserta estimasi gizi; "
    "(4) Validator membuka menu Riwayat untuk mengisi rekap presensi kelas, menentukan alokasi sisa porsi, dan membubuhkan tanda tangan digital BAST; serta "
    "(5) Jika hidangan terindikasi rusak, tombol Lapor Insiden ditekan untuk mengunci distribusi dan memicu karantina pangan.")

# 4. Rancangan Teknologi
add_h1("4. Rancangan Teknologi")
add_item("a.", "Mobile Client (Flutter & Dart)", "Dibangun dengan Flutter SDK (Dart 3.x) berkinerja rendering native (60–120 FPS), konsistensi antarmuka Material 3, serta integrasi pustaka kamera dan kanvas tanda tangan digital yang stabil.")
add_item("b.", "Backend REST API (Golang & PostgreSQL)", "Layanan server berbasis Go (Golang) REST API memanfaatkan goroutines untuk menangani lonjakan konkurensi ribuan request sekolah secara simultan, dengan PostgreSQL sebagai basis data relasional berintegritas tinggi.")
add_item("c.", "Kecerdasan Buatan (YOLOv8 & Gizi Kemenkes)", "Model YOLOv8 dilatih khusus mengenali komponen hidangan MBG dan anomali visual kebusukan. Dijalankan pada microservice Python berlatensi rendah (< 1 detik) dan dipadukan dengan dataset nutrisi Kementerian Kesehatan.")
add_item("d.", "Clean Architecture", "Pemisahan arsitektur tiga lapisan: Presentation Layer (Widgets, Screens, Controllers), Domain Layer (Entities dan Use Cases bisnis murni), dan Data Layer (Repositories, Data Sources REST API, Model DTOs).")
add_item("e.", "State Management (Provider)", "Status aplikasi dikelola secara reaktif menggunakan Provider dan ChangeNotifier karena terbukti stabil, hemat alokasi memori, dan selaras dengan pemisahan lapisan Clean Architecture.")

# 5. Rancangan Arsitektur dan Alur Sistem
add_h1("5. Rancangan Arsitektur dan Alur Sistem")

add_h2("a. Gambaran Arsitektur dan Alur Sistem")
add_body(
    "Sistem KawanGizi mengadopsi three-tier decoupled architecture: (1) Client Tier berupa aplikasi mobile Flutter yang menangani antarmuka, kamera, tanda tangan BAST, dan cache lokal; "
    "(2) Application Tier berupa API Gateway Golang yang mengelola otentikasi JWT, validasi logika bisnis rekonsiliasi, dan basis data PostgreSQL; serta "
    "(3) AI Inference Tier berupa layanan mikro Python yang mengeksekusi inferensi model YOLOv8. Alur kerja dimulai saat validator memotret boks makanan melalui aplikasi Flutter. "
    "Berkas citra dikompresi dan dikirimkan via HTTP POST multipart ke API Gateway Golang, lalu diteruskan ke microservice YOLOv8. Hasil deteksi bounding box dan status kelayakan dipadukan dengan tabel nutrisi, "
    "disimpan ke PostgreSQL, dan dikembalikan sebagai respons JSON untuk dirender di layar aplikasi. Validator selanjutnya menyelesaikan rekonsiliasi presensi dan tanda tangan BAST.")

add_h2("b. Komunikasi Antar-Komponen dan Skema Basis Data")
add_body(
    "Komunikasi antar-komponen memanfaatkan protokol RESTful API berbasis JSON via HTTP/HTTPS dengan otentikasi Bearer Token (JWT). Pengunggahan citra menggunakan format multipart/form-data terkompresi guna efisiensi bandwidth. "
    "Skema basis data relasional PostgreSQL tersusun atas empat tabel utama: (1) Tabel Users untuk data akun validator; (2) Tabel Scans untuk riwayat pemindaian, foto, status kelayakan, dan estimasi gizi; "
    "(3) Tabel Class Distributions & BAST untuk rekonsiliasi presensi, kuota, hadir, sakit, izin, sisa porsi, dan berkas tanda tangan; serta (4) Tabel Posts & Discussions untuk forum komunitas validator.")

# 6. Rencana Implementasi
add_h1("6. Rencana Implementasi")

add_h2("a. Tahapan Pengembangan Aplikasi")
add_body("Pengembangan proyek akhir KawanGizi dilaksanakan selama lima minggu kerja secara terstruktur sebagaimana tercantum pada tabel berikut:")

# Tabel Tahapan Implementasi
table_tahap = doc.add_table(rows=6, cols=4)
table_tahap.alignment = WD_TABLE_ALIGNMENT.CENTER
set_table_borders(table_tahap)

headers_tahap = ["Minggu", "Tahapan", "Aktivitas Utama", "Target Luaran"]
col_widths_tahap = [Cm(1.8), Cm(3.6), Cm(5.6), Cm(3.6)]

for c_idx, title in enumerate(headers_tahap):
    cell = table_tahap.cell(0, c_idx)
    cell.width = col_widths_tahap[c_idx]
    set_cell_margins(cell, top=40, bottom=40, left=70, right=70)
    set_cell_shading(cell, "EAEAEA")
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.05
    r = p.add_run(title)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(9)
    r.bold = True

data_tahap = [
    ("Minggu 1", "Analisis & Desain", "Analisis kebutuhan validator, perancangan UI/UX Figma, dan penentuan API contract.", "Dokumen spesifikasi & UI Figma"),
    ("Minggu 2", "Backend & AI", "Pengembangan REST API Golang, skema PostgreSQL, dan endpoint inferensi YOLOv8.", "API & microservice AI aktif"),
    ("Minggu 3", "Frontend Flutter", "Konstruksi Clean Architecture, integrasi Provider, modul Beranda, Scanner, Riwayat, Komunitas.", "Purwarupa mobile Flutter"),
    ("Minggu 4", "Integrasi & Uji", "Penghubungan Flutter dengan REST API, pengujian black-box, dan evaluasi latensi.", "Aplikasi terintegrasi & hasil uji"),
    ("Minggu 5", "Evaluasi & Dok", "Perbaikan bug minor, optimalisasi build APK Release, dan penyusunan laporan akhir.", "APK Release & dokumen laporan")
]

for r_idx, row_data in enumerate(data_tahap):
    for c_idx, val in enumerate(row_data):
        cell = table_tahap.cell(r_idx + 1, c_idx)
        cell.width = col_widths_tahap[c_idx]
        set_cell_margins(cell, top=35, bottom=35, left=70, right=70)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx == 0 else WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(val)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(8.5)

doc.add_paragraph().paragraph_format.space_after = Pt(1)

add_h2("b. Pembagian Tugas Anggota Kelompok")
add_body("Pembagian tanggung jawab anggota kelompok ditetapkan untuk menjamin efektivitas implementasi proyek:")

# Tabel Pembagian Tugas
table_tugas = doc.add_table(rows=3, cols=3)
table_tugas.alignment = WD_TABLE_ALIGNMENT.CENTER
set_table_borders(table_tugas)

headers_tugas = ["Nama & NIM", "Peran", "Fokus Tugas dan Kontribusi"]
col_widths_tugas = [Cm(3.8), Cm(3.6), Cm(7.2)]

for c_idx, title in enumerate(headers_tugas):
    cell = table_tugas.cell(0, c_idx)
    cell.width = col_widths_tugas[c_idx]
    set_cell_margins(cell, top=40, bottom=40, left=70, right=70)
    set_cell_shading(cell, "EAEAEA")
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.05
    r = p.add_run(title)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(9)
    r.bold = True

data_tugas = [
    ("Ayip Muhammad\n(NIM: 2305059)", "Mobile Frontend & UI/UX Specialist", 
     "Merancang UI Figma, membangun Clean Architecture Flutter, manajemen state Provider, modul Beranda holding timer, kamera scanner AI, formulir rekonsiliasi dan kanvas tanda tangan BAST, serta pengujian antarmuka mobile."),
    ("Muhammad Ihya 'Ulumuddin\n(NIM: 2305073)", "Backend Engineer & AI Specialist", 
     "Merancang REST API Golang, desain basis data PostgreSQL, penyiapan microservice inferensi YOLOv8, integrasi API client pada data source Flutter, serta pengujian integritas transaksi dan latensi server.")
]

for r_idx, row_data in enumerate(data_tugas):
    for c_idx, val in enumerate(row_data):
        cell = table_tugas.cell(r_idx + 1, c_idx)
        cell.width = col_widths_tugas[c_idx]
        set_cell_margins(cell, top=35, bottom=35, left=70, right=70)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx == 0 else WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(val)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(8.5)

doc.add_paragraph().paragraph_format.space_after = Pt(1)

add_h2("c. Target Hasil Akhir yang Ingin Dicapai")
add_body(
    "Target luaran proyek akhir adalah aplikasi mobile Flutter KawanGizi siap pasang (APK Release) terintegrasi penuh dengan backend Golang dan mesin AI YOLOv8. Purwarupa ini mampu mendemonstrasikan validasi mutu hidangan secara objektif (< 1 detik per pemindaian), hitung mundur holding time 4 jam, rekonsiliasi presensi siswa dan pengesahan BAST digital nir-kertas, serta pelaporan insiden darurat pangan secara efektif.")

doc.save('dokumen/proposal-mobile/PROPOSAL_DISINI_5_HALAMAN.docx')
print('Successfully saved to dokumen/proposal-mobile/PROPOSAL_DISINI_5_HALAMAN.docx!')

try:
    doc.save('dokumen/proposal-mobile/PROPOSAL_DISINI.docx')
    print('Also updated PROPOSAL_DISINI.docx successfully!')
except PermissionError:
    print('Notice: PROPOSAL_DISINI.docx is currently locked by Word. Please close Word so it can be updated directly.')
