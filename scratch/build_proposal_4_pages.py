import docx
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def set_cell_margins(cell, top=25, bottom=25, left=50, right=50):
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
    "KawanGizi adalah aplikasi mobile Android berbasis Flutter dan Dart untuk validasi tahap akhir (last-mile validation) program Makanan Bergizi Gratis (MBG) di sekolah. "
    "Aplikasi memadukan Computer Vision YOLOv8 dan basis data nutrisi Kementerian Kesehatan untuk memverifikasi mutu fisik makanan secara instan, mendeteksi kebusukan visual, "
    "serta menaksir makronutrisi per porsi. Dilengkapi pemantau batas holding time 4 jam, rekonsiliasi presensi siswa, BAST bertanda tangan digital, pelaporan insiden darurat, dan forum komunitas validator.")

# 2. Latar Belakang dan Permasalahan
add_h1("2. Latar Belakang dan Permasalahan")

add_h2("a. Permasalahan yang Ingin Diselesaikan")
add_body(
    "Insiden keracunan pangan pada program makanan bergizi anak sekolah—seperti kasus 140 siswa di SMAN 1 Tukdana Indramayu akibat lauk katering yang berbau tak sedap—menunjukkan celah kritis rantai distribusi. "
    "Penurunan mutu makanan dipicu oleh lamanya pengiriman dari katering (SPPG), temperatur boks yang tidak terjaga, dan kelembapan wadah yang mempercepat bakteri patogen. Masalah mendasar di lapangan adalah ketiadaan alat validasi tahap akhir (last-mile validation) yang objektif dan cepat sebelum makanan dibagikan ke siswa.")

add_h2("b. Alasan Aplikasi Perlu Dikembangkan")
add_body(
    "Pemeriksaan manual mata telanjang oleh guru piket bersifat subjektif, memakan waktu, dan rentan human error sehingga pembusukan mikro kerap lolos, serta tidak mampu mengukur pemenuhan Angka Kecukupan Gizi (AKG). "
    "KawanGizi menghadirkan otomasi skrining cerdas melalui kamera smartphone dan YOLOv8. Verifikasi fisik hidangan dan estimasi gizi dilakukan dalam hitungan detik secara objektif guna mencegah keracunan pangan sekaligus mencatat BAST secara transparan.")

add_h2("c. Target Pengguna Aplikasi")
add_body(
    "Target pengguna KawanGizi meliputi: (1) Guru Validator Sekolah sebagai operator penerima makanan yang memindai boks dengan kamera AI, memantau holding time, merekap presensi kelas, dan menandatangani BAST digital; "
    "(2) SPPG / Vendor Katering yang menerima bukti rekonsiliasi porsi riil dan umpan balik kelayakan; serta (3) Satgas MBG & Dinas Terkait yang menerima alert darurat untuk tindakan karantina preventif.")

# 3. Tujuan dan Fitur Aplikasi
add_h1("3. Tujuan dan Fitur Aplikasi")

add_h2("a. Tujuan Pengembangan Aplikasi")
add_body(
    "Tujuan proyek ini adalah: (1) Membangun aplikasi mobile Flutter yang responsif bagi validator sekolah; "
    "(2) Mengintegrasikan YOLOv8 untuk memverifikasi mutu hidangan dan estimasi gizi makro; "
    "(3) Mendigitalisasi pemantau holding time, presensi, dan BAST digital; serta "
    "(4) Menyediakan kanal pelaporan darurat pangan ke Satgas dan forum komunitas validator.")

add_h2("b. Daftar Fitur Utama dan Fungsionalitas")
add_item("1.", "Holding Timer Countdown", "Hitung mundur 4 jam sejak makanan matang di dapur katering (Aman, Waspada, Kedaluwarsa) agar makanan tidak dikonsumsi melewati batas aman bakteriologis.")
add_item("2.", "AI Food Quality Scanner", "Pemindai kamera berbasis YOLOv8 dengan visual bounding box untuk status kelayakan (Layak/Basi) dan estimasi nutrisi (energi, protein, karbohidrat, lemak, serat).")
add_item("3.", "Rekonsiliasi Distribusi & BAST", "Pencatatan presensi siswa per rombel (kuota, hadir, sakit, izin), sisa porsi, serta pengesahan BAST via tanda tangan digital layar sentuh.")
add_item("4.", "Lapor Insiden Darurat", "Formulir cepat pelaporan anomali makanan (berlendir, asam, benda asing) berfoto yang meneruskan alert ke Satgas BGN.")
add_item("5.", "Forum Komunitas Validator", "Ruang diskusi validator se-wilayah dengan filter topik (SOP Suhu, Presensi, Menu Alergi) guna mitigasi kendala lapangan.")

