from app.services.extraction_service import extract_diagnosis_list, normalize_date, normalize_time


def test_date_normalization_handles_chinese_and_compact_formats():
    assert normalize_date("2024年10月1日") == "2024-10-01"
    assert normalize_date("20241001") == "2024-10-01"
    assert normalize_date("2024骞?0鏈?1鏃?") == "2024-10-01"


def test_time_normalization_handles_chinese_time():
    assert normalize_time("13时3分") == "13:03"
    assert normalize_time("13鏃?3鍒?") == "13:03"


def test_diagnosis_list_extraction_splits_numbered_items():
    text = "1. 细菌性肺炎；2. 窦性心动过缓；3. 胃炎"
    assert extract_diagnosis_list(text) == ["细菌性肺炎", "窦性心动过缓", "胃炎"]
