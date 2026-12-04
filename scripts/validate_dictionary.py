#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验合作方式标签字典，并输出机器可读检查记录。

检查项覆盖三条验收标准：
  AC1  不少于 12 项，每项 6 个属性完整；
  AC2  定义不超过 40 字；
  AC3  JSON 可解析（UTF-8 无 BOM）且编码唯一。

用法：
  python scripts/validate_dictionary.py
  python scripts/validate_dictionary.py --log docs/checks/ac-states.log
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DICT = ROOT / "data" / "cooperation_mode_dictionary.json"
DEFAULT_SCHEMA = ROOT / "data" / "schema" / "cooperation_mode_dictionary.schema.json"
REL_DICT = "data/cooperation_mode_dictionary.json"
REL_SCHEMA = "data/schema/cooperation_mode_dictionary.schema.json"

REQUIRED_ATTRIBUTES = [
    "code",
    "name",
    "definition",
    "typical_cycle",
    "pricing_mode",
    "applicable_demand_types",
]

MANDATED_NAMES = [
    "采购",
    "外包",
    "联合研发",
    "代理分销",
    "渠道合作",
    "战略投资",
    "股权合作",
    "联合营销",
    "技术授权",
    "人才合作",
    "资源置换",
    "场地合作",
]

DEFINITION_MAX_LENGTH = 40
MIN_ITEMS = 12
CODE_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]{2,31}$")


@dataclass
class CheckResult:
    """一条机器可读检查记录：AC / 状态项 / 期望值 / 实测值 / 结果 / 证据文件。"""

    ac: str
    item: str
    expect: str
    actual: str
    ok: bool
    evidence: str

    def as_log_line(self) -> str:
        status = "PASS" if self.ok else "FAIL"
        return (
            f"AC={self.ac} | 状态项={self.item} | 期望值={self.expect} | "
            f"实测值={self.actual} | 结果={status} | 证据文件={self.evidence}"
        )


def _non_empty(value: Any) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return len(value) > 0 and all(_non_empty(v) for v in value)
    return value is not None


