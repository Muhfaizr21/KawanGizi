import docx
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def set_cell_margins(cell, top=60, bottom=60, left=100, right=100):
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

def set_table_borders(table, color="B0B0B0"):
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
    pf.space_after = Pt(10)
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
    pf.space_before = Pt(7)
    pf.space_after = Pt(2)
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
    pf.space_before = Pt(4)
    pf.space_after = Pt(1.5)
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
    pf.space_after = Pt(3)
    pf.line_spacing = 1.15
    pf.first_line_indent = Cm(0.8)
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(12)
    return p

def add_item(label, title, desc):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.15
    pf.left_indent = Cm(0.8)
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
add_item("b.", "Identitas Pengusul", "Program Studi Informatika, Fakultas Teknik, Universitas Siliwangi.")

p_id = doc.add_paragraph()
p_id.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
p_id.paragraph_format.left_indent = Cm(1.2)
p_id.paragraph_format.space_after = Pt(2)
p_id.paragraph_format.line_spacing = 1.15
r_id = p_id.add_run("1. Ayip Muhammad\t\t\t(NIM: 2305059)\n2. Muhammad Ihya 'Ulumuddin\t\t(NIM: 2305073)")
r_id.font.name = 'Times New Roman'
r_id.font.size = Pt(12)

add_item("c.", "Deskripsi Singkat Aplikasi", 
    "KawanGizi adalah aplikasi mobile Android berbasis Flutter dan Dart yang dirancang sebagai instrumen mitigasi proaktif dan validasi tahap akhir "
    "(last-mile validation) program Makanan Bergizi Gratis (MBG) di sekolah. Mengintegrasikan Computer Vision YOLOv8 dan basis data nutrisi Kementerian Kesehatan, "
    "aplikasi ini membantu guru validator memverifikasi kelayakan fisik makanan secara instan, mendeteksi anomali kebusukan visual, serta mengalkulasi taksiran "
    "makronutrisi per porsi. KawanGizi juga dilengkapi penghitung mundur batas aman konsumsi (holding time 4 jam), rekonsiliasi presensi siswa, pengesahan Berita Acara "
    "Serah Terima (BAST) berbekal tanda tangan digital, kanal pelaporan insiden darurat pangan, serta forum komunitas kolaboratif antarguru validator.")

# 2. Latar Belakang dan Permasalahan
add_h1("2. Latar Belakang dan Permasalahan")

add_h2("a. Permasalahan yang Ingin Diselesaikan")
add_body(
    "Kasus keracunan makanan pada anak usia sekolah masih menjadi ancaman serius di Indonesia. Rentetan insiden Kejadian Luar Biasa (KLB) keracunan pangan—seperti "
    "kasus keracunan lebih dari 140 siswa di SMAN 1 Tukdana Kabupaten Indramayu akibat lauk katering yang berbau tak sedap—menunjukkan celah fatal pada rantai pasok "
    "makanan massal. Penurunan mutu makanan dipicu oleh lamanya jeda pengiriman dari fasilitas katering penyedia (SPPG), temperatur boks yang tidak terkontrol, serta "
    "kelembapan wadah yang memicu kolonisasi bakteri patogen. Celah paling kritis di lapangan adalah ketiadaan alat validasi tahap akhir (last-mile validation) yang cepat, "
    "objektif, dan terstandarisasi sebelum hidangan dibagikan kepada para siswa.")

add_h2("b. Alasan Aplikasi Perlu Dikembangkan")
add_body(
    "Pemeriksaan makanan di sekolah selama ini hanya mengandalkan observasi visual manual dengan mata telanjang oleh guru piket. Metode ini memiliki subjektivitas tinggi, "
    "memakan waktu, dan rentan kelalaian manusia (human error), sehingga indikasi awal pembusukan mikrobiologis kerap lolos. Selain itu, sekolah tidak memiliki acuan "
    "saintifik untuk memverifikasi kecukupan gizi porsi terhadap Angka Kecukupan Gizi (AKG). Pengembangan KawanGizi sangat mendesak guna menghadirkan instrumen skrining cerdas "
    "di genggaman guru validator. Memanfaatkan kamera smartphone dan inferensi YOLOv8, verifikasi kelayakan fisik dan kalkulasi gizi dapat dilakukan dalam hitungan detik secara "
    "akurat dan objektif, mencegah bahaya keracunan pangan, serta mendokumentasikan serah terima logistik secara transparan.")

