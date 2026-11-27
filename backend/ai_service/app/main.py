"""AI service MBG: deteksi objek makanan, penamaan menu, gizi, dan kesegaran.

Dipanggil oleh gateway Go (POST /api/scans) lewat POST /predict-tray
(dengan fallback POST /predict untuk foto utuh). Jalankan dari folder
backend/ai_service:
    uvicorn app.main:app --host 127.0.0.1 --port 8083

Arsitektur dua-tahap (two-stage) memakai tiga checkpoint di backend/model_ai:
  1. objekdeteksi.pt (detection, 11 kategori umum: buah, lauk, sayur, ...)
     melokalisasi tiap objek makanan pada foto sehingga recall lebih tinggi.
  2. namamakanan.pt (classification, 42 kelas makanan & minuman Indonesia)
     menamai tiap crop hasil tahap 1. Kelasnya sama persis dengan kunci
     `kelas_model` pada data/nutrisi_42cls_selaras.csv dan
     data/spoilage_42cls_selaras.csv, sehingga gizi dan informasi pembusukan
     dapat dilampirkan per kelas tanpa tabel perantara.
  3. kesegaranbuah.pt (classification, 12 kelas fresh_/stale_ untuk buah &
     sayur) menilai kesegaran visual crop buah/sayur.

Bila detektor tidak menemukan makanan, dipakai pembagian grid nampan baku
sebagai fallback; tiap sekat tetap dinamai memakai namamakanan.pt.
"""

from __future__ import annotations

import os
import time
from contextlib import asynccontextmanager
from io import BytesIO

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, ImageOps
from ultralytics import YOLO

from app import catalog, labels, tray

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.normpath(os.path.join(BASE_DIR, '..', '..', 'model_ai'))
# Model penamaan: classifier 42 kelas makanan & minuman Indonesia.
MENU_MODEL_PATH = os.environ.get(
    'AI_MENU_MODEL_PATH',
    os.path.join(MODEL_DIR, 'namamakanan.pt'),
)
# Model lokalisasi: detektor kategori umum makanan.
DETECTOR_MODEL_PATH = os.environ.get(
    'AI_DETECTOR_MODEL_PATH',
    os.path.join(MODEL_DIR, 'objekdeteksi.pt'),
)
# Model kesegaran buah & sayur: classifier 12 kelas fresh_/stale_.
FRESHNESS_MODEL_PATH = os.environ.get(
    'AI_FRESHNESS_MODEL_PATH',
    os.environ.get('AI_MODEL_PATH', os.path.join(MODEL_DIR, 'kesegaranbuah.pt')),
)
# Model penyaring non-makanan: detektor COCO (YOLOv8n) untuk membuang objek
# seperti orang dari hasil pemindaian. Opsional; bila berkas tidak ada,
# penyaringan dilewati.
PERSON_MODEL_PATH = os.environ.get(
    'AI_PERSON_MODEL_PATH',
    os.path.join(MODEL_DIR, 'orang.pt'),
)
IMG_SIZE = int(os.environ.get('AI_IMGSZ', '224'))
DET_IMGSZ = int(os.environ.get('AI_DET_IMGSZ', '640'))
DET_CONF = float(os.environ.get('AI_DET_CONF', '0.25'))
DET_IOU = float(os.environ.get('AI_DET_IOU', '0.45'))
# Kategori deteksi yang bukan makanan sehingga tidak dinamai menu.
NON_FOOD_CATEGORIES = {
    label.strip().lower()
    for label in os.environ.get('AI_NON_FOOD_CATEGORIES', 'uang').split(',')
    if label.strip()
}
# Folder split dataset (train/valid/test) kadang ikut tersimpan sebagai kelas.
INVALID_MENU_LABELS = {
    label.strip().lower()
    for label in os.environ.get('AI_INVALID_MENU_LABELS', 'train,valid,val,test').split(',')
    if label.strip()
}
MAX_COMPARTMENTS = int(os.environ.get('AI_MAX_COMPARTMENTS', '12'))
# Kelas menu yang punya pasangan pada checkpoint kesegaranbuah.pt.
MENU_TO_PRODUCE = {
    'apel': 'apple',
    'jeruk': 'orange',
    'tomat': 'tomato',
    'cabai': 'capsicum',
    'pisang': 'banana',
}
# Kelas COCO "person" dan ambang keyakinan untuk penyaringan orang.
PERSON_CLASS_ID = int(os.environ.get('AI_PERSON_CLASS_ID', '0'))
PERSON_CONF = float(os.environ.get('AI_PERSON_CONF', '0.35'))
# Bagian minimal kotak makanan yang tertutup kotak orang agar dibuang (0-1).
PERSON_OVERLAP = float(os.environ.get('AI_PERSON_OVERLAP', '0.5'))
# Perluasan kotak deteksi (fraksi tiap sisi) sebelum penamaan. Model penamaan
# jauh lebih andal bila crop menyertakan sedikit konteks sekeliling objek.
CROP_PAD = float(os.environ.get('AI_CROP_PAD', '0.3'))

