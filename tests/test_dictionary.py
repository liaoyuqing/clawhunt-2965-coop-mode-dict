# -*- coding: utf-8 -*-
"""合作方式标签字典的验收测试：正向校验 + 反向对照 + 产物一致性。"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "cooperation_mode_dictionary.json"
XLSX = ROOT / "data" / "cooperation_mode_dictionary.xlsx"
MARKDOWN = ROOT / "docs" / "cooperation-mode-dictionary.md"
SCHEMA = ROOT / "data" / "schema" / "cooperation_mode_dictionary.schema.json"

sys.path.insert(0, str(ROOT / "scripts"))
import build_xlsx  # noqa: E402
import validate_dictionary as vd  # noqa: E402


@pytest.fixture(scope="module")
def raw() -> bytes:
    return DATA.read_bytes()


@pytest.fixture(scope="module")
def dictionary(raw: bytes) -> dict:
    return json.loads(raw.decode("utf-8"))


def test_json_is_utf8_without_bom(raw: bytes) -> None:
    assert not raw.startswith(b"\xef\xbb\xbf")
    json.loads(raw.decode("utf-8"))


def test_item_count_at_least_twelve(dictionary: dict) -> None:
    assert len(dictionary["items"]) >= 12
    assert dictionary["dictionary"]["item_count"] == len(dictionary["items"])


def test_each_item_has_exactly_six_attributes(dictionary: dict) -> None:
    for item in dictionary["items"]:
        assert list(item.keys()) == vd.REQUIRED_ATTRIBUTES
        for key in vd.REQUIRED_ATTRIBUTES:
            assert item[key] not in ("", [], None)


def test_definition_length_within_limit(dictionary: dict) -> None:
    for item in dictionary["items"]:
        assert len(item["definition"]) <= 40, item["name"]


def test_codes_are_unique_and_well_formed(dictionary: dict) -> None:
    codes = [item["code"] for item in dictionary["items"]]
    assert len(codes) == len(set(codes))
    for code in codes:
        assert re.fullmatch(r"[A-Z][A-Z0-9_]{2,31}", code), code


def test_mandated_cooperation_modes_present(dictionary: dict) -> None:
    names = {item["name"] for item in dictionary["items"]}
    missing = [name for name in vd.MANDATED_NAMES if name not in names]
    assert missing == []


def test_pricing_mode_never_mentions_amounts(dictionary: dict) -> None:
    for item in dictionary["items"]:
        pricing = item["pricing_mode"]
        assert "元" not in pricing, item["name"]
        assert not re.search(r"[0-9]+\s*(万|千)?\s*元", pricing), item["name"]


def test_schema_validation_reports_no_errors(dictionary: dict) -> None:
    result = vd.check_schema(dictionary, SCHEMA)
    assert result.ok, result.actual


def test_validate_returns_all_pass(dictionary: dict) -> None:
    checks = vd.validate(dictionary)
    failed = [check.as_log_line() for check in checks if not check.ok]
    assert failed == []


def test_duplicate_code_is_rejected(dictionary: dict) -> None:
    broken = copy.deepcopy(dictionary)
    broken["items"][1]["code"] = broken["items"][0]["code"]
    checks = vd.validate(broken)
    assert any(check.item == "编码唯一" and not check.ok for check in checks)


def test_overlong_definition_is_rejected(dictionary: dict) -> None:
    broken = copy.deepcopy(dictionary)
    broken["items"][0]["definition"] = "长" * 41
    checks = vd.validate(broken)
    assert any(check.item == "定义字数上限" and not check.ok for check in checks)


def test_missing_attribute_is_rejected(dictionary: dict) -> None:
    broken = copy.deepcopy(dictionary)
    del broken["items"][0]["typical_cycle"]
    checks = vd.validate(broken)
    assert any(check.item == "每项 6 个属性完整" and not check.ok for check in checks)


def test_xlsx_matches_json(dictionary: dict) -> None:
    assert XLSX.is_file(), "缺少 xlsx 交付物"
    workbook = load_workbook(XLSX)
    assert workbook.sheetnames == ["合作方式字典", "字段说明", "元信息"]
    sheet = workbook["合作方式字典"]
    rows = list(sheet.iter_rows(min_row=1, values_only=True))
    assert list(rows[0]) == ["编码", "名称", "定义", "常见周期", "常见计价方式", "适用的需求类型示例"]
    assert len(rows) == len(dictionary["items"]) + 1
    for row, item in zip(rows[1:], dictionary["items"]):
        expected = (
            item["code"],
            item["name"],
            item["definition"],
            item["typical_cycle"],
            item["pricing_mode"],
            "；".join(item["applicable_demand_types"]),
        )
        assert row == expected


def test_xlsx_build_is_deterministic(dictionary: dict, tmp_path) -> None:
    first = tmp_path / "first.xlsx"
    second = tmp_path / "second.xlsx"
    for target in (first, second):
        workbook = build_xlsx.build_workbook(dictionary)
        workbook.save(target)
        build_xlsx.normalize_zip_timestamps(target)
    assert first.read_bytes() == second.read_bytes()


def test_markdown_lists_every_item(dictionary: dict) -> None:
    assert MARKDOWN.is_file(), "缺少 Markdown 文档"
    text = MARKDOWN.read_text(encoding="utf-8")
    for item in dictionary["items"]:
        assert text.count("`" + item["code"] + "`") == 1, item["code"]
        assert item["name"] in text