add_h2("c. Target Pengguna Aplikasi")
add_item("1.", "Guru dan Staf Validator Sekolah", 
    "Operator di sekolah yang bertugas memindai sampel boks makanan dengan kamera AI, memantau holding time, mencatat rekonsiliasi presensi siswa, dan menandatangani BAST digital.")
add_item("2.", "Satuan Pelayanan Program Gizi (SPPG) / Vendor Katering", 
    "Penyedia katering makanan yang menerima bukti rekonsiliasi porsi riil terdistribusi dan umpan balik status kelayakan secara transparan.")
add_item("3.", "Satuan Tugas (Satgas) MBG dan Dinas Terkait", 
    "Otoritas pengawas yang menerima sinyal eskalasi darurat bilamana ditemukan sampel makanan rusak untuk segera mengambil tindakan karantina preventif.")

# 3. Tujuan dan Fitur Aplikasi
add_h1("3. Tujuan dan Fitur Aplikasi")

add_h2("a. Tujuan Pengembangan Aplikasi")
add_item("1.", "Membangun Aplikasi Mobile yang Ergonomis", 
    "Mengembangkan aplikasi mobile berbasis Flutter yang ringan, cepat, dan intuitif bagi guru validator di lingkungan sekolah.")
add_item("2.", "Mengintegrasikan Deteksi Mutu dan Nutrisi Berbasis AI", 
    "Mengimplementasikan model Computer Vision YOLOv8 untuk mendeteksi objek hidangan, memverifikasi tanda kebusukan fisik, dan mengestimasi nilai makronutrisi per porsi.")
add_item("3.", "Mendigitalisasi Logistik dan Rekonsiliasi Distribusi BAST", 
    "Menyediakan fitur pemantau holding time, rekonsiliasi porsi kehadiran siswa, alokasi porsi surplus, serta pengesahan dokumen BAST digital nir-kertas.")
add_item("4.", "Menyediakan Saluran Pelaporan Insiden dan Forum Komunitas", 
    "Menyediakan kanal pelaporan anomali pangan yang terhubung langsung ke Satgas serta ruang kolaborasi forum komunitas validator antarsekolah.")

add_h2("b. Daftar Fitur Utama dan Fungsionalitas")
add_item("1.", "Pemantau Batas Waktu Aman Konsumsi (Holding Timer Countdown)", 
    "Menampilkan hitung mundur sirkular 4 jam sejak makanan matang di dapur katering dengan indikator status (Aman, Waspada, Kedaluwarsa) guna mencegah makanan dikonsumsi melewati batas aman bakteriologis.")
add_item("2.", "Pemindai Mutu Pangan Cerdas (AI Food Quality Scanner)", 
    "Modul kamera yang menerapkan model YOLOv8 untuk mendeteksi hidangan dengan bounding box visual, menghasilkan rekomendasi status kelayakan (Layak/Basi), dan menyajikan kartu estimasi nutrisi (energi, protein, karbohidrat, lemak, serat).")
add_item("3.", "Rekonsiliasi Distribusi dan BAST Digital", 
    "Mencatat data presensi siswa per rombel kelas (kuota, hadir, sakit, izin), menghitung sisa porsi berlebih, mengelola alokasi surplus (staf atau sore), serta mengesahkan BAST dengan tanda tangan digital langsung pada layar sentuh.")
