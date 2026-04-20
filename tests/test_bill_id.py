import pytest

from michigan_gov_mcp.bills import _clean_bill_id, bill_url, normalize_bill_id


def test_normalize_dashed():
    assert normalize_bill_id("2026-HB-5711") == "2026-HB-5711"


def test_normalize_spaced():
    assert normalize_bill_id("2026-hb-5711") == "2026-HB-5711"


def test_normalize_strips_leading_zeros():
    assert normalize_bill_id("2025-SB-0042") == "2025-SB-42"


def test_normalize_rejects_bare_id():
    with pytest.raises(ValueError):
        normalize_bill_id("HB5711")


def test_bill_url_encodes_object_name():
    url = bill_url("2026-HB-5711")
    assert url.endswith("ObjectName=2026-HB-5711")


def test_clean_bill_id_from_search_row():
    assert _clean_bill_id("HB 4001 of 2025") == "2025-HB-4001"
    assert _clean_bill_id("SB 0123 of 2026") == "2026-SB-123"
