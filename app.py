from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from segmenter import assign_mock_clusters, export_csv, read_csv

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
    sample_path = Path(__file__).with_name("sample.csv")
    if sample_path.exists():
        st.download_button("アンケートのサンプルCSV", sample_path.read_bytes(), "sample.csv", "text/csv")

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