add_item("4.", "Pelaporan Insiden Cepat (Emergency Incident Escalation)", 
    "Formulir pelaporan anomali pangan (makanan berlendir, asam, atau mengandung benda asing) berbekal bukti foto dan catatan lapangan yang meneruskan alert penarikan hidangan ke Satgas BGN.")
add_item("5.", "Forum Komunitas Kolaborasi Validator", 
    "Wadah komunikasi antarguru validator se-wilayah dengan filter kategori topik (SOP Suhu Holding, Rekap Presensi, dan Menu Alergi) untuk memperkuat koordinasi lapangan.")

add_h2("c. Gambaran Alur Penggunaan Aplikasi (Workflow)")
add_body(
    "Alur kerja aplikasi KawanGizi dirancang sistematis: (1) Guru validator melakukan login akun resmi sekolah; (2) Pada beranda, validator memeriksa status sesi distribusi "
    "dan sisa holding time boks yang tiba; (3) Validator membuka menu Skrining untuk memotret sampel makanan, di mana sistem AI menampilkan status kelayakan serta estimasi gizi; "
    "(4) Validator membuka menu Riwayat untuk menginput rekonsiliasi kehadiran siswa tiap kelas, menentukan alokasi sisa porsi, dan membubuhkan tanda tangan digital pada BAST; "
    "(5) Jika hidangan terindikasi rusak, validator menekan tombol Lapor Insiden guna mengunci distribusi dan memicu protokol darurat.")

# 4. Rancangan Teknologi
add_h1("4. Rancangan Teknologi")

add_item("a.", "Mobile Client (Flutter & Dart)", 
    "Aplikasi mobile dibangun menggunakan Flutter SDK dengan bahasa Dart 3.x. Flutter dipilih karena performa rendering native tinggi (60–120 FPS), konsistensi antarmuka Material 3 di berbagai ponsel Android, serta integrasi modul kamera dan kanvas tanda tangan digital yang stabil.")

add_item("b.", "Backend RESTful API (Golang & PostgreSQL)", 
    "Layanan backend dibangun dengan bahasa Go (Golang) berarsitektur REST API. Efisiensi konkurensi goroutines pada Golang menjamin kemampuan server menangani ribuan permintaan pemindaian serentak pada jam makan siang tanpa bottleneck. PostgreSQL digunakan sebagai basis data relasional untuk menjaga integritas transaksi data master sekolah, riwayat pemindaian, rekapitulasi presensi, dan dokumen BAST.")

add_item("c.", "Kecerdasan Buatan (AI/Computer Vision YOLOv8)", 
    "Pemrosesan citra menggunakan model YOLOv8 yang dilatih mendeteksi komponen hidangan MBG dan anomali fisik kebusukan (perubahan tekstur, lendir, atau diskolorasi). Model AI dijalankan pada microservice Python berlatensi rendah (< 1 detik), lalu hasilnya dipadankan dengan tabel nutrisi Kementerian Kesehatan untuk memetakan taksiran gizi makro.")

add_item("d.", "Pola Arsitektur Perangkat Lunak (Clean Architecture)", 
    "Aplikasi Flutter disusun mengadopsi Clean Architecture dengan tiga lapisan terisolasi: Presentation Layer (UI Widgets, Screens, Controllers), Domain Layer (Entities dan Use Cases logika bisnis murni), dan Data Layer (Repositories, Data Sources REST API, dan Model DTOs).")

add_item("e.", "Manajemen Status (State Management)", 
    "Pengelolaan status aplikasi dikelola menggunakan kombinasi Provider dan ChangeNotifier. Pendekatan ini dipilih karena terbukti stabil, ringan, mudah ditelusuri alur datanya, hemat alokasi memori perangkat, serta selaras dengan pemisahan lapisan pada Clean Architecture.")

# 5. Rancangan Arsitektur dan Alur Sistem
add_h1("5. Rancangan Arsitektur dan Alur Sistem")

