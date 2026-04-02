"""
app.py — Life Dashboard
PayPay / Amazon / YouTube 視覚化ダッシュボード
`python -m streamlit run app.py` で起動。
"""

import streamlit as st

from pages.paypay   import show as show_paypay
from pages.amazon   import show as show_amazon
from pages.youtube  import show as show_youtube

# ---------------------------------------------------------------------------
# ページ設定
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Life Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# グローバル CSS（ダークモード共通 背景 #0e1117）
# ---------------------------------------------------------------------------

st.markdown(
    """
    <style>
    html, body, [data-testid="stAppViewContainer"] {
        background-color: #0e1117;
        color: #fafafa;
    }
    [data-testid="stSidebar"] {
        background-color: #141922;
    }
    [data-testid="stSidebar"] * { color: #fafafa !important; }
    [data-testid="stDataFrame"] { border-radius: 8px; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# タブ切り替え UI
# ---------------------------------------------------------------------------

tab1, tab2, tab3 = st.tabs(["💴 PayPay", "📦 Amazon", "▶ YouTube"])

with tab1:
    show_paypay()

with tab2:
    show_amazon()

with tab3:
    show_youtube()
