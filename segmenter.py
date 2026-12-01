"""CSV parsing and segmentation without implicit conversion of source cells."""
from __future__ import annotations

import csv
import io
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

MAX_BYTES = 20 * 1024 * 1024
MAX_ROWS = 100_000
MAX_COLUMNS = 300


@dataclass
class Table:
    headers: list[str]
    rows: list[list[str]]
    encoding: str


def read_csv(data: bytes, encoding: str = "自動判定") -> Table:
    if not data:
        raise ValueError("CSVファイルが空です。")
    if len(data) > MAX_BYTES:
        raise ValueError("CSVは20MB以下にしてください。")
    candidates = ["utf-8-sig", "cp932"] if encoding == "自動判定" else [encoding]
    for candidate in candidates:
        try:
            content = data.decode(candidate)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("文字コードを読み取れません。UTF-8またはCP932のCSVをご用意ください。")
    if "\x00" in content:
        raise ValueError("CSVとして読み取れません。UTF-8またはCP932で保存してください。")
    try:
        reader = csv.reader(io.StringIO(content, newline=""), strict=True)
        headers = next(reader, [])
        if not headers or any(not h.strip() for h in headers):
            raise ValueError("1行目には空欄のない列名を指定してください。")
        if len(headers) != len(set(headers)):
            raise ValueError("列名が重複しています。一意の列名にしてください。")
        if len(headers) > MAX_COLUMNS:
            raise ValueError("列数は300列以下にしてください。")
        rows = []
        for row in reader:
            if not row:  # Ignore entirely blank physical lines, not empty cells.
                continue
            if len(row) != len(headers):
                raise ValueError(f"CSVの{reader.line_num}行目の列数が見出しと一致しません。")
            rows.append(row)
            if len(rows) > MAX_ROWS:
                raise ValueError("データは100,000行以下にしてください。")
    except csv.Error as exc:
        raise ValueError(f"CSVの書式が不正です: {exc}") from exc
    if not rows:
        raise ValueError("見出しの下にデータ行が必要です。")
    return Table(headers, rows, candidate)


def number(value: str) -> Decimal | None:
    # Commas are accepted only as standard groups of three digits.
    import re
    text = value.strip()
    if "," in text:
        if not re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+(\.\d+)?", text):
            return None
        text = text.replace(",", "")
    try:
        result = Decimal(text)
        return result if result.is_finite() else None
    except InvalidOperation:
        return None


def segment(table: Table, column: str, lower: str, upper: str,
            output_column: str = "セグメント") -> tuple[Table, dict[str, int]]:
    low, high = number(lower), number(upper)
    if low is None or high is None or low >= high:
        raise ValueError("境界値は数値で入力し、下限を上限より小さくしてください。")
    output_column = output_column.strip()
    if not output_column:
        raise ValueError("追加する列名を入力してください。")
    if output_column in table.headers:
        raise ValueError("追加する列名が既存の列と重複しています。別の列名にしてください。")
    if column not in table.headers:
        raise ValueError("判定対象の列がありません。")
    index = table.headers.index(column)
    counts = Counter({"A": 0, "B": 0, "C": 0, "判定不可": 0})
    rows = []
    for row in table.rows:
        value = number(row[index])
        label = "判定不可" if value is None else "A" if value >= high else "B" if value >= low else "C"
        rows.append([*row, label])
        counts[label] += 1
    return Table([*table.headers, output_column], rows, table.encoding), dict(counts)


def export_csv(table: Table, encoding: str = "utf-8-sig") -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(table.headers)
    writer.writerows(table.rows)
    try:
        return buffer.getvalue().encode(encoding)
    except UnicodeEncodeError as exc:
        raise ValueError("CP932に変換できない文字が含まれます。出力をUTF-8にしてください。") from exc