add_h2("a. Gambaran Arsitektur Sistem")
add_body(
    "Sistem KawanGizi mengadopsi arsitektur terdistribusi tiga lapis (three-tier decoupled architecture): (1) Client Tier berupa aplikasi mobile Flutter yang menangani "
    "interaksi pengguna, tangkapan kamera, kanvas tanda tangan BAST, dan penyimpanan cache lokal; (2) Application Tier berupa API Gateway Golang yang mengelola otentikasi JWT, "
    "validasi logika bisnis rekonsiliasi, orkestrasi pesan darurat, dan persistensi data ke PostgreSQL; serta (3) AI Inference Tier berupa layanan mikro Python mandiri yang mengeksekusi "
    "model YOLOv8 untuk memproses citra makanan dan mengembalikan bounding box, kelas deteksi, serta estimasi gizi.")

add_h2("b. Diagram Alur Sistem (System Flow)")
add_body(
    "Alur kerja bermula saat validator mengambil foto boks makanan melalui kamera aplikasi Flutter. Berkas citra dikompresi di sisi klien lalu dikirimkan via HTTP POST multipart "
    "ke API Gateway Golang. API Gateway meneruskan citra ke microservice AI YOLOv8 untuk diekstrak fiturnya. Keluaran inferensi berupa bounding box dan status mutu dipadukan dengan dataset "
    "nutrisi, disimpan ke PostgreSQL, dan dikembalikan ke aplikasi mobile sebagai respons JSON. Aplikasi menampilkan overlay deteksi objek, label kelayakan, dan ringkasan persentase AKG. "
    "Validator melanjutkan ke tahap rekonsiliasi porsi dan menandatangani BAST digital.")

add_h2("c. Gambaran Komunikasi Antar-Komponen")
add_body(
    "Seluruh komunikasi antar-komponen memanfaatkan protokol RESTful API berbasis JSON melalui jaringan HTTP/HTTPS. Akses terlindungi standar otentikasi Bearer Token (JWT) pada header HTTP. "
    "Pengunggahan citra memanfaatkan skema multipart/form-data yang terkompresi guna menghemat kuota internet dan mempercepat transmisi data di lingkungan sekolah.")

add_h2("d. Rancangan Basis Data")
add_item("1.", "Tabel Users", "Menyimpan akun validator (id, nama_lengkap, email, password_hash, role, nama_sekolah, created_at).")
add_item("2.", "Tabel Scans", "Menyimpan riwayat pemindaian boks (id, user_id, image_url, status_kelayakan, confidence, kalori, karbohidrat, protein, lemak, serat, catatan, created_at).")
add_item("3.", "Tabel Class Distributions & BAST", "Menyimpan rekonsiliasi kelas (id, scan_id, nama_kelas, kuota, hadir, sakit, izin, sisa_porsi, alokasi_sisa, tanda_tangan_url, created_at).")
add_item("4.", "Tabel Posts & Discussions", "Menyimpan forum komunitas validator (id, user_id, judul, kategori_topik, isi_konten, likes_count, created_at).")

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
    set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
    set_cell_shading(cell, "EAEAEA")
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.1
    r = p.add_run(title)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(9.5)
    r.bold = True

data_tahap = [
    ("Minggu 1", "Analisis & Desain", "Analisis kebutuhan validator sekolah, perancangan UI/UX Figma, dan penentuan API contract.", "Dokumen spesifikasi & UI Figma"),
    ("Minggu 2", "Backend & AI", "Pengembangan REST API Golang, skema PostgreSQL, dan konfigurasi endpoint inferensi YOLOv8.", "Endpoint API & microservice AI aktif"),
    ("Minggu 3", "Frontend Flutter", "Konstruksi Clean Architecture, integrasi Provider, implementasi Beranda, Scanner, Riwayat, dan Komunitas.", "Purwarupa mobile Flutter fungsional"),
    ("Minggu 4", "Integrasi & Uji", "Penghubungan Flutter dengan REST API, pengujian black-box, dan optimalisasi latensi inferensi.", "Aplikasi terintegrasi & hasil uji fungsi"),
    ("Minggu 5", "Evaluasi & Dok", "Perbaikan bug minor, optimalisasi build APK Release, dan penyusunan laporan akhir proyek.", "Paket APK Release & dokumen laporan")
]

