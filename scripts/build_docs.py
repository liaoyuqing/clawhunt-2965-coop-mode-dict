#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""由字典 JSON 生成人读版 Markdown 文档（docs/cooperation-mode-dictionary.md）。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "cooperation_mode_dictionary.json"
TARGET = ROOT / "docs" / "cooperation-mode-dictionary.md"

FIELD_SPECS = [
    ("code", "编码", "string", "大写字母开头，3 至 32 位，全表唯一，作为外部引用的外键"),
    ("name", "名称", "string", "中文简称，展示用"),
    ("definition", "定义", "string", "不超过 40 字"),
    ("typical_cycle", "常见周期", "string", "时间跨度与频次，不写具体日期"),
    ("pricing_mode", "常见计价方式", "string", "只写计价方式，不写金额"),
    ("applicable_demand_types", "适用的需求类型示例", "array[string]", "1 至 5 条虚拟示例"),
]


def render(dictionary: Dict[str, Any]) -> str:
    meta = dictionary["dictionary"]
    items = dictionary["items"]
    lines: List[str] = []
    lines.append("# 合作方式标签字典（v" + meta["version"] + "）")
    lines.append("")
    lines.append("适用范围：" + meta["scope"] + "。条目数 " + str(meta["item_count"]) + " 项，每项 6 个属性，定义不超过 " + str(meta["definition_max_length"]) + " 字，更新日期 " + meta["updated_at"] + "。")
    lines.append("")
    lines.append("本文件由 `scripts/build_docs.py` 从 `data/cooperation_mode_dictionary.json` 生成，")
    lines.append("请勿手工编辑；修改数据后重跑脚本。")
    lines.append("")
    lines.append("## 字段规范")
    lines.append("")
    lines.append("| 字段键 | 中文字段 | 类型 | 约束 |")
    lines.append("| --- | --- | --- | --- |")
    for key, label, kind, rule in FIELD_SPECS:
        lines.append("| `" + key + "` | " + label + " | " + kind + " | " + rule + " |")
    lines.append("")
    lines.append("## 字典条目")
    lines.append("")
    lines.append("| 编码 | 名称 | 定义 | 常见周期 | 常见计价方式 | 适用的需求类型示例 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for item in items:
        row = "| `" + item["code"] + "` | " + item["name"] + " | " + item["definition"]
        row += " | " + item["typical_cycle"] + " | " + item["pricing_mode"]
        row += " | " + "；".join(item["applicable_demand_types"]) + " |"
        lines.append(row)
    lines.append("")
    lines.append("## 使用约定")
    lines.append("")
    lines.append("- 供需条目、能力卡与商机只引用 `code` 作为外键，界面展示用 `name`。")
    lines.append("- 编码一经发布不复用；新增合作方式追加新编码，废弃条目保留编码并标记停用。")
    lines.append("- 一条业务记录可以选择多个合作方式标签，标签之间没有互斥关系。")
    lines.append("- 定义保持一句话，超过 40 字时拆成两条，或在业务侧说明中展开。")
    lines.append("")
    lines.append("## 校验方式")
    lines.append("")
    lines.append("```")
    lines.append("python scripts/validate_dictionary.py")
    lines.append("python -m pytest -q")
    lines.append("```")
    lines.append("")
    lines.append("校验记录见 `docs/checks/ac-states.log`。")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    dictionary = json.loads(SOURCE.read_text(encoding="utf-8"))
    text = render(dictionary)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(text, encoding="utf-8")
    print("已生成 " + TARGET.relative_to(ROOT).as_posix() + "，" + str(len(dictionary["items"])) + " 条，" + str(len(text)) + " 字符")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
