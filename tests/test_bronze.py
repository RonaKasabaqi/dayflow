from ingestion.bronze import payload_hash


def test_hash_ignores_key_order_and_generationtime():
    a = {"x": 1, "y": 2, "generationtime_ms": 0.1}
    b = {"y": 2, "x": 1, "generationtime_ms": 0.9}
    assert payload_hash(a) == payload_hash(b)


def test_hash_changes_when_data_changes():
    a = {"x": 1, "y": 2}
    c = {"x": 1, "y": 3}
    assert payload_hash(a) != payload_hash(c)


def test_hash_is_64_hex_characters():
    h = payload_hash({"x": 1})
    assert len(h) == 64