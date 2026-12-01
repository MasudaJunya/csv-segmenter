"""Standalone survey clustering mock for Streamlit and Windows packaging."""
from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd
import streamlit as st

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


SAMPLE_CSV = '回答者ID,Q1_総合満足度,Q2_使いやすさ,Q3_品質,Q4_価格納得度,Q5_継続意向\n0001,5,4,5,3,5\n0002,4,4,4,4,4\n0003,2,3,2,4,2\n0004,3,3,3,3,3\n0005,1,2,2,1,1\n0006,5,5,4,4,5\n0007,4,3,4,2,4\n0008,2,2,3,3,2\n0009,3,4,3,5,3\n0010,5,4,5,5,4\n0011,1,1,2,2,1\n0012,4,5,4,3,5\n'


def main() -> None:
    st.set_page_config(page_title="アンケート クラスター付与", page_icon="◈", layout="wide")
    st.markdown("""<style>
    .block-container {max-width:1120px;padding-top:2.6rem;}
    h1 {letter-spacing:-.04em;}
    [data-testid="stMetric"] {background:#f1f5f9;border-radius:12px;padding:14px;}
    .eyebrow {color:#4f46e5;font-size:12px;font-weight:700;letter-spacing:.16em;}
    </style>""", unsafe_allow_html=True)
    st.markdown('<div class="eyebrow">SURVEY CLUSTERING · MOCK</div>', unsafe_allow_html=True)
    st.title("アンケートに、クラスターを。")
    st.write("5点尺度のアンケート回答CSVを読み込み、実行してください。クラスター付きCSVを出力します。")
    st.info("モック版：各回答に「クラスター1〜3」を仮に割り当てます。実際の分析・モデルによる判定は行いません。")
    st.caption("クラウド公開版では、アップロードしたCSVをクラウド上で処理します。上限：20MB・100,000行・300列。")

    with st.container(border=True):
        st.subheader("01　アンケートCSVを読み込む")
        uploaded = st.file_uploader("CSVをドラッグ＆ドロップ、または選択", type=["csv"])
        st.caption("1行目に列名、2行目以降に回答者ごとのデータを入れてください。日本語CSV（UTF-8／CP932）に対応しています。")
        st.download_button("アンケートのサンプルCSV", SAMPLE_CSV.encode("utf-8-sig"), "sample.csv", "text/csv")

    if uploaded is None:
        st.session_state.pop("result", None)
        st.stop()

    raw = uploaded.getvalue()
    try:
        table = read_csv(raw)
    except ValueError as exc:
        st.session_state.pop("result", None)
        st.error(str(exc))
        st.stop()

    signature = (hashlib.sha256(raw).hexdigest(), uploaded.name)
    if st.session_state.get("result", {}).get("signature") != signature:
        st.session_state.pop("result", None)

    st.caption(f"{uploaded.name} ｜ {len(table.rows):,}件の回答 ｜ {len(table.headers)}列")
    with st.expander("読み込んだデータを確認"):
        st.dataframe(pd.DataFrame(table.rows[:100], columns=table.headers), hide_index=True, width="stretch")
        st.caption("先頭100行を表示しています。処理はすべての回答に適用されます。")

    st.subheader("02　クラスターを付与する")
    if st.button("実行", type="primary", width="stretch"):
        with st.spinner("クラスターを付与しています…"):
            result, counts = assign_mock_clusters(table)
            st.session_state.result = {
                "signature": signature, "table": result,
                "counts": counts, "csv": export_csv(result),
            }

    if "result" in st.session_state:
        result = st.session_state.result
        st.subheader("03　結果をダウンロード")
        st.success(f"{len(table.rows):,}件の回答にクラスターを付与しました。")
        for box, (label, count) in zip(st.columns(3), result["counts"].items()):
            box.metric(label, f"{count:,}件")
        st.download_button("クラスター付きCSVをダウンロード", result["csv"], f"{Path(uploaded.name).stem}_clustered.csv", "text/csv", type="primary", width="stretch")
        with st.expander("結果を確認"):
            st.dataframe(pd.DataFrame(result["table"].rows[:100], columns=result["table"].headers), hide_index=True, width="stretch")
            st.caption("先頭100行を表示しています。ダウンロードCSVには全件が含まれます。")
        st.caption(f"元の回答データと行順を保持し、末尾に「{result['table'].headers[-1]}」列を追加しました。出力はExcel向けのBOM付きUTF-8です。")


if __name__ == "__main__":
    main()