add_h2("c. Gambaran Alur Penggunaan Aplikasi (Workflow)")
add_body(
    "Alur kerja operasional: (1) Validator login akun sekolah; (2) Beranda menampilkan sisa holding time dan status distribusi; "
    "(3) Validator memotret sampel makanan di menu Skrining untuk memperoleh rekomendasi kelayakan AI dan estimasi gizi; "
    "(4) Validator merekap presensi kelas di menu Riwayat dan menandatangani BAST digital; serta "
    "(5) Jika hidangan rusak, tombol Lapor Insiden ditekan untuk karantina pangan.")

# 4. Rancangan Teknologi
add_h1("4. Rancangan Teknologi")
add_item("a.", "Mobile Client (Flutter & Dart)", "Kompilasi native (60–120 FPS), UI Material 3, serta integrasi modul kamera dan kanvas tanda tangan digital.")
add_item("b.", "Backend REST API (Golang & PostgreSQL)", "REST API berbasis Go dengan konkurensi goroutines tinggi untuk beban ribuan request sekolah, didukung relasional PostgreSQL.")
add_item("c.", "Kecerdasan Buatan (YOLOv8 & Gizi Kemenkes)", "Model YOLOv8 pada microservice Python berlatensi rendah (< 1 detik) dipadukan dengan dataset nutrisi Kementerian Kesehatan.")
add_item("d.", "Clean Architecture", "Tiga lapisan terisolasi: Presentation Layer (UI/Controllers), Domain Layer (Entities/Use Cases), dan Data Layer (Repositories/Data Sources).")
add_item("e.", "State Management (Provider)", "Manajemen state reaktif menggunakan Provider dan ChangeNotifier yang ringan, stabil, dan hemat alokasi memori.")

# 5. Rancangan Arsitektur dan Alur Sistem
add_h1("5. Rancangan Arsitektur dan Alur Sistem")

add_h2("a. Gambaran Arsitektur dan Alur Sistem")
add_body(
    "KawanGizi menerapkan three-tier architecture: Client Tier (Flutter), Application Tier (Golang REST API), dan AI Inference Tier (Python YOLOv8). "
    "Citra makanan dikirim via HTTP POST multipart dari aplikasi Flutter ke Golang API, lalu dianalisis oleh microservice YOLOv8. Hasil klasifikasi dan bounding box dipadukan dengan tabel nutrisi, disimpan ke PostgreSQL, dan dikembalikan sebagai respons JSON ke layar validator.")

add_h2("b. Komunikasi Antar-Komponen dan Skema Basis Data")
add_body(
    "Komunikasi menggunakan RESTful API JSON (HTTP/HTTPS) dengan otentikasi Bearer Token (JWT). Skema PostgreSQL memuat 4 tabel: (1) Users (akun validator); "
    "(2) Scans (riwayat pemindaian, status mutu, gizi); (3) Class Distributions & BAST (presensi rombel, kuota, sisa porsi, tanda tangan); dan (4) Posts (forum komunitas).")

# 6. Rencana Implementasi
add_h1("6. Rencana Implementasi")

add_h2("a. Tahapan Pengembangan Aplikasi")
add_body("Pengembangan proyek akhir KawanGizi dilaksanakan selama lima minggu kerja secara terstruktur:")

# Tabel Tahapan Implementasi
table_tahap = doc.add_table(rows=6, cols=4)
table_tahap.alignment = WD_TABLE_ALIGNMENT.CENTER
set_table_borders(table_tahap)

headers_tahap = ["Minggu", "Tahapan", "Aktivitas Utama", "Target Luaran"]
col_widths_tahap = [Cm(1.8), Cm(3.6), Cm(5.6), Cm(3.6)]

for c_idx, title in enumerate(headers_tahap):
    cell = table_tahap.cell(0, c_idx)
    cell.width = col_widths_tahap[c_idx]
    set_cell_margins(cell, top=25, bottom=25, left=50, right=50)
    set_cell_shading(cell, "EAEAEA")
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.05
    r = p.add_run(title)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(8.5)
    r.bold = True