for r_idx, row_data in enumerate(data_tahap):
    for c_idx, val in enumerate(row_data):
        cell = table_tahap.cell(r_idx + 1, c_idx)
        cell.width = col_widths_tahap[c_idx]
        set_cell_margins(cell, top=60, bottom=60, left=100, right=100)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx == 0 else WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.1
        r = p.add_run(val)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(9)

doc.add_paragraph().paragraph_format.space_after = Pt(2)

add_h2("b. Pembagian Tugas Anggota Kelompok")
add_body("Pembagian peran dan tanggung jawab anggota kelompok ditetapkan untuk menjamin efektivitas implementasi proyek:")

# Tabel Pembagian Tugas
table_tugas = doc.add_table(rows=3, cols=3)
table_tugas.alignment = WD_TABLE_ALIGNMENT.CENTER
set_table_borders(table_tugas)

headers_tugas = ["Nama & NIM", "Peran / Tanggung Jawab", "Fokus Tugas dan Kontribusi"]
col_widths_tugas = [Cm(3.8), Cm(3.8), Cm(7.0)]

for c_idx, title in enumerate(headers_tugas):
    cell = table_tugas.cell(0, c_idx)
    cell.width = col_widths_tugas[c_idx]
    set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
    set_cell_shading(cell, "EAEAEA")
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.1
    r = p.add_run(title)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(9.5)
    r.bold = True

data_tugas = [
    ("Ayip Muhammad\n(NIM: 2305059)", "Mobile Frontend Developer & UI/UX Specialist", 
     "Merancang antarmuka di Figma; membangun struktur Clean Architecture pada Flutter; mengelola state menggunakan Provider; "
     "mengimplementasikan modul Beranda (holding timer), modul pemindai kamera AI, formulir rekonsiliasi dan kanvas tanda tangan BAST digital; "
     "serta melakukan pengujian fungsionalitas antarmuka di perangkat mobile."),
    ("Muhammad Ihya 'Ulumuddin\n(NIM: 2305073)", "Backend Engineer & AI Integration Specialist", 
     "Merancang dan membangun REST API Golang; mendesain skema relasional PostgreSQL; menyiapkan microservice inferensi Computer Vision YOLOv8; "
     "mengintegrasikan klien API pada data source aplikasi Flutter; serta melaksanakan pengujian integritas transaksi data dan uji latensi server.")
]

for r_idx, row_data in enumerate(data_tugas):
    for c_idx, val in enumerate(row_data):
        cell = table_tugas.cell(r_idx + 1, c_idx)
        cell.width = col_widths_tugas[c_idx]
        set_cell_margins(cell, top=60, bottom=60, left=100, right=100)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx == 0 else WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.1
        r = p.add_run(val)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(9)

doc.add_paragraph().paragraph_format.space_after = Pt(2)

add_h2("c. Target Hasil Akhir yang Ingin Dicapai")
add_body(
    "Target luaran utama dari proyek akhir ini adalah sebuah aplikasi mobile Flutter KawanGizi yang siap pasang (berkas APK Release) "
    "yang terintegrasi secara penuh dengan backend REST API Golang dan microservice inferensi Computer Vision YOLOv8. Purwarupa ini mampu "
    "mendemonstrasikan proses validasi mutu boks makanan secara objektif (< 1 detik per pemindaian), menghitung mundur batas holding time 4 jam, "
    "mengelola rekonsiliasi porsi siswa dan pengesahan BAST berbekal tanda tangan digital nir-kertas, serta menyediakan pelaporan insiden darurat pangan "
    "secara efektif demi melindungi kesehatan anak-anak sekolah.")

doc.save('dokumen/proposal-mobile/PROPOSAL_DISINI.docx')
print('Successfully saved tightened proposal docx!')
