"""CSV parsing and segmentation without implicit conversion of source cells."""
from __future__ import annotations

import csv
import io
from collections import Counter
from dataclasses import dataclass
import random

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


def assign_mock_clusters(table: Table) -> tuple[Table, dict[str, int]]:
    """Assign placeholder labels; replace this function with model inference later.

    No fitting or prediction is performed. A fresh, seeded generator makes the
    same row order reproducible and avoids sharing random state across sessions.
    """
    output_column = "クラスター"
    suffix = 2
    while output_column in table.headers:
        output_column = f"クラスター_{suffix}"
        suffix += 1
    labels = ("クラスター1", "クラスター2", "クラスター3")
    rng = random.Random(42)
    counts = Counter({label: 0 for label in labels})
    rows = []
    for row in table.rows:
        label = rng.choice(labels)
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