def _item_complete(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    if set(item.keys()) != set(REQUIRED_ATTRIBUTES):
        return False
    return all(_non_empty(item.get(key)) for key in REQUIRED_ATTRIBUTES)


def check_json_text(raw: bytes) -> CheckResult:
    """AC3 前半：文件必须是 UTF-8 无 BOM 且 json.loads 能解析。"""
    if raw.startswith(b"\xef\xbb\xbf"):
        return CheckResult("3", "JSON 文件编码", "UTF-8 无 BOM", "带 BOM", False, REL_DICT)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return CheckResult("3", "JSON 文件编码", "UTF-8 无 BOM", f"解码失败：{exc}", False, REL_DICT)
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        return CheckResult("3", "JSON 可解析", "json.loads 成功", f"解析失败：{exc}", False, REL_DICT)
    keys = "、".join(sorted(parsed.keys())) if isinstance(parsed, dict) else type(parsed).__name__
    return CheckResult("3", "JSON 可解析", "json.loads 成功且顶层为对象", f"顶层键：{keys}", isinstance(parsed, dict), REL_DICT)


def validate(dictionary: Dict[str, Any], evidence: str = REL_DICT) -> List[CheckResult]:
    """对已解析的字典执行 AC1 / AC2 / AC3 检查。"""
    items = dictionary.get("items") or []
    meta = dictionary.get("dictionary") or {}
    total = len(items)
    checks: List[CheckResult] = []

    # AC1：条目数、6 个属性完整、必备 12 类覆盖
    checks.append(
        CheckResult("1", "条目数", f">={MIN_ITEMS}", str(total), total >= MIN_ITEMS, evidence)
    )
    complete = sum(1 for item in items if _item_complete(item))
    checks.append(
        CheckResult(
            "1",
            "每项 6 个属性完整",
            f"{total}/{total} 项含且仅含 {len(REQUIRED_ATTRIBUTES)} 个属性且均非空",
            f"{complete}/{total}",
            complete == total and total >= MIN_ITEMS,
            evidence,
        )
    )
    names = {item.get("name") for item in items if isinstance(item, dict)}
    missing = [name for name in MANDATED_NAMES if name not in names]
    covered = f"{len(MANDATED_NAMES) - len(missing)}/{len(MANDATED_NAMES)}"
    if missing:
        covered += "，缺：" + "、".join(missing)
    checks.append(
        CheckResult("1", "必备 12 类合作方式覆盖", f"覆盖 {len(MANDATED_NAMES)} 类", covered, not missing, evidence)
    )

    # AC2：定义字数
    definitions = [item.get("definition", "") for item in items if isinstance(item, dict)]
    longest = max((len(text) for text in definitions), default=0)
    checks.append(
        CheckResult("2", "定义字数上限", f"<={DEFINITION_MAX_LENGTH} 字", f"最长 {longest} 字", longest <= DEFINITION_MAX_LENGTH, evidence)
    )
    over = [item.get("name") for item in items if isinstance(item, dict) and len(item.get("definition", "")) > DEFINITION_MAX_LENGTH]
    actual = f"{total - len(over)}/{total}"
    if over:
        actual += "，超限：" + "、".join(str(name) for name in over)
    checks.append(CheckResult("2", "逐项定义合规", f"{total}/{total} 项不超过 {DEFINITION_MAX_LENGTH} 字", actual, not over, evidence))

    # AC3：编码唯一、编码格式、属性个数
    codes = [item.get("code") for item in items if isinstance(item, dict)]
    duplicated = sorted({str(code) for code in codes if codes.count(code) > 1})
    unique_actual = f"{len(set(codes))} 个唯一编码"
    if duplicated:
        unique_actual += "，重复：" + "、".join(duplicated)
    checks.append(CheckResult("3", "编码唯一", f"{total} 个编码互不重复", unique_actual, not duplicated, evidence))
    bad_format = [str(code) for code in codes if not CODE_PATTERN.match(str(code))]
    checks.append(
        CheckResult(
            "3",
            "编码格式",
            "大写字母开头，3 至 32 位，仅含大写字母、数字与下划线",
            f"{total - len(bad_format)}/{total} 合规",
            not bad_format,
            evidence,
        )
    )
    exact = sum(1 for item in items if isinstance(item, dict) and len(item.keys()) == len(REQUIRED_ATTRIBUTES))
    checks.append(
        CheckResult("3", "条目属性个数", f"每项恰为 {len(REQUIRED_ATTRIBUTES)} 个属性", f"{exact}/{total}", exact == total, evidence)
    )
    declared = meta.get("item_count")
    checks.append(
        CheckResult("3", "元信息条目数一致", "dictionary.item_count 与 items 长度一致", f"{declared} / {total}", declared == total, evidence)
    )
    return checks


def check_schema(dictionary: Dict[str, Any], schema_path: Path = DEFAULT_SCHEMA) -> CheckResult:
    """用 JSON Schema 交叉校验结构；未安装 jsonschema 时如实记为失败。"""
    try:
        import jsonschema  # noqa: PLC0415
    except ImportError:
        return CheckResult("3", "JSON Schema 校验", "jsonschema 可用", "未安装 jsonschema", False, REL_SCHEMA)
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(dictionary), key=lambda err: list(err.path))
    if errors:
        first = errors[0]
        where = "/".join(str(part) for part in first.path) or "(根)"
        return CheckResult("3", "JSON Schema 校验", "0 处结构错误", f"{len(errors)} 处，首处 {where}: {first.message}", False, REL_SCHEMA)
    return CheckResult("3", "JSON Schema 校验", "0 处结构错误", "0 处", True, REL_SCHEMA)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验合作方式标签字典")
    parser.add_argument("--json", type=Path, default=DEFAULT_DICT, help="字典 JSON 路径")
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA, help="JSON Schema 路径")
    parser.add_argument("--log", type=Path, default=None, help="机器可读检查记录输出路径")
    args = parser.parse_args(argv)

    raw = args.json.read_bytes()
    parsed = json.loads(raw.decode("utf-8"))
    checks = [check_json_text(raw)]
    checks.extend(validate(parsed))
    checks.append(check_schema(parsed, args.schema))

    header = [
        "# 合作方式标签字典 · 机器可读检查记录",
        "# 字段：AC | 状态项 | 期望值 | 实测值 | 结果 | 证据文件",
        f"# 数据文件：{REL_DICT}",
        f"# 结构文件：{REL_SCHEMA}",
    ]
    passed = sum(1 for check in checks if check.ok)
    failed = len(checks) - passed
    lines = [check.as_log_line() for check in checks]
    summary = f"汇总：PASS {passed} / FAIL {failed} / 合计 {len(checks)}"

    for line in header + lines:
        print(line)
    print(summary)

    if args.log is not None:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        args.log.write_text("\n".join(header + lines + [summary]) + "\n", encoding="utf-8")
        print(f"检查记录已写入 {args.log.as_posix()}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