_menu_model: YOLO | None = None
_detector_model: YOLO | None = None
_person_model: YOLO | None = None
_freshness_model: YOLO | None = None
_menu_names: dict[int, str] = {}
_detector_names: dict[int, str] = {}
_freshness_names: dict[int, str] = {}
_valid_menu_ids: list[int] = []


def _display(class_name: str) -> str:
    """Nama tampilan Indonesia: utamakan CSV, lalu peta label lama."""
    return catalog.display_name(class_name) or labels.menu_label(class_name)


def _load_model() -> None:
    global _menu_model, _detector_model, _person_model, _freshness_model
    global _menu_names, _detector_names, _freshness_names, _valid_menu_ids
    for path in (
        MENU_MODEL_PATH,
        DETECTOR_MODEL_PATH,
        FRESHNESS_MODEL_PATH,
    ):
        if not os.path.exists(path):
            raise FileNotFoundError(f'Model tidak ditemukan: {path}')

    _menu_model = YOLO(MENU_MODEL_PATH)
    _detector_model = YOLO(DETECTOR_MODEL_PATH)
    _freshness_model = YOLO(FRESHNESS_MODEL_PATH)
    if _menu_model.task != 'classify':
        raise RuntimeError('Model menu namamakanan harus berupa checkpoint classification YOLO.')
    if _detector_model.task != 'detect':
        raise RuntimeError('Model deteksi objek harus berupa checkpoint detection YOLO.')
    if _freshness_model.task != 'classify':
        raise RuntimeError('Model kesegaran harus berupa checkpoint klasifikasi YOLO.')
    _menu_names = {int(k): str(v) for k, v in _menu_model.names.items()}
    _detector_names = {int(k): str(v) for k, v in _detector_model.names.items()}
    _freshness_names = {int(k): str(v) for k, v in _freshness_model.names.items()}
    if not all((_menu_names, _detector_names, _freshness_names)):
        raise RuntimeError('Checkpoint tidak memiliki metadata kelas.')

    if os.path.exists(PERSON_MODEL_PATH):
        _person_model = YOLO(PERSON_MODEL_PATH)
        if _person_model.task != 'detect':
            raise RuntimeError('Model penyaring orang harus berupa checkpoint detection YOLO.')
    else:
        _person_model = None
        print(f'! Model penyaring orang tidak ditemukan, dilewati: {PERSON_MODEL_PATH}')

    _valid_menu_ids = [
        class_id
        for class_id, class_name in sorted(_menu_names.items())
        if class_name.strip().lower() not in INVALID_MENU_LABELS
    ]
    if not _valid_menu_ids:
        raise RuntimeError('Checkpoint menu tidak memiliki kelas hidangan yang valid.')

    print(f'Model menu dimuat: {MENU_MODEL_PATH} ({len(_menu_names)} kelas: {_menu_names})')
    print(f'Model deteksi dimuat: {DETECTOR_MODEL_PATH} ({len(_detector_names)} kelas: {_detector_names})')
    if _person_model is not None:
        print(f'Model penyaring orang dimuat: {PERSON_MODEL_PATH}')
    print(f'Model kesegaran dimuat: {FRESHNESS_MODEL_PATH} ({len(_freshness_names)} kelas: {_freshness_names})')
    print(f'Katalog gizi dimuat: {len(catalog.NUTRITION)} kelas; spoilage: {len(catalog.SPOILAGE)} kelas')
    print(f'Kelas menu valid dipakai untuk prediksi: {len(_valid_menu_ids)}')


@asynccontextmanager
async def lifespan(app: FastAPI):
    _load_model()
    yield


app = FastAPI(title='MBG AI Service', version='1.0.0', lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://kawangizi.miomidev.com",
        "http://kawangizi.miomidev.com",
        "https://kawangizi.rentgoindonesia.com",
        "http://kawangizi.rentgoindonesia.com",
        "http://localhost:5173",
        "http://localhost:8084",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:8084",
    ],
    allow_origin_regex=r"^https?://([a-zA-Z0-9-]+\.)*(miomidev\.com|rentgoindonesia\.com|onrender\.com)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get('/')
