from michigan_gov_mcp.mcl import _normalize_section_label, _section_object_name


def test_section_object_name_from_dotted():
    assert _section_object_name("750.520b") == "mcl-750-520b"


def test_section_object_name_passthrough():
    assert _section_object_name("mcl-750-520b") == "mcl-750-520b"


def test_section_object_name_strips_spaces():
    assert _section_object_name(" 750 . 520b ") == "mcl-750-520b"


def test_normalize_section_label():
    assert _normalize_section_label("mcl-750-520b") == "750.520b"
    assert _normalize_section_label("750.520B") == "750.520b"
