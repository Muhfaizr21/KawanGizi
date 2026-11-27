"""Katalog gizi dan informasi pembusukan per kelas model.

Dua berkas CSV di `backend/data` menjadi sumber tunggal untuk keluaran
mode nutrisi dan mode kelayakan:

- `nutrisi_42cls_selaras.csv`  -> nilai gizi per 100 g tiap kelas makanan
  (kalori, protein, karbo, lemak) beserta nama tampilan bahasa Indonesia.
- `spoilage_42cls_selaras.csv` -> kategori pangan, suhu penyimpanan, umur
  simpan kulkas/freezer, tanda visual/aroma pembusukan, tingkat risiko, dan
  pedoman acuan.

Kunci kedua berkas adalah `kelas_model` yang sama dengan kelas checkpoint
`namamakanan.pt`, sehingga hasil klasifikasi dapat langsung dipetakan tanpa
tabel perantara.
"""

from __future__ import annotations

import csv
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.normpath(os.path.join(BASE_DIR, '..', '..', 'data'))
NUTRITION_CSV = os.environ.get(
    'AI_NUTRITION_CSV',
    os.path.join(DATA_DIR, 'nutrisi_42cls_selaras.csv'),
)
SPOILAGE_CSV = os.environ.get(
    'AI_SPOILAGE_CSV',
    os.path.join(DATA_DIR, 'spoilage_42cls_selaras.csv'),
)

# Nama buah/sayur pada checkpoint kesegaranbuah.pt -> nama tampilan Indonesia.
PRODUCE_LABEL_ID = {
    'apple': 'Apel',
    'banana': 'Pisang',
    'bitter_gourd': 'Pare',
    'capsicum': 'Paprika',
    'orange': 'Jeruk',
    'tomato': 'Tomat',
}

NUTRITION: dict[str, dict] = {}
SPOILAGE: dict[str, dict] = {}


def normalize(name: str) -> str:
    """Samakan kunci kelas: huruf kecil, spasi/tanda hubung jadi garis bawah."""
    return (name or '').strip().lower().replace('-', '_').replace(' ', '_')


def _read_rows(path: str) -> list[dict[str, str]]:
    try:
        with open(path, newline='', encoding='utf-8-sig') as handle:
            return list(csv.DictReader(handle))
    except FileNotFoundError:
        print(f'! Berkas katalog tidak ditemukan, dilewati: {path}')
        return []


def _float(value: str) -> float:
    try:
        return float((value or '').strip().replace(',', '.'))
    except (TypeError, ValueError):
        return 0.0


def _load_nutrition() -> None:
    for row in _read_rows(NUTRITION_CSV):
        class_name = normalize(row.get('kelas_model', ''))
        if not class_name:
            continue
        NUTRITION[class_name] = {
            'kelas_model': class_name,
            'nama_tampil': (row.get('nama_tampil') or class_name).strip(),
            'status': (row.get('status') or '').strip(),
            'kalori': _float(row.get('kalori')),
            'protein': _float(row.get('protein')),
            'karbo': _float(row.get('karbo')),
            'lemak': _float(row.get('lemak')),
            'per_gram': 100,
        }


def _load_spoilage() -> None:
    for row in _read_rows(SPOILAGE_CSV):
        class_name = normalize(row.get('kelas_model', ''))
        if not class_name:
            continue
        SPOILAGE[class_name] = {
            'kelas_model': class_name,
            'nama_tampil': (row.get('nama_tampil') or class_name).strip(),
            'sumber_food_item': (row.get('sumber_food_item') or '').strip(),
            'metode_cocok': (row.get('metode_cocok') or '').strip(),
            'category': (row.get('category') or '').strip(),
            'storage_temperature_C': (row.get('storage_temperature_C') or '').strip(),
            'max_fridge_days': _float(row.get('max_fridge_days')),
            'max_freezer_months': _float(row.get('max_freezer_months')),
            'visual_signs': (row.get('spoilage_visual_signs') or '').strip(),
            'odor_signs': (row.get('spoilage_odor_signs') or '').strip(),
            'risk': (row.get('risk') or '').strip(),
            'guideline': (row.get('guideline') or '').strip(),
        }


def load() -> None:
    NUTRITION.clear()
    SPOILAGE.clear()
    _load_nutrition()
    _load_spoilage()


def display_name(class_name: str) -> str:
    """Nama tampilan Indonesia dari CSV; kosong bila kelas tidak terdaftar."""
    key = normalize(class_name)
    if not key:
        return ''
    if key in NUTRITION:
        return NUTRITION[key]['nama_tampil']
    if key in SPOILAGE:
        return SPOILAGE[key]['nama_tampil']
    return ''


def nutrition_for(class_name: str) -> dict | None:
    return NUTRITION.get(normalize(class_name))


def spoilage_for(class_name: str) -> dict | None:
    return SPOILAGE.get(normalize(class_name))


def produce_name(freshness_class: str) -> str:
    """Ambil nama buah/sayur dari kelas kesegaran, mis. fresh_apple -> apple."""
    key = normalize(freshness_class)
    for prefix in ('fresh_', 'stale_'):
        if key.startswith(prefix):
            return key[len(prefix):]
    return ''


def is_produce(freshness_class: str) -> bool:
    return produce_name(freshness_class) in PRODUCE_LABEL_ID


load()
