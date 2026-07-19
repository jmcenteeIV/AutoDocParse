import json

from app.services.vlm_prompt import FIELDS_SCHEMA, parse_page_payload


def _payload(fields: list[dict]) -> str:
    return json.dumps({"fields": fields})


def _field(**overrides) -> dict:
    base = {
        "name": "PatientName",
        "value": "Sylvia Johnson",
        "bbox": {"left": 0.1, "top": 0.1, "right": 0.4, "bottom": 0.15},
        "confidence": 0.9,
    }
    base.update(overrides)
    return base


def test_valid_payload():
    result = parse_page_payload(_payload([_field()]), page_number=2)
    assert len(result.fields) == 1
    f = result.fields[0]
    assert f.name == "PatientName"
    assert f.value == "Sylvia Johnson"
    assert f.page == 2
    assert f.line_item_id == -1
    assert result.page_score == 0.9


def test_markdown_fenced_json_repaired():
    raw = "```json\n" + _payload([_field()]) + "\n```\nDone."
    result = parse_page_payload(raw, page_number=1)
    assert len(result.fields) == 1


def test_garbage_scores_zero():
    result = parse_page_payload("not json at all", page_number=1)
    assert result.fields == []
    assert result.page_score == 0.0


def test_empty_fields_scores_zero():
    result = parse_page_payload(_payload([]), page_number=1)
    assert result.fields == []
    assert result.page_score == 0.0


def test_out_of_range_values_clamped():
    raw = _payload([
        _field(
            bbox={"left": -0.2, "top": 0.1, "right": 1.5, "bottom": 0.9},
            confidence=1.7,
        )
    ])
    result = parse_page_payload(raw, page_number=1)
    f = result.fields[0]
    assert f.bbox.left == 0.0
    assert f.bbox.right == 1.0
    assert f.confidence == 1.0
    # bbox was not sane pre-clamp -> valid_bbox_fraction 0 -> score 0
    assert result.page_score == 0.0


def test_empty_value_fields_dropped():
    raw = _payload([_field(), _field(value="   ")])
    result = parse_page_payload(raw, page_number=1)
    assert len(result.fields) == 1


def test_degenerate_bbox_dropped():
    raw = _payload([_field(bbox={"left": 0.5, "top": 0.5, "right": 0.5, "bottom": 0.5})])
    result = parse_page_payload(raw, page_number=1)
    assert result.fields == []
    assert result.page_score == 0.0


def test_pascal_case_normalization():
    raw = _payload([
        _field(name="date of birth:"),
        _field(name="Insurance Co. Address"),
        _field(name="AlreadyPascal"),
    ])
    result = parse_page_payload(raw, page_number=1)
    names = [f.name for f in result.fields]
    assert names == ["DateOfBirth", "InsuranceCoAddress", "AlreadyPascal"]


def test_page_score_mean_times_bbox_fraction():
    raw = _payload([
        _field(confidence=0.8),
        _field(confidence=0.6, bbox={"left": 0.9, "top": 0.1, "right": 0.2, "bottom": 0.3}),
    ])
    # Second bbox insane (left > right) -> dropped after clamp; 1 of 2 raw bboxes sane
    result = parse_page_payload(raw, page_number=1)
    assert len(result.fields) == 1
    assert abs(result.page_score - 0.8 * 0.5) < 1e-9


def test_schema_has_no_numeric_constraints():
    def walk(node):
        if isinstance(node, dict):
            assert "minimum" not in node and "maximum" not in node
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(FIELDS_SCHEMA)
