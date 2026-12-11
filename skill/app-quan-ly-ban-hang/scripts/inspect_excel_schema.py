"""Inspect ANY user-provided .xlsx file to auto-map sheets, columns, values & duplicates for App generation."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import openpyxl


def detect_header_row(ws: Any, max_scan: int = 20) -> tuple[int, list[tuple[int, str]]]:
    best_row = 1
    best_cols: list[tuple[int, str]] = []
    for r in range(1, min(max_scan, ws.max_row) + 1):
        cols: list[tuple[int, str]] = []
        for c in range(1, min(60, ws.max_column) + 1):
            v = ws.cell(r, c).value
            if isinstance(v, str) and v.strip():
                cols.append((c, v.strip()))
        if len(cols) > len(best_cols):
            best_row = r
            best_cols = cols
    return best_row, best_cols


def inspect_workbook(xlsx_path: Path) -> dict[str, Any]:
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    report: dict[str, Any] = {
        "file": str(xlsx_path),
        "sheet_count": len(wb.sheetnames),
        "sheets": [],
    }
    for name in wb.sheetnames:
        ws = wb[name]
        h_row, cols = detect_header_row(ws)
        headers = [label for _, label in cols]
        sample_rows = []
        non_empty_rows = 0
        exact_seen: Counter[tuple[Any, ...]] = Counter()
        col_uniques: dict[str, set[str]] = {h: set() for h in headers}

        for r in range(h_row + 1, ws.max_row + 1):
            vals = [ws.cell(r, c_idx).value for c_idx, _ in cols]
            if not any(v is not None and str(v).strip() != "" for v in vals):
                continue
            non_empty_rows += 1
            key = tuple(str(v).strip() if v is not None else "" for v in vals)
            exact_seen[key] += 1
            if len(sample_rows) < 3:
                sample_rows.append(
                    {h: (str(v)[:60] if v is not None else None) for h, v in zip(headers, vals)}
                )
            for h, v in zip(headers, vals):
                if v is not None and len(col_uniques[h]) < 15:
                    col_uniques[h].add(str(v).strip()[:40])

        exact_dups = sum(cnt - 1 for cnt in exact_seen.values() if cnt > 1)
        report["sheets"].append(
            {
                "name": name,
                "header_row": h_row,
                "column_count": len(headers),
                "data_rows": non_empty_rows,
                "exact_duplicate_rows": exact_dups,
                "headers": headers,
                "low_cardinality_values": {
                    h: sorted(list(vals))
                    for h, vals in col_uniques.items()
                    if 1 <= len(vals) <= 12
                },
                "sample_rows": sample_rows,
            }
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Phân tích cấu trúc file Excel bất kỳ để AI tự động dựng App Quản lý Bán hàng."
    )
    parser.add_argument("xlsx", help="Đường dẫn tới file .xlsx nguồn của người dùng")
    args = parser.parse_args()
    path = Path(args.xlsx)
    if not path.exists():
        print(f"[LỖI] Không tìm thấy file: {path}", file=sys.stderr)
        raise SystemExit(1)
    result = inspect_workbook(path)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
