#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""由字典 JSON 生成交付用 xlsx（合作方式字典 + 字段说明 + 元信息）。"""

from __future__ import annotations

import json
import re
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "cooperation_mode_dictionary.json"
TARGET = ROOT / "data" / "cooperation_mode_dictionary.xlsx"

HEADERS = ["编码", "名称", "定义", "常见周期", "常见计价方式", "适用的需求类型示例"]
FIELD_HEADERS = ["字段名", "字段键", "类型", "约束", "示例"]

FIELD_ROWS = [
    ["编码", "code", "string", "必填；大写字母开头，3 至 32 位，全表唯一", "PROCUREMENT"],
    ["名称", "name", "string", "必填；中文简称，与编码一一对应", "采购"],
    ["定义", "definition", "string", "必填；不超过 40 字", "需方按约定条件向供方购买货物或服务"],
    ["常见周期", "typical_cycle", "string", "必填；写时间跨度与频次，不写具体日期", "单次 2 至 6 周"],
    ["常见计价方式", "pricing_mode", "string", "必填；只写计价方式，不写金额", "按单价乘数量结算"],
    ["适用的需求类型示例", "applicable_demand_types", "array[string]", "必填；1 至 5 条虚拟示例", "办公与运营物资批量采购"],
]

HEADER_FILL = PatternFill("solid", fgColor="2F5D8A")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
THIN = Side(style="thin", color="C9D3DD")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(vertical="top", wrap_text=True)
CENTER = Alignment(horizontal="center", vertical="center")
FIXED_TIME = datetime(2026, 12, 4, 0, 0, 0)
FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)


def style_header(sheet, headers: List[str]) -> None:
    for column, title in enumerate(headers, start=1):
        cell = sheet.cell(row=1, column=column, value=title)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = BORDER
    sheet.freeze_panes = "A2"


def build_workbook(dictionary: Dict[str, Any]) -> Workbook:
    meta = dictionary["dictionary"]
    items = dictionary["items"]

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "合作方式字典"
    style_header(sheet, HEADERS)
    for row_index, item in enumerate(items, start=2):
        values = [
            item["code"],
            item["name"],
            item["definition"],
            item["typical_cycle"],
            item["pricing_mode"],
            "；".join(item["applicable_demand_types"]),
        ]
        for column, value in enumerate(values, start=1):
            cell = sheet.cell(row=row_index, column=column, value=value)
            cell.alignment = WRAP
            cell.border = BORDER
    for column, width in enumerate([24, 14, 44, 36, 42, 40], start=1):
        sheet.column_dimensions[get_column_letter(column)].width = width
    sheet.auto_filter.ref = "A1:" + get_column_letter(len(HEADERS)) + str(len(items) + 1)

    fields = workbook.create_sheet("字段说明")
    style_header(fields, FIELD_HEADERS)
    for row_index, row in enumerate(FIELD_ROWS, start=2):
        for column, value in enumerate(row, start=1):
            cell = fields.cell(row=row_index, column=column, value=value)
            cell.alignment = WRAP
            cell.border = BORDER
    for column, width in enumerate([22, 26, 16, 46, 42], start=1):
        fields.column_dimensions[get_column_letter(column)].width = width

    info = workbook.create_sheet("元信息")
    style_header(info, ["键", "值"])
    info_rows = [
        ["字典编码", meta["code"]],
        ["字典名称", meta["name"]],
        ["版本", meta["version"]],
        ["语言", meta["locale"]],
        ["适用范围", meta["scope"]],
        ["条目数", meta["item_count"]],
        ["定义字数上限", meta["definition_max_length"]],
        ["更新日期", meta["updated_at"]],
        ["属性清单", "、".join(meta["required_attributes"])],
    ]
    for row_index, row in enumerate(info_rows, start=2):
        for column, value in enumerate(row, start=1):
            cell = info.cell(row=row_index, column=column, value=value)
            cell.alignment = WRAP
            cell.border = BORDER
    info.column_dimensions["A"].width = 20
    info.column_dimensions["B"].width = 60

    workbook.properties.creator = "dictionary-builder"
    workbook.properties.lastModifiedBy = "dictionary-builder"
    workbook.properties.title = "合作方式标签字典"
    workbook.properties.created = FIXED_TIME
    workbook.properties.modified = FIXED_TIME

    return workbook


def normalize_zip_timestamps(path: Path) -> None:
    """把 xlsx 内各 zip 条目的时间戳固定，保证同一输入重复构建字节一致。"""
    tmp = path.with_name(path.name + ".tmp")
    with zipfile.ZipFile(path, "r") as src, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "docProps/core.xml":
                text = data.decode("utf-8")
                text = re.sub(
                    r"(<dcterms:modified[^>]*>)[^<]*(</dcterms:modified>)",
                    r"\g<1>2026-12-04T00:00:00Z\g<2>",
                    text,
                )
                data = text.encode("utf-8")
            info = zipfile.ZipInfo(item.filename, date_time=FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = item.external_attr
            dst.writestr(info, data)
    tmp.replace(path)


def main() -> int:
    dictionary = json.loads(SOURCE.read_text(encoding="utf-8"))
    workbook = build_workbook(dictionary)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(TARGET)
    normalize_zip_timestamps(TARGET)
    size = TARGET.stat().st_size
    parts = [
        "已生成 " + TARGET.relative_to(ROOT).as_posix(),
        str(len(dictionary["items"])) + " 条 × " + str(len(HEADERS)) + " 列",
        str(len(workbook.sheetnames)) + " 个工作表：" + "、".join(workbook.sheetnames),
        str(size) + " 字节",
    ]
    print("，".join(parts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