data_tahap = [
    ("Minggu 1", "Analisis & Desain", "Analisis kebutuhan, UI/UX Figma, dan penentuan API contract.", "Dokumen spesifikasi & UI Figma"),
    ("Minggu 2", "Backend & AI", "Pengembangan REST API Golang, PostgreSQL, dan YOLOv8 microservice.", "API & microservice AI aktif"),
    ("Minggu 3", "Frontend Flutter", "Clean Architecture, Provider, modul Beranda, Scanner, Riwayat, Komunitas.", "Purwarupa mobile Flutter"),
    ("Minggu 4", "Integrasi & Uji", "Penghubungan Flutter & REST API, uji black-box, evaluasi latensi.", "Aplikasi terintegrasi & hasil uji"),
    ("Minggu 5", "Evaluasi & Dok", "Perbaikan bug, build APK Release, dan penyusunan laporan akhir.", "APK Release & laporan akhir")
]

for r_idx, row_data in enumerate(data_tahap):
    for c_idx, val in enumerate(row_data):
        cell = table_tahap.cell(r_idx + 1, c_idx)
        cell.width = col_widths_tahap[c_idx]
        set_cell_margins(cell, top=20, bottom=20, left=50, right=50)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx == 0 else WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(val)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(8)

doc.add_paragraph().paragraph_format.space_after = Pt(1)

add_h2("b. Pembagian Tugas Anggota Kelompok")
add_body("Pembagian tanggung jawab anggota kelompok ditetapkan untuk menjamin efektivitas implementasi:")

# Tabel Pembagian Tugas
table_tugas = doc.add_table(rows=3, cols=3)
table_tugas.alignment = WD_TABLE_ALIGNMENT.CENTER
set_table_borders(table_tugas)

headers_tugas = ["Nama & NIM", "Peran", "Fokus Tugas dan Kontribusi"]
col_widths_tugas = [Cm(3.8), Cm(3.6), Cm(7.2)]

for c_idx, title in enumerate(headers_tugas):
    cell = table_tugas.cell(0, c_idx)
    cell.width = col_widths_tugas[c_idx]
    set_cell_margins(cell, top=25, bottom=25, left=50, right=50)
    set_cell_shading(cell, "EAEAEA")
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.05
    r = p.add_run(title)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(8.5)
    r.bold = True

data_tugas = [
    ("Ayip Muhammad\n(NIM: 2305059)", "Mobile Frontend & UI/UX Specialist", 
     "Merancang UI Figma, membangun Clean Architecture Flutter, manajemen state Provider, modul Beranda holding timer, kamera scanner AI, formulir presensi & kanvas tanda tangan BAST, serta pengujian UI mobile."),
    ("Muhammad Ihya 'Ulumuddin\n(NIM: 2305073)", "Backend Engineer & AI Specialist", 
     "Merancang REST API Golang, desain skema PostgreSQL, microservice inferensi YOLOv8, integrasi API client pada data source Flutter, serta pengujian integritas transaksi dan latensi server.")
]

for r_idx, row_data in enumerate(data_tugas):
    for c_idx, val in enumerate(row_data):
        cell = table_tugas.cell(r_idx + 1, c_idx)
        cell.width = col_widths_tugas[c_idx]
        set_cell_margins(cell, top=20, bottom=20, left=50, right=50)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx == 0 else WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(val)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(8)

doc.add_paragraph().paragraph_format.space_after = Pt(1)

add_h2("c. Target Hasil Akhir yang Ingin Dicapai")
add_body(
    "Target luaran proyek akhir adalah aplikasi mobile Flutter KawanGizi siap pasang (APK Release) terintegrasi penuh dengan backend Golang dan mesin AI YOLOv8. Purwarupa ini mampu mendemonstrasikan validasi mutu hidangan secara objektif (< 1 detik per pemindaian), hitung mundur holding time 4 jam, rekonsiliasi presensi siswa dan pengesahan BAST digital nir-kertas, serta pelaporan insiden darurat pangan secara efektif.")

save_target = 'dokumen/proposal-mobile/PROPOSAL_DISINI_4_HALAMAN.docx'
doc.save(save_target)
print(f'Successfully saved to {save_target}!')

try:
    doc.save('dokumen/proposal-mobile/PROPOSAL_DISINI.docx')
    print('Also updated PROPOSAL_DISINI.docx successfully!')
except PermissionError:
    print('Notice: PROPOSAL_DISINI.docx is currently locked by Word.')
