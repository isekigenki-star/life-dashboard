"""
pages/amazon.py
Amazon購入履歴ビジュアライザー（Life Dashboardタブ用）
"""

import io

import streamlit as st

from components.amazon_loader import (
    load_retail_csv,
    load_digital_csv,
    load_sample_data,
    combine_dataframes,
)
from components.amazon_charts import (
    get_summary_stats,
    plot_monthly_spending,
    plot_category_pie,
    plot_top10_spending,
    plot_yearly_comparison,
    plot_subscription,
    plot_yearly_category,
    plot_cumulative,
)


@st.cache_data(show_spinner=False)
def _amz_get_full_df(r_bytes: bytes, d_bytes: bytes):
    r_df = load_retail_csv(io.BytesIO(r_bytes))  if r_bytes  else None
    d_df = load_digital_csv(io.BytesIO(d_bytes)) if d_bytes  else None
    if r_df is None and d_df is None:
        return load_sample_data(), True
    return combine_dataframes(r_df, d_df), False


def show():
    # ── CSS ──────────────────────────────────────────────────────────────
    st.markdown(
        """
        <style>
        .amz-metric-card {
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            border: 1px solid #FF9900;
            border-radius: 12px;
            padding: 20px 24px;
            text-align: center;
        }
        .amz-metric-label {
            font-size: 0.78rem;
            color: #aaa;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            margin-bottom: 6px;
        }
        .amz-metric-value {
            font-size: 1.75rem;
            font-weight: 700;
            color: #FF9900;
            line-height: 1.1;
        }
        .amz-metric-sub {
            font-size: 0.8rem;
            color: #888;
            margin-top: 4px;
        }
        .amz-section-title {
            font-size: 1.1rem;
            font-weight: 600;
            color: #FF9900;
            padding: 6px 0 2px;
            border-bottom: 1px solid #FF990044;
            margin-bottom: 12px;
        }
        .amz-sample-banner {
            background: #1e3a1e;
            border: 1px solid #4CAF50;
            border-radius: 8px;
            padding: 10px 16px;
            color: #81C784;
            font-size: 0.88rem;
            margin-bottom: 16px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # ── サイドバー ────────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown("### 📦 Amazon")
        st.divider()

        retail_file = st.file_uploader(
            "通販 (Order History.csv)",
            type="csv", key="amz_retail",
        )
        if retail_file:
            st.markdown("✅ **アップロード済み**")
        else:
            st.markdown("📂 ファイルを選択してください")

        digital_file = st.file_uploader(
            "デジタル (Digital Content Orders.csv)",
            type="csv", key="amz_digital",
        )
        if digital_file:
            st.markdown("✅ **アップロード済み**")
        else:
            st.markdown("📂 ファイルを選択してください")

        st.divider()
        st.subheader("表示期間の絞り込み")

        r_bytes = retail_file.read()  if retail_file  else b""
        d_bytes = digital_file.read() if digital_file else b""
        full_df, is_sample = _amz_get_full_df(r_bytes, d_bytes)

        if (r_bytes or d_bytes) and is_sample:
            st.warning("CSVの読み込みに失敗しました。列名やファイル形式を確認してください。")

        years = sorted(full_df["year"].unique().tolist()) if not full_df.empty else []
        year_options = ["すべて"] + [str(y) for y in years]
        sel_year_amz = st.selectbox("年", year_options, index=0, key="amz_year")

        month_options = ["すべて"] + [f"{m}月" for m in range(1, 13)]
        sel_month_amz = st.selectbox("月", month_options, index=0, key="amz_month")

    # ── データ準備（フィルタ適用） ──────────────────────────────────────
    df = full_df.copy()
    if sel_year_amz != "すべて":
        df = df[df["year"] == int(sel_year_amz)]
    if sel_month_amz != "すべて":
        df = df[df["month"] == int(sel_month_amz.rstrip("月"))]

    # ── ヘッダー ─────────────────────────────────────────────────────────
    st.title("📦 Amazon 購入履歴ビジュアライザー")

    if is_sample:
        st.markdown(
            '<div class="amz-sample-banner">📋 サンプルデータを表示中です。'
            'サイドバーからCSVをアップロードすると実際のデータが表示されます。</div>',
            unsafe_allow_html=True,
        )

    if df.empty:
        st.warning("表示できるデータがありません。期間フィルタを変更するか、CSVをアップロードしてください。")
        return

    # ── サマリーカード ───────────────────────────────────────────────────
    stats = get_summary_stats(df)

    def _card(col, label: str, value: str, sub: str = ""):
        col.markdown(
            f"""
            <div class="amz-metric-card">
              <div class="amz-metric-label">{label}</div>
              <div class="amz-metric-value">{value}</div>
              {'<div class="amz-metric-sub">' + sub + '</div>' if sub else ''}
            </div>
            """,
            unsafe_allow_html=True,
        )

    c1, c2, c3, c4 = st.columns(4)
    _card(c1, "総購入金額",       f"¥{stats['total_amount']:,.0f}")
    _card(c2, "総購入件数",       f"{stats['total_orders']:,} 件")
    _card(c3, "平均月間支出",     f"¥{stats['avg_monthly']:,.0f}")
    _card(c4, "最多購入カテゴリ", stats["top_category"])

    st.write("")

    # ── 月別支出グラフ ────────────────────────────────────────────────
    st.markdown('<div class="amz-section-title">月別支出</div>', unsafe_allow_html=True)
    st.plotly_chart(plot_monthly_spending(df), use_container_width=True)
    st.divider()

    # ── カテゴリ別 + 年別比較（2列） ─────────────────────────────────
    col_pie, col_year = st.columns(2)
    with col_pie:
        st.markdown('<div class="amz-section-title">カテゴリ別支出</div>', unsafe_allow_html=True)
        st.plotly_chart(plot_category_pie(df), use_container_width=True)

    with col_year:
        st.markdown('<div class="amz-section-title">年別支出比較</div>', unsafe_allow_html=True)
        st.plotly_chart(plot_yearly_comparison(df), use_container_width=True)

    st.divider()

    # ── 支出ランキング TOP10 ──────────────────────────────────────────
    st.markdown('<div class="amz-section-title">支出ランキング TOP10</div>', unsafe_allow_html=True)

    top10_df = (
        df.groupby("title")["amount"]
        .sum()
        .nlargest(10)
        .reset_index()
        .rename(columns={"title": "商品名", "amount": "合計金額 (円)"})
    )
    top10_df["合計金額 (円)"] = top10_df["合計金額 (円)"].map(lambda x: f"¥{x:,.0f}")
    top10_df.index = range(1, len(top10_df) + 1)
    st.dataframe(top10_df, use_container_width=True, height=360)

    chart_height = max(400, len(top10_df) * 45)
    st.plotly_chart(
        plot_top10_spending(df).update_layout(height=chart_height),
        use_container_width=True,
    )
    st.divider()

    # ── サブスク費用の推移 ────────────────────────────────────────────
    st.markdown("---")
    st.subheader("📦 サブスク費用の推移")
    st.plotly_chart(plot_subscription(df), use_container_width=True)

    # ── 年別カテゴリ別積み上げ ────────────────────────────────────────
    st.markdown("---")
    st.subheader("📅 年別・カテゴリ別支出")
    st.plotly_chart(plot_yearly_category(df), use_container_width=True)

    # ── 累積支出 ─────────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("📈 累積支出グラフ")
    st.plotly_chart(plot_cumulative(df), use_container_width=True)

    st.divider()

    # ── 生データテーブル ──────────────────────────────────────────────
    st.markdown('<div class="amz-section-title">生データ</div>', unsafe_allow_html=True)

    f1, f2, f3 = st.columns(3)
    with f1:
        cat_options = ["すべて"] + sorted(df["category"].unique().tolist())
        sel_cat = st.selectbox("カテゴリ", cat_options, key="amz_tbl_cat")
    with f2:
        type_options = {"すべて": None, "通販": "通販", "デジタル": "デジタル"}
        sel_type_label = st.selectbox("種別", list(type_options.keys()), key="amz_tbl_type")
    with f3:
        month_tbl_opts = ["すべて"] + [f"{m}月" for m in range(1, 13)]
        sel_month_tbl = st.selectbox("月", month_tbl_opts, key="amz_tbl_month")

    tbl_df = df.copy()
    if sel_cat != "すべて":
        tbl_df = tbl_df[tbl_df["category"] == sel_cat]
    if type_options[sel_type_label] is not None:
        tbl_df = tbl_df[tbl_df["type"] == type_options[sel_type_label]]
    if sel_month_tbl != "すべて":
        tbl_df = tbl_df[tbl_df["month"] == int(sel_month_tbl.rstrip("月"))]

    display_df = tbl_df[[
        "order_date", "order_id", "title", "category", "amount", "type"
    ]].rename(columns={
        "order_date": "注文日",
        "order_id":   "注文ID",
        "title":      "商品名",
        "category":   "カテゴリ",
        "amount":     "金額 (円)",
        "type":       "種別",
    })
    display_df["注文日"] = display_df["注文日"].dt.strftime("%Y-%m-%d")

    st.dataframe(display_df, use_container_width=True, height=400)

    csv_bytes = display_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="⬇️ CSVダウンロード",
        data=csv_bytes,
        file_name="amazon_filtered.csv",
        mime="text/csv",
        key="amz_download",
    )