async def root():
    return {"message": "AI Service KawanGizi is Live"}


@app.get('/health')
def health() -> dict:
    loaded = (
        _menu_model is not None
        and _detector_model is not None
        and _freshness_model is not None
    )
    return {
        'status': 'ok' if loaded else 'unavailable',
        'model_loaded': loaded,
        'menu_model': {
            'loaded': _menu_model is not None,
            'path': MENU_MODEL_PATH,
            'task': _menu_model.task if _menu_model is not None else None,
            'classes': list(_menu_names.values()),
        },
        'detector_model': {
            'loaded': _detector_model is not None,
            'path': DETECTOR_MODEL_PATH,
            'task': _detector_model.task if _detector_model is not None else None,
            'classes': list(_detector_names.values()),
            'non_food_categories': sorted(NON_FOOD_CATEGORIES),
        },
        'person_model': {
            'loaded': _person_model is not None,
            'path': PERSON_MODEL_PATH,
            'class_id': PERSON_CLASS_ID,
            'confidence': PERSON_CONF,
            'overlap': PERSON_OVERLAP,
        },
        'freshness_model': {
            'loaded': _freshness_model is not None,
            'path': FRESHNESS_MODEL_PATH,
            'classes': list(_freshness_names.values()),
        },
        'nutrition_catalog': {
            'path': catalog.NUTRITION_CSV,
            'classes': len(catalog.NUTRITION),
        },
        'spoilage_catalog': {
            'path': catalog.SPOILAGE_CSV,
            'classes': len(catalog.SPOILAGE),
        },
        'naming': {'crop_pad': CROP_PAD},
        'tray': {
            'rows': tray.DEFAULT_ROWS,
            'cols': tray.DEFAULT_COLS,
            'max_compartments': MAX_COMPARTMENTS,
        },
    }


def _decode(raw: bytes) -> np.ndarray:
    if not raw:
        raise HTTPException(status_code=400, detail='file gambar kosong')
    # Terapkan orientasi EXIF lebih dulu supaya koordinat kotak deteksi sejajar
    # dengan foto yang diputar browser. cv2.imdecode mengabaikan tag orientasi,
    # sehingga foto ponsel bisa tampil tegak di UI tetapi diproses menyamping.
    try:
        with Image.open(BytesIO(raw)) as photo:
            upright = ImageOps.exif_transpose(photo)
            rgb = np.asarray(upright.convert('RGB'))
        img = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        if img.size == 0:
            raise ValueError('gambar kosong setelah dekode')
        return img
    except HTTPException:
        raise
    except Exception:
        # Format yang tidak dikenali PIL (mis. HEIC tanpa plugin) tetap dicoba
        # lewat OpenCV agar perilaku lama tidak hilang.
        img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise HTTPException(status_code=400, detail='gambar tidak valid')
        return img


def _iter_boxes(result) -> list:
    boxes = getattr(result, 'boxes', None)
    return list(boxes) if boxes is not None else []


def _rank_classifications(result, names: dict[int, str], top_k: int = 5) -> list[tuple[int, float]]:
    """Urutkan kelas classifier dari probabilitas terbesar (kelas di `names` saja)."""
    probs = getattr(result, 'probs', None)
    if probs is None:
        return []
    values = [float(p) for p in probs.data.tolist()]
    ranked = [
        (index, value)
        for index, value in enumerate(values)
        if index in names
    ]
    ranked.sort(key=lambda item: item[1], reverse=True)
    return ranked[:top_k]


def _append_candidates(candidates: list[dict], image: np.ndarray) -> None:
    """Tambah kandidat kelas dari classifier namamakanan.pt ke daftar kandidat."""
    result = _menu_model.predict(
        image, imgsz=IMG_SIZE, device='cpu', verbose=False
    )[0]
    for class_id, confidence in _rank_classifications(result, _menu_names):
        if class_id not in _valid_menu_ids:
            continue
        name = _menu_names.get(class_id, '')
        candidates.append(
            {
                'class_name': name,
                'display': _display(name),
                'confidence': confidence,
            }
        )


