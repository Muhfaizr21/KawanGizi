from fastapi.testclient import TestClient

from app import catalog
from app.main import (
    CROP_PAD,
    DETECTOR_MODEL_PATH,
    FRESHNESS_MODEL_PATH,
    MENU_MODEL_PATH,
    NON_FOOD_CATEGORIES,
    PERSON_MODEL_PATH,
    _clamp_box,
    _covered_by_person,
    _pad_box,
    app,
)


def test_clamp_box_keeps_coordinates_inside_image():
    assert _clamp_box(-10, -5, 500, 500, height=400, width=300) == (0, 0, 300, 400)


def test_clamp_box_fixes_inverted_or_degenerate_boxes():
    x1, y1, x2, y2 = _clamp_box(200, 100, 50, 40, height=400, width=300)
    assert (x1, y1) == (200, 100)
    assert x2 > x1 and y2 > y1

    x1, y1, x2, y2 = _clamp_box(299, 399, 999, 999, height=400, width=300)
    assert (x1, y1) == (299, 399)
    assert x2 == 300 and y2 == 400


def test_menu_model_defaults_to_42_class_food_classifier():
    assert MENU_MODEL_PATH.endswith('namamakanan.pt')


def test_detector_model_defaults_to_category_checkpoint():
    assert DETECTOR_MODEL_PATH.endswith('objekdeteksi.pt')


def test_freshness_model_defaults_to_fruit_vegetable_checkpoint():
    assert FRESHNESS_MODEL_PATH.endswith('kesegaranbuah.pt')


def test_non_food_categories_skip_classification():
    assert 'uang' in NON_FOOD_CATEGORIES


def test_person_model_is_optional_coco_filter():
    assert PERSON_MODEL_PATH.endswith('orang.pt')


def test_covered_by_person_drops_boxes_mostly_inside_person():
    persons = [(0, 0, 100, 100)]
    assert _covered_by_person((10, 10, 90, 90), persons) is True
    # Kotak makanan di samping orang tidak boleh dibuang.
    assert _covered_by_person((150, 150, 200, 200), persons) is False
    # Hanya bersinggungan sedikit tetap dipertahankan.
    assert _covered_by_person((90, 90, 200, 200), persons) is False
    assert _covered_by_person((10, 10, 90, 90), []) is False


def test_pad_box_expands_and_clamps_to_image():
    # CROP_PAD default 0.3 -> 30% tiap sisi; di-clamp ke batas citra.
    x1, y1, x2, y2 = _pad_box(100, 100, 200, 200, height=400, width=400)
    assert (x1, y1, x2, y2) == (70, 70, 230, 230)
    assert _pad_box(0, 0, 100, 100, height=400, width=400) == (0, 0, 130, 130)
    assert CROP_PAD >= 0


def test_nutrition_catalog_covers_all_42_classes():
    assert len(catalog.NUTRITION) == 42
    assert catalog.nutrition_for('ayam_goreng')['kalori'] == 297.0
    assert catalog.nutrition_for('nasi_putih')['nama_tampil'] == 'Nasi Putih'
    assert catalog.display_name('tumis_kangkung') == 'Tumis Kangkung'


def test_spoilage_catalog_covers_all_42_classes():
    assert len(catalog.SPOILAGE) == 42
    spoilage = catalog.spoilage_for('nasi_putih')
    assert spoilage is not None
    assert spoilage['category'] == 'cooked_starch'
    assert 'Bacillus cereus' in spoilage['risk']


def test_predict_detect_returns_503_without_lifespan_models():
    client = TestClient(app)
    response = client.post('/predict-detect', files={'image': ('x.jpg', b'', 'image/jpeg')})
    assert response.status_code == 503
