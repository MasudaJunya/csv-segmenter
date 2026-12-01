from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from segmenter import export_csv, number, read_csv, segment

st.set_page_config(page_title="CSV Segmenter", page_icon="◈", layout="wide")
st.markdown("""<style>
.block-container {max-width:1120px;padding-top:2.6rem;}
h1 {letter-spacing:-.04em;}
[data-testid="stMetric"] {background:#f1f5f9;border-radius:12px;padding:14px;}
.eyebrow {color:#4f46e5;font-size:12px;font-weight:700;letter-spacing:.16em;}
</style>""", unsafe_allow_html=True)
st.markdown('<div class="eyebrow">DATA TO SEGMENTS</div>', unsafe_allow_html=True)
st.title("CSVに、セグメントを。")
st.write("CSVをドロップして判定ルールを設定。実行すると、セグメント付きCSVをダウンロードできます。")
st.caption("CSVはアプリの実行環境に送信されます。クラウド公開版ではクラウド上で処理します。")
st.caption("上限：20MB・100,000行・300列。アップロードしたCSVをファイルとして保存する機能はありません。")

with st.container(border=True):
    st.subheader("01　CSVを読み込む")
    uploaded = st.file_uploader("CSVをドラッグ＆ドロップ、または選択", type=["csv"])
    input_encoding = st.selectbox("入力文字コード", ["自動判定", "utf-8-sig", "cp932"])
    sample_path = Path(__file__).with_name("sample.csv")
    if sample_path.exists():
        st.download_button("サンプルCSV", sample_path.read_bytes(), "sample.csv", "text/csv")

if uploaded is None:
    st.session_state.pop("result", None)
    st.info("先頭行に列名があるCSVを選択してください。数値が大きい順にA・B・Cを付与します。")
    st.stop()

raw = uploaded.getvalue()
try:
    table = read_csv(raw, input_encoding)
except ValueError as exc:
    st.session_state.pop("result", None)
    st.error(str(exc))
    st.stop()

st.caption(f"{uploaded.name} ｜ {len(table.rows):,}行 × {len(table.headers)}列 ｜ {table.encoding}")
with st.expander("読み込んだデータを確認", expanded=True):
    st.dataframe(pd.DataFrame(table.rows[:100], columns=table.headers), hide_index=True, width="stretch")
    st.caption("プレビューは先頭100行です。処理は全行に適用されます。")

with st.container(border=True):
    st.subheader("02　判定ルールを設定")
    left, right = st.columns(2)
    with left:
        preferred = next((i for i, name in enumerate(table.headers) if name.casefold() in {"スコア", "score"}), 0)
        column = st.selectbox("判定に使う数値列", table.headers, index=preferred)
        lower = st.text_input("Bの下限（以上）", "50")
        upper = st.text_input("Aの下限（以上）", "80")
    with right:
        output_column = st.text_input("追加する列名", "セグメント")
        output_encoding = st.selectbox("出力文字コード", ["UTF-8（Excel向けBOM付き）", "CP932（Windows日本語）"])
        st.info("A：Aの下限以上\n\nB：Bの下限以上、Aの下限未満\n\nC：Bの下限未満\n\n空欄・数値以外：判定不可")
    numeric_count = sum(number(row[table.headers.index(column)]) is not None for row in table.rows)
    st.caption(f"選択列の数値：{numeric_count:,}件 ／ 判定不可：{len(table.rows) - numeric_count:,}件。桁区切りカンマに対応。")
    if numeric_count == 0:
        st.warning("選択列に数値がありません。このまま実行すると全行が「判定不可」になります。")
    encoding = "utf-8-sig" if output_encoding.startswith("UTF") else "cp932"
    signature = (hashlib.sha256(raw).hexdigest(), uploaded.name, input_encoding, column, lower, upper, output_column, encoding)
    if st.session_state.get("result", {}).get("signature") != signature:
        st.session_state.pop("result", None)
    if st.button("セグメントを付与する", type="primary", width="stretch"):
        try:
            with st.spinner("セグメントを付与しています…"):
                result, counts = segment(table, column, lower, upper, output_column)
                payload = export_csv(result, encoding)
                st.session_state.result = {"signature": signature, "table": result, "counts": counts, "csv": payload}
        except ValueError as exc:
            st.error(str(exc))

if "result" in st.session_state:
    result = st.session_state.result
    st.subheader("03　結果をダウンロード")
    st.success(f"{len(table.rows):,}行のセグメント付与が完了しました。")
    for box, (label, count) in zip(st.columns(4), result["counts"].items()):
        box.metric(label, f"{count:,}件")
    st.dataframe(pd.DataFrame(result["table"].rows[:100], columns=result["table"].headers), hide_index=True, width="stretch")
    st.download_button("結果CSVをダウンロード", result["csv"], f"{Path(uploaded.name).stem}_segmented.csv", "text/csv", type="primary", width="stretch")
    st.caption("元のセル値と行順を保持し、指定した列を末尾に追加します。CSVの引用符などの表記は再生成されます。")