def _infer_category(img: np.ndarray) -> str:
    """Kategori objekdeteksi.pt paling meyakinkan pada satu gambar/crop."""
    det = _detector_model.predict(
        img, imgsz=DET_IMGSZ, conf=DET_CONF, iou=DET_IOU, device='cpu', verbose=False
    )[0]
    best = ''
    best_conf = -1.0
    for box in _iter_boxes(det):
        category = _detector_names.get(int(box.cls[0]), '')
        if category.strip().lower() in NON_FOOD_CATEGORIES:
            continue
        confidence = float(box.conf[0])
        if confidence > best_conf:
            best_conf = confidence
            best = category
    return best


def _name_candidates(image: np.ndarray, category: str) -> list[dict]:
    """Kandidat nama makanan Indonesia untuk satu gambar/crop.

    Seluruh crop dinilai oleh classifier namamakanan.pt (42 kelas). Kategori
    non-makanan dari objekdeteksi.pt (mis. uang) tidak dinamai.
    """
    cat = (category or '').strip().lower()
    if cat and cat in NON_FOOD_CATEGORIES:
        return []

    candidates: list[dict] = []
    _append_candidates(candidates, image)
    candidates.sort(key=lambda item: item['confidence'], reverse=True)
    return candidates


def _person_boxes(img: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Kotak orang pada foto memakai detektor COCO (mis. orang.pt)."""
    if _person_model is None:
        return []
    height, width = img.shape[:2]
    result = _person_model.predict(
        img,
        imgsz=DET_IMGSZ,
        conf=PERSON_CONF,
        iou=DET_IOU,
        classes=[PERSON_CLASS_ID],
        device='cpu',
        verbose=False,
    )[0]
    boxes: list[tuple[int, int, int, int]] = []
    for box in _iter_boxes(result):
        boxes.append(_clamp_box(*(int(v) for v in box.xyxy[0].tolist()), height, width))
    return boxes


def _covered_by_person(
    box: tuple[int, int, int, int],
    persons: list[tuple[int, int, int, int]],
    threshold: float = PERSON_OVERLAP,
) -> bool:
    """True bila kotak objek sebagian besar tertutup kotak orang."""
    if not persons:
        return False
    x1, y1, x2, y2 = box
    area = max(0, x2 - x1) * max(0, y2 - y1)
    if area <= 0:
        return False
    for px1, py1, px2, py2 in persons:
        ix1, iy1 = max(x1, px1), max(y1, py1)
        ix2, iy2 = min(x2, px2), min(y2, py2)
        inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
        if inter / area >= threshold:
            return True
    return False


def _best_food_crop(img: np.ndarray) -> tuple[np.ndarray | None, str]:
    """Crop objek makanan dengan confidence deteksi tertinggi dari objekdeteksi.pt."""
    height, width = img.shape[:2]
    persons = _person_boxes(img)
    det = _detector_model.predict(
        img, imgsz=DET_IMGSZ, conf=DET_CONF, iou=DET_IOU, device='cpu', verbose=False
    )[0]
    best_conf = -1.0
    best_crop: np.ndarray | None = None
    best_category = ''
    for box in _iter_boxes(det):
        category = _detector_names.get(int(box.cls[0]), '')
        if category.strip().lower() in NON_FOOD_CATEGORIES:
            continue
        confidence = float(box.conf[0])
        if confidence <= best_conf:
            continue
        x1, y1, x2, y2 = _clamp_box(*(int(v) for v in box.xyxy[0].tolist()), height, width)
        if _covered_by_person((x1, y1, x2, y2), persons):
            continue
        px1, py1, px2, py2 = _pad_box(x1, y1, x2, y2, height, width)
        crop = img[py1:py2, px1:px2]
        if crop.size == 0:
            continue
        best_conf = confidence
        best_crop = crop
        best_category = category
    return best_crop, best_category


def _predict_menu(img: np.ndarray) -> tuple[int, str, float, dict[str, float]]:
    """Menu utama foto: lokalisasi objek lalu klasifikasi makanan Indonesia."""
    crop, category = _best_food_crop(img)
    if crop is not None:
        candidates = _name_candidates(crop, category)
    else:
        candidates = _name_candidates(img, '')
    if not candidates:
        return -1, '', 0.0, {}
    top = candidates[0]
    probabilities = {item['display']: item['confidence'] for item in candidates}
    return -1, top['class_name'], top['confidence'], probabilities


def _predict_freshness(img: np.ndarray) -> tuple[int, str, float, dict[str, float]]:
    """Klasifikasi kesegaran buah/sayur dari kesegaranbuah.pt.

    Kelas mentah (mis. `fresh_apple`) dipertahankan agar Go dapat memakai
    awalan fresh_/stale_. Probabilitas gabungan `Fresh` dan `Spoiled` ikut
    dikirim supaya skor visual tetap terbaca oleh klien lama.
    """
    result = _freshness_model.predict(img, imgsz=IMG_SIZE, device='cpu', verbose=False)[0]
    probs = result.probs
    if probs is None:
        raise HTTPException(status_code=500, detail='model kesegaran tidak menghasilkan probabilitas')
    values = [float(p) for p in probs.data.tolist()]
    freshness_id = int(probs.top1)
    top_name = _freshness_names.get(freshness_id, str(freshness_id))

    raw = {
        _freshness_names.get(idx, str(idx)): prob
        for idx, prob in enumerate(values)
    }
    fresh_sum = 0.0
    spoiled_sum = 0.0
    for name, prob in raw.items():
        low = name.strip().lower()
        if low.startswith('fresh') or low == 'segar':
            fresh_sum += prob
        elif low.startswith(('stale', 'spoiled', 'rotten', 'bad')) or low == 'busuk':
            spoiled_sum += prob
    probabilities = {'Fresh': fresh_sum, 'Spoiled': spoiled_sum, **raw}
    return freshness_id, top_name, raw.get(top_name, values[freshness_id]), probabilities


def _produce_freshness(crop: np.ndarray, produce: str) -> dict | None:
    """Kesegaran visual untuk satu jenis buah/sayur tertentu.

    Hanya probabilitas `fresh_<produce>` dan `stale_<produce>` yang dipakai,
    supaya hasil tidak tertukar dengan jenis buah/sayur lain dalam satu foto.
    """
    result = _freshness_model.predict(crop, imgsz=IMG_SIZE, device='cpu', verbose=False)[0]
    probs = result.probs
    if probs is None:
        return None
    values = [float(p) for p in probs.data.tolist()]
    by_name = {
        _freshness_names.get(idx, str(idx)).strip().lower(): value
        for idx, value in enumerate(values)
    }
    fresh_key = f'fresh_{produce}'
    stale_key = f'stale_{produce}'
    fresh_p = by_name.get(fresh_key, 0.0)
    stale_p = by_name.get(stale_key, 0.0)
    total = fresh_p + stale_p
    if total <= 0:
        return None
    if fresh_p >= stale_p:
        return {
            'class_name': fresh_key,
            'display_name': labels.freshness_label(fresh_key),
            'confidence': round(fresh_p / total, 4),
        }
    return {
        'class_name': stale_key,
        'display_name': labels.freshness_label(stale_key),
        'confidence': round(stale_p / total, 4),
    }


def _enrich(compartment: dict, crop: np.ndarray, class_name: str) -> None:
    """Lampirkan gizi, informasi pembusukan, dan kesegaran ke satu sekat."""
    nutrition = catalog.nutrition_for(class_name)
    if nutrition is not None:
        compartment['nutrition'] = nutrition
    spoilage = catalog.spoilage_for(class_name)
    if spoilage is not None:
        compartment['spoilage'] = spoilage

    produce = MENU_TO_PRODUCE.get(catalog.normalize(class_name))
    if produce:
        freshness = _produce_freshness(crop, produce)
        if freshness is not None:
            compartment['freshness_class_name'] = freshness['class_name']
            compartment['freshness_display_name'] = freshness['display_name']
            compartment['freshness_confidence'] = freshness['confidence']


def _whole_payload(img: np.ndarray, started: float) -> dict:
    menu_id, menu_class, menu_confidence, menu_probs = _predict_menu(img)
    freshness_id, freshness_class, freshness_confidence, freshness_probs = _predict_freshness(img)
    payload = {
        'menu_class_id': menu_id,
        'menu_class_name': menu_class,
        'menu_display_name': _display(menu_class),
        'menu_confidence': menu_confidence,
        'freshness_class_id': freshness_id,
        'freshness_class_name': freshness_class,
        'freshness_display_name': labels.freshness_label(freshness_class),
        'freshness_confidence': freshness_confidence,
        'menu_class_probabilities': menu_probs,
        'freshness_class_probabilities': freshness_probs,
        'latency_ms': round((time.perf_counter() - started) * 1000, 2),
    }
    nutrition = catalog.nutrition_for(menu_class)
    if nutrition is not None:
        payload['nutrition'] = nutrition
    spoilage = catalog.spoilage_for(menu_class)
    if spoilage is not None:
        payload['spoilage'] = spoilage
    return payload


def _parse_grid(grid: str | None) -> tuple[int, int]:
    if not grid:
        return tray.DEFAULT_ROWS, tray.DEFAULT_COLS
    parts = [part for part in grid.replace(',', 'x').lower().split('x') if part.strip()]
    try:
        if len(parts) == 1:
            value = max(1, min(int(parts[0]), MAX_COMPARTMENTS))
            return value, 1
        rows = max(1, min(int(parts[0]), MAX_COMPARTMENTS))
        cols = max(1, min(int(parts[1]), MAX_COMPARTMENTS // rows))
        return rows, cols
    except ValueError:
        return tray.DEFAULT_ROWS, tray.DEFAULT_COLS


@app.post('/predict')
async def predict(image: UploadFile = File(...)) -> dict:
    if _menu_model is None or _detector_model is None or _freshness_model is None:
        raise HTTPException(status_code=503, detail='model belum dimuat')
    return _whole_payload(_decode(await image.read()), time.perf_counter())


def _normalized_box(
    x1: int, y1: int, x2: int, y2: int, height: int, width: int
) -> tuple[list[float], list[list[float]]]:
    """Kotak deteksi dalam koordinat normalisasi (0-1) foto asli."""
    nx1 = max(0.0, min(1.0, x1 / width))
    nx2 = max(0.0, min(1.0, x2 / width))
    ny1 = max(0.0, min(1.0, y1 / height))
    ny2 = max(0.0, min(1.0, y2 / height))
    bbox = [nx1, ny1, nx2, ny2]
    quad = [[nx1, ny1], [nx2, ny1], [nx2, ny2], [nx1, ny2]]
    return bbox, quad


def _detect_food_compartments(img: np.ndarray) -> list[dict] | None:
    """Pendekatan dua-tahap: objekdeteksi.pt melokalisasi tiap objek makanan,
    lalu tiap crop dinamai namamakanan.pt. Kategori non-makanan (mis. uang)
    dilewati.

    Mengembalikan None bila tidak ada objek makanan terdeteksi sehingga caller
    dapat jatuh ke pembagian grid nampan.
    """
    height, width = img.shape[:2]
    persons = _person_boxes(img)
    det = _detector_model.predict(
        img, imgsz=DET_IMGSZ, conf=DET_CONF, iou=DET_IOU, device='cpu', verbose=False
    )[0]

    entries: list[dict] = []
    for box in _iter_boxes(det):
        category = _detector_names.get(int(box.cls[0]), '')
        if category.strip().lower() in NON_FOOD_CATEGORIES:
            continue
        x1, y1, x2, y2 = _clamp_box(*(int(v) for v in box.xyxy[0].tolist()), height, width)
        if _covered_by_person((x1, y1, x2, y2), persons):
            continue
        crop = img[y1:y2, x1:x2]
        if crop.size == 0 or (x2 - x1) * (y2 - y1) <= 0:
            continue
        px1, py1, px2, py2 = _pad_box(x1, y1, x2, y2, height, width)
        entries.append(
            {
                'category': category,
                'detection_confidence': float(box.conf[0]),
                'box': (x1, y1, x2, y2),
                'crop': crop,
                'name_crop': img[py1:py2, px1:px2],
            }
        )

    if not entries:
        return None

    if len(entries) > MAX_COMPARTMENTS:
        entries = sorted(entries, key=lambda entry: entry['detection_confidence'], reverse=True)[
            :MAX_COMPARTMENTS
        ]
    # Urutkan sekat kiri->kanan, atas->bawah agar penomoran stabil.
    entries.sort(key=lambda entry: (entry['box'][1], entry['box'][0]))

    compartments: list[dict] = []
    for index, entry in enumerate(entries):
        candidates = _name_candidates(entry['name_crop'], entry['category'])
        top = candidates[0] if candidates else None
        class_name = top['class_name'] if top is not None else ''
        top_conf = top['confidence'] if top is not None else 0.0
        x1, y1, x2, y2 = entry['box']
        bbox_norm, quad = _normalized_box(x1, y1, x2, y2, height, width)
        ratio, texture = tray.occupancy(entry['crop'])
        compartment = {
            'index': index,
            'row': 0,
            'col': index,
            'cell': f'O{index + 1}',
            'bbox_norm': bbox_norm,
            'bbox_quad_norm': quad,
            'empty': False,
            'food_ratio': round(ratio, 4),
            'texture': round(texture, 2),
            'detected_category': entry['category'],
            'detection_confidence': round(entry['detection_confidence'], 4),
            'menu_class_id': -1,
            'menu_class_name': class_name,
            'menu_display_name': _display(class_name),
            'menu_confidence': round(top_conf, 4),
            'mixed': False,
            'alternatives': {item['display']: item['confidence'] for item in candidates[:3]},
        }
        if class_name:
            _enrich(compartment, entry['name_crop'], class_name)
        compartments.append(compartment)
    return compartments


def _grid_compartments(img: np.ndarray, cells: list[tray.Cell]) -> list[dict]:
    """Pembagian baku grid nampan; fallback bila detektor tidak menemukan
    objek makanan. Tiap sekat tetap dinamai memakai namamakanan.pt."""
    rect = tray.find_tray(img)
    warped, _tray_detected, matrix = tray.normalize_tray(img, rect)

    crops: list[np.ndarray] = []
    occupancy: list[tuple[float, float]] = []
    for cell in cells:
        crop = tray.crop_cell(warped, cell)
        crops.append(crop)
        occupancy.append(tray.occupancy(crop))

    original_shape = img.shape
    warped_shape = warped.shape
    height, width = img.shape[:2]
    persons = _person_boxes(img)
    compartments = []
    for index, (cell, crop, (ratio, texture)) in enumerate(zip(cells, crops, occupancy)):
        empty = tray.is_empty(ratio, texture)
        quad = tray.cell_quad_norm(cell, matrix, warped_shape, original_shape)
        xs = [point[0] * width for point in quad]
        ys = [point[1] * height for point in quad]
        cell_box = (int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys)))
        if not empty and _covered_by_person(cell_box, persons):
            empty = True
        candidates = [] if empty else _name_candidates(crop, '')
        if not candidates:
            compartments.append(
                {
                    'index': index,
                    'row': cell.row,
                    'col': cell.col,
                    'cell': cell.label,
                    'bbox_norm': list(cell.bbox),
                    'bbox_quad_norm': quad,
                    'empty': empty,
                    'food_ratio': round(ratio, 4),
                    'texture': round(texture, 2),
                    'menu_class_id': -1,
                    'menu_class_name': '',
                    'menu_display_name': '',
                    'menu_confidence': 0.0,
                    'mixed': False,
                    'alternatives': {},
                }
            )
            continue

        top = candidates[0]
        compartment = {
            'index': index,
            'row': cell.row,
            'col': cell.col,
            'cell': cell.label,
            'bbox_norm': list(cell.bbox),
            'bbox_quad_norm': quad,
            'empty': False,
            'food_ratio': round(ratio, 4),
            'texture': round(texture, 2),
            'menu_class_id': -1,
            'menu_class_name': top['class_name'],
            'menu_display_name': top['display'],
            'menu_confidence': round(top['confidence'], 4),
            'mixed': False,
            'alternatives': {item['display']: item['confidence'] for item in candidates[:3]},
        }
        _enrich(compartment, crop, top['class_name'])
        compartments.append(compartment)
    return compartments


@app.post('/predict-tray')
async def predict_tray(
    image: UploadFile = File(...),
    grid: str | None = Form(None),
) -> dict:
    """Prediksi seluruh foto sekaligus per sekat nampan.

    Objek makanan dilokalisasi objekdeteksi.pt lalu tiap crop dinamai
    namamakanan.pt; bila detektor tidak menemukan makanan, dipakai grid
    nampan baku sebagai fallback. Koordinat sekat dikembalikan dalam persentase
    terhadap foto asli agar stabil walau resolusi berbeda.
    """
    if _menu_model is None or _detector_model is None or _freshness_model is None:
        raise HTTPException(status_code=503, detail='model belum dimuat')

    started = time.perf_counter()
    img = _decode(await image.read())
    rows, cols = _parse_grid(grid)
    cells = tray.build_grid(rows, cols)
    if len(cells) > MAX_COMPARTMENTS:
        raise HTTPException(status_code=400, detail=f'grid {rows}x{cols} melebihi batas {MAX_COMPARTMENTS} sekat')

    compartments = _detect_food_compartments(img)
    tray_detected = compartments is not None
    if compartments is None:
        compartments = _grid_compartments(img, cells)

    payload = _whole_payload(img, started)
    payload.update(
        {
            'tray_detected': tray_detected,
            'grid': {'rows': rows, 'cols': cols},
            'compartments': compartments,
            'latency_ms': round((time.perf_counter() - started) * 1000, 2),
        }
    )
    return payload


def _clamp_box(x1: int, y1: int, x2: int, y2: int, height: int, width: int) -> tuple[int, int, int, int]:
    x1 = max(0, min(x1, width - 1))
    y1 = max(0, min(y1, height - 1))
    x2 = max(0, min(x2, width))
    y2 = max(0, min(y2, height))
    if x2 <= x1:
        x2 = min(width, x1 + 1)
    if y2 <= y1:
        y2 = min(height, y1 + 1)
    return x1, y1, x2, y2


def _pad_box(x1: int, y1: int, x2: int, y2: int, height: int, width: int) -> tuple[int, int, int, int]:
    """Perluas kotak deteksi sebesar CROP_PAD tiap sisi agar crop berkonteks."""
    dx = int(round((x2 - x1) * CROP_PAD))
    dy = int(round((y2 - y1) * CROP_PAD))
    return _clamp_box(x1 - dx, y1 - dy, x2 + dx, y2 + dy, height, width)


@app.post('/predict-detect')
async def predict_detect(image: UploadFile = File(...), conf: str | None = Form(None)) -> dict:
    """Pendekatan dua-tahap: objekdeteksi.pt melokalisasi bbox + kategori umum,
    tiap crop dinamai namamakanan.pt untuk nama makanan Indonesia. Kategori
    non-makanan (mis. uang) dilewati tahap penamaan.
    """
    if _menu_model is None or _detector_model is None:
        raise HTTPException(status_code=503, detail='model belum dimuat')

    try:
        min_conf = float(conf) if conf not in (None, '') else DET_CONF
    except ValueError:
        raise HTTPException(status_code=400, detail='conf harus berupa angka')
    min_conf = max(0.0, min(min_conf, 1.0))

    started = time.perf_counter()
    img = _decode(await image.read())
    height, width = img.shape[:2]
    persons = _person_boxes(img)

    det = _detector_model.predict(
        img, imgsz=DET_IMGSZ, conf=min_conf, iou=DET_IOU, device='cpu', verbose=False
    )[0]

    boxes: list[dict] = []
    for box in _iter_boxes(det):
        category = _detector_names.get(int(box.cls[0]), '')
        x1, y1, x2, y2 = _clamp_box(*(int(v) for v in box.xyxy[0].tolist()), height, width)
        if _covered_by_person((x1, y1, x2, y2), persons):
            continue
        crop = img[y1:y2, x1:x2]
        if crop.size == 0:
            continue
        px1, py1, px2, py2 = _pad_box(x1, y1, x2, y2, height, width)
        boxes.append(
            {
                'kategori_umum': category,
                'confidence_deteksi': round(float(box.conf[0]), 4),
                'box': [x1, y1, x2, y2],
                'crop': crop,
                'name_crop': img[py1:py2, px1:px2],
            }
        )

    # Tahap 2: penamaan tiap crop memakai classifier namamakanan.pt.
    named: dict[int, tuple[int, str, float, dict[str, float]]] = {}
    for index, entry in enumerate(boxes):
        if entry['kategori_umum'].strip().lower() in NON_FOOD_CATEGORIES:
            continue
        candidates = _name_candidates(entry['name_crop'], entry['kategori_umum'])
        if not candidates:
            continue
        top = candidates[0]
        named[index] = (
            -1,
            top['class_name'],
            top['confidence'],
            {item['display']: item['confidence'] for item in candidates[:3]},
        )

    items = []
    for index, entry in enumerate(boxes):
        top_id, class_name, top_conf, alternatives = named.get(index, (-1, '', 0.0, {}))
        item = {
            'kategori_umum': entry['kategori_umum'],
            'nama_spesifik': _display(class_name),
            'nama_spesifik_asli': class_name,
            'confidence_deteksi': entry['confidence_deteksi'],
            'confidence_klasifikasi': round(top_conf, 4),
            'alternatives': alternatives,
            'box': entry['box'],
        }
        if class_name:
            nutrition = catalog.nutrition_for(class_name)
            if nutrition is not None:
                item['nutrition'] = nutrition
            spoilage = catalog.spoilage_for(class_name)
            if spoilage is not None:
                item['spoilage'] = spoilage
        items.append(item)

    return {
        'status': 'success',
        'total_item': len(items),
        'data': items,
        'latency_ms': round((time.perf_counter() - started) * 1000, 2),
    }
