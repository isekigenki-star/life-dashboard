"""
pages/paypay.py
PayPay利用履歴ビジュアライザー（Life Dashboardタブ用）
"""

import calendar

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from components.paypay_loader import (
    CATEGORY_RULES,
    EXPENSE_TYPES,
    detect_and_load_csv,
    normalize_df,
    load_sample,
)

_EXPENSE_TYPES_ALL = {"支払い", "送った金額", "投資"}
_INCOME_TYPES_ALL  = {"チャージ", "受け取った金額", "ポイント、残高の獲得"}


def show():
    # ── CSS ──────────────────────────────────────────────────────────────
    st.markdown("""
    <style>
    .pp-metric-card {
        background: linear-gradient(135deg, #1e2130 0%, #262b3d 100%);
        border: 1px solid #3d4460;
        border-radius: 12px;
        padding: 20px 24px;
        margin: 4px 0;
    }
    .pp-metric-card .pp-label {
        font-size: 0.78rem;
        color: #8b92a8;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        margin-bottom: 6px;
    }
    .pp-metric-card .pp-value {
        font-size: 1.6rem;
        font-weight: 700;
        color: #e8eaf6;
        line-height: 1.2;
    }
    .pp-metric-card .pp-sub {
        font-size: 0.82rem;
        color: #6fc2b4;
        margin-top: 4px;
    }
    .pp-section-title {
        font-size: 1.05rem;
        font-weight: 600;
        color: #c5cae9;
        border-left: 4px solid #5c6bc0;
        padding-left: 10px;
        margin: 24px 0 12px 0;
    }
    </style>
    """, unsafe_allow_html=True)

    # ── サイドバー ────────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown("### 💴 PayPay")
        st.divider()

        uploaded_files = st.file_uploader(
            "CSVファイルをアップロード",
            type=["csv"],
            accept_multiple_files=True,
            key="pp_csv",
            help="PayPayアプリからエクスポートしたCSVをアップロードしてください（複数可）",
        )
        st.markdown("---")
        st.markdown("#### 表示期間フィルター")

    # ── データ読み込み ────────────────────────────────────────────────────
    using_sample = False

    if not uploaded_files:
        df_all = load_sample()
        if df_all is None:
            st.error("サンプルデータの読み込みに失敗しました。")
            return
        using_sample = True
    else:
        frames = []
        errors = []
        for uf in uploaded_files:
            try:
                raw = uf.read()
                df_part = detect_and_load_csv(raw)
                df_part = normalize_df(df_part)
                frames.append(df_part)
            except Exception as e:
                errors.append(f"**{uf.name}**: {e}")
        if errors:
            for err in errors:
                st.sidebar.error(err)
        if not frames:
            st.sidebar.warning("有効なCSVが読み込めなかったため、サンプルデータを表示します。")
            df_all = load_sample()
            if df_all is None:
                st.error("サンプルデータの読み込みに失敗しました。")
                return
            using_sample = True
        else:
            df_all = pd.concat(frames, ignore_index=True)
            df_all = df_all.drop_duplicates(subset=["取引日", "出金金額（円）", "取引先"])

    # 支出のみ絞り込み
    df_payments = df_all[
        df_all["取引内容"].isin(EXPENSE_TYPES) & (df_all["出金金額（円）"] > 0)
    ].copy()
    df_payments["支出(円)"] = df_payments["出金金額（円）"]

    # ── 月選択フィルター（サイドバー続き） ─────────────────────────────
    all_months = sorted(df_payments["年月"].unique())

    with st.sidebar:
        selected_months = st.multiselect(
            "月を選択（未選択 = 全期間）",
            options=all_months,
            default=[],
            placeholder="月を選んでください",
            key="pp_months",
        )
        st.markdown("---")
        if using_sample:
            st.info("サンプルデータを表示中\n\nCSVをアップロードすると実際のデータで表示されます。", icon="📄")
        else:
            st.success(f"{len(uploaded_files)} ファイル読み込み済み\n\n合計 {len(df_all):,} 件", icon="✅")

    if selected_months:
        df_filtered     = df_payments[df_payments["年月"].isin(selected_months)].copy()
        df_all_filtered = df_all[df_all["年月"].isin(selected_months)].copy()
    else:
        df_filtered     = df_payments.copy()
        df_all_filtered = df_all.copy()

    # ── ページタイトル ────────────────────────────────────────────────
    st.markdown("# 💴 PayPay 利用履歴ビジュアライザー")
    if using_sample:
        st.caption("※ サンプルデータを表示しています。左サイドバーからCSVをアップロードしてください。")
    st.markdown("---")

    # ── 1. サマリーカード ──────────────────────────────────────────────
    total_expense = df_filtered["支出(円)"].sum()
    months_in_range = df_filtered["年月"].nunique() or 1
    avg_monthly = total_expense / months_in_range
    top_merchant = (
        df_filtered.groupby("取引先")["支出(円)"].sum().idxmax()
        if not df_filtered.empty and df_filtered["取引先"].any()
        else "—"
    )
    top_merchant_amount = (
        df_filtered.groupby("取引先")["支出(円)"].sum().max()
        if not df_filtered.empty and df_filtered["取引先"].any()
        else 0
    )
    txn_count = len(df_filtered)

    col1, col2, col3, col4 = st.columns(4)
    cards = [
        (col1, "期間合計支出", f"¥{total_expense:,.0f}", f"{txn_count:,} 件の取引"),
        (col2, "平均月間支出", f"¥{avg_monthly:,.0f}", f"{months_in_range} ヶ月分"),
        (col3, "最多利用店舗", top_merchant[:18] + ("…" if len(top_merchant) > 18 else ""), f"¥{top_merchant_amount:,.0f}"),
        (col4, "取引件数", f"{txn_count:,} 件", f"{months_in_range} ヶ月間"),
    ]
    for col, label, value, sub in cards:
        with col:
            st.markdown(f"""
            <div class="pp-metric-card">
                <div class="pp-label">{label}</div>
                <div class="pp-value">{value}</div>
                <div class="pp-sub">{sub}</div>
            </div>
            """, unsafe_allow_html=True)

    # ── 2. 月別支出棒グラフ ────────────────────────────────────────────
    st.markdown('<div class="pp-section-title">月別支出</div>', unsafe_allow_html=True)

    monthly = (
        df_filtered.groupby("年月")["支出(円)"]
        .sum()
        .reset_index()
        .sort_values("年月")
    )
    monthly.columns = ["年月", "支出(円)"]
    monthly["年月"] = monthly["年月"].astype(str)

    fig_bar = px.bar(
        monthly, x="年月", y="支出(円)",
        text_auto=True,
        color="支出(円)",
        color_continuous_scale="Blues",
        labels={"年月": "年月", "支出(円)": "支出 (円)"},
    )
    fig_bar.update_traces(
        texttemplate="¥%{y:,.0f}",
        textposition="outside",
        marker_line_width=0,
    )
    fig_bar.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color="#c5cae9",
        coloraxis_showscale=False,
        yaxis=dict(showgrid=True, gridcolor="#2d3250", gridwidth=1),
        xaxis=dict(showgrid=False, type="category"),
        margin=dict(t=20, b=10),
        height=340,
    )
    st.plotly_chart(fig_bar, use_container_width=True, config={"displayModeBar": False})

    # ── 2b. 月別 収支バランスグラフ ────────────────────────────────────
    st.divider()
    st.markdown('<div class="pp-section-title">📊 月別 収支バランス</div>', unsafe_allow_html=True)

    _monthly_exp = (
        df_all_filtered[df_all_filtered["取引内容"].isin(_EXPENSE_TYPES_ALL)]
        .groupby("年月")["出金金額（円）"].sum()
    )
    if "入金金額（円）" in df_all_filtered.columns:
        _monthly_inc = (
            df_all_filtered[df_all_filtered["取引内容"].isin(_INCOME_TYPES_ALL)]
            .groupby("年月")["入金金額（円）"].sum()
        )
    else:
        _monthly_inc = pd.Series(dtype=int)

    _balance_months = sorted(set(_monthly_exp.index) | set(_monthly_inc.index))
    balance_df = pd.DataFrame({"年月": _balance_months})
    balance_df["支出"] = balance_df["年月"].map(_monthly_exp).fillna(0).astype(int)
    balance_df["入金"] = balance_df["年月"].map(_monthly_inc).fillna(0).astype(int)
    balance_df["収支差"] = balance_df["入金"] - balance_df["支出"]
    balance_df["年月"] = balance_df["年月"].astype(str)

    _diff_colors = ["#43a047" if v >= 0 else "#e53935" for v in balance_df["収支差"]]

    fig_balance = go.Figure()
    fig_balance.add_trace(go.Bar(
        name="支出", x=balance_df["年月"], y=balance_df["支出"],
        marker_color="#5c6bc0",
        text=balance_df["支出"].apply(lambda v: f"¥{v:,}"), textposition="outside",
    ))
    fig_balance.add_trace(go.Bar(
        name="入金", x=balance_df["年月"], y=balance_df["入金"],
        marker_color="#26c6da",
        text=balance_df["入金"].apply(lambda v: f"¥{v:,}"), textposition="outside",
    ))
    fig_balance.add_trace(go.Bar(
        name="収支差", x=balance_df["年月"], y=balance_df["収支差"],
        marker_color=_diff_colors,
        text=balance_df["収支差"].apply(lambda v: f"¥{v:,}"), textposition="outside",
    ))
    fig_balance.update_layout(
        barmode="group",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font_color="#c5cae9",
        xaxis=dict(type="category", showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="#2d3250", gridwidth=1),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(t=40, b=10), height=360,
    )
    st.plotly_chart(fig_balance, use_container_width=True, config={"displayModeBar": False})

    # ── 3. カテゴリ別円グラフ & 4. 支出ランキング ──────────────────────
    col_pie, col_rank = st.columns([1, 1], gap="medium")

    with col_pie:
        st.markdown('<div class="pp-section-title">カテゴリ別支出</div>', unsafe_allow_html=True)
        cat_df = (
            df_filtered.groupby("カテゴリ")
            .agg(支出合計=("支出(円)", "sum"), 件数=("支出(円)", "count"))
            .reset_index()
            .rename(columns={"支出合計": "支出(円)"})
            .sort_values("支出(円)", ascending=False)
        )
        CATEGORY_COLORS = {
            "コンビニ": "#5c6bc0", "スーパー": "#26a69a",
            "ドラッグストア": "#42a5f5", "飲食": "#ef5350",
            "ホームセンター・雑貨": "#ab47bc", "美容・サロン": "#ec407a",
            "交通": "#ffa726", "送金": "#26c6da", "その他": "#78909c",
        }
        fig_pie = px.pie(
            cat_df, names="カテゴリ", values="支出(円)", color="カテゴリ",
            color_discrete_map=CATEGORY_COLORS, hole=0.45, custom_data=["件数"],
        )
        fig_pie.update_traces(
            textposition="outside", textinfo="label+percent",
            hovertemplate=(
                "<b>%{label}</b><br>"
                "合計: ¥%{value:,.0f}<br>"
                "件数: %{customdata[0]} 件<br>"
                "%{percent}<extra></extra>"
            ),
        )
        fig_pie.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", font_color="#c5cae9",
            showlegend=False, margin=dict(t=10, b=10, l=10, r=10), height=340,
        )
        st.plotly_chart(fig_pie, use_container_width=True, config={"displayModeBar": False})

    with col_rank:
        st.markdown('<div class="pp-section-title">支出ランキング TOP10</div>', unsafe_allow_html=True)
        rank_df = (
            df_filtered.groupby("取引先")["支出(円)"]
            .agg(["sum", "count"])
            .reset_index()
            .rename(columns={"sum": "合計支出(円)", "count": "回数"})
            .sort_values("合計支出(円)", ascending=False)
            .head(10)
            .reset_index(drop=True)
        )
        rank_df.index += 1

        rank_total = rank_df["合計支出(円)"].sum()
        rank_count = rank_df["回数"].sum()
        st.markdown(
            f'<div style="font-size:13px;color:#8b92a8;margin-bottom:8px;">'
            f'期間合計：<strong style="color:#e8eaf6;">¥{rank_total:,.0f}</strong>'
            f' &nbsp;/&nbsp; 全<strong style="color:#e8eaf6;">{rank_count}</strong>件</div>',
            unsafe_allow_html=True,
        )

        MEDAL   = {1: "🥇", 2: "🥈", 3: "🥉"}
        ROW_BG  = {1: "#fff8e1", 2: "#f5f5f5", 3: "#f5f5f5"}
        ROW_CLR = {1: "#5d4037", 2: "#424242", 3: "#424242"}

        rows_html = ""
        for i, row in rank_df.iterrows():
            bg    = ROW_BG.get(i, "transparent")
            color = ROW_CLR.get(i, "#e8eaf6")
            rows_html += (
                f'<tr style="background:{bg};color:{color};">'
                f'<td style="text-align:center;padding:6px 4px;font-size:15px;">{MEDAL.get(i, str(i))}</td>'
                f'<td style="padding:6px 4px;font-size:14px;word-break:break-all;">{str(row["取引先"])}</td>'
                f'<td style="text-align:right;padding:6px 8px 6px 4px;font-size:14px;white-space:nowrap;font-weight:600;">¥{int(row["合計支出(円)"]):,}</td>'
                f'<td style="text-align:center;padding:6px 4px;font-size:14px;">{int(row["回数"])}</td>'
                f'</tr>'
            )
        st.markdown(
            f'<table style="width:100%;border-collapse:collapse;">'
            f'<thead><tr style="background:#1e2130;color:#8b92a8;font-size:12px;border-bottom:1px solid #3d4460;">'
            f'<th style="width:14%;text-align:center;padding:6px 4px;">順位</th>'
            f'<th style="width:46%;text-align:left;padding:6px 4px;">取引先</th>'
            f'<th style="width:28%;text-align:right;padding-right:8px;">金額</th>'
            f'<th style="width:12%;text-align:center;padding:6px 4px;">件数</th>'
            f'</tr></thead><tbody>{rows_html}</tbody></table>',
            unsafe_allow_html=True,
        )

    # ── 5. 日別支出カレンダーヒートマップ ──────────────────────────────
    st.markdown('<div class="pp-section-title">日別支出ヒートマップ</div>', unsafe_allow_html=True)

    daily = df_filtered.groupby("日付")["支出(円)"].sum().reset_index()
    daily["日付"] = pd.to_datetime(daily["日付"])
    daily["year_month"] = daily["日付"].dt.to_period("M").astype(str)

    heatmap_months = sorted(daily["year_month"].unique())
    if heatmap_months:
        tabs = st.tabs(heatmap_months[-6:])
        for tab, ym in zip(tabs, heatmap_months[-6:]):
            with tab:
                month_daily = daily[daily["year_month"] == ym].copy()
                if month_daily.empty:
                    st.write("データなし")
                    continue

                year       = month_daily["日付"].iloc[0].year
                month      = month_daily["日付"].iloc[0].month
                _, days_in_month = calendar.monthrange(year, month)
                first_weekday    = calendar.weekday(year, month, 1)

                z_matrix    = [[None]*7 for _ in range(6)]
                text_matrix = [[""] * 7 for _ in range(6)]
                day_map     = {row["日付"].day: row["支出(円)"] for _, row in month_daily.iterrows()}

                for d in range(1, days_in_month + 1):
                    cell = first_weekday + d - 1
                    row_i, col_i = divmod(cell, 7)
                    amount = day_map.get(d, 0)
                    z_matrix[row_i][col_i]    = amount if amount > 0 else 0
                    text_matrix[row_i][col_i] = f"{d}日<br>¥{amount:,.0f}" if amount > 0 else f"{d}日"

                dow_labels  = ["月", "火", "水", "木", "金", "土", "日"]
                week_labels = [f"第{i+1}週" for i in range(6)]

                fig_cal = go.Figure(go.Heatmap(
                    z=z_matrix, x=dow_labels, y=week_labels,
                    text=text_matrix, texttemplate="%{text}",
                    colorscale="Blues", showscale=True,
                    hovertemplate="<b>%{text}</b><extra></extra>",
                    colorbar=dict(
                        title=dict(text="支出(円)", font=dict(color="#c5cae9")),
                        tickfont=dict(color="#c5cae9"),
                    ),
                ))
                fig_cal.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                    font_color="#c5cae9",
                    xaxis=dict(side="top"),
                    yaxis=dict(autorange="reversed"),
                    margin=dict(t=30, b=10),
                    height=300,
                )
                st.plotly_chart(fig_cal, use_container_width=True, config={"displayModeBar": False})

    # ── 送金・受取ランキング ──────────────────────────────────────────
    st.divider()
    st.markdown('<div class="pp-section-title">👥 送金・受取ランキング</div>', unsafe_allow_html=True)

    def _build_transfer_table(df_src, amount_col):
        grp = (
            df_src.groupby("取引先")[amount_col]
            .agg(["sum", "count"])
            .reset_index()
            .rename(columns={"sum": "合計金額", "count": "回数"})
            .sort_values("合計金額", ascending=False)
            .head(10)
            .reset_index(drop=True)
        )
        grp.index += 1
        _MEDAL   = {1: "🥇", 2: "🥈", 3: "🥉"}
        _ROW_BG  = {1: "#fff8e1", 2: "#f5f5f5", 3: "#f5f5f5"}
        _ROW_CLR = {1: "#5d4037", 2: "#424242", 3: "#424242"}
        rows = ""
        for i, row in grp.iterrows():
            bg    = _ROW_BG.get(i, "transparent")
            color = _ROW_CLR.get(i, "#e8eaf6")
            rows += (
                f'<tr style="background:{bg};color:{color};border-bottom:1px solid #2d3250;">'
                f'<td style="text-align:center;padding:6px 4px;font-size:15px;">{_MEDAL.get(i, str(i))}</td>'
                f'<td style="padding:6px 4px;font-size:14px;word-break:break-all;">{row["取引先"]}</td>'
                f'<td style="text-align:right;padding:6px 8px 6px 4px;font-size:14px;white-space:nowrap;font-weight:600;">¥{int(row["合計金額"]):,}</td>'
                f'<td style="text-align:center;padding:6px 4px;font-size:14px;">{int(row["回数"])}</td>'
                f'</tr>'
            )
        return (
            '<table style="width:100%;border-collapse:collapse;">'
            '<thead><tr style="background:#1e2130;color:#8b92a8;font-size:12px;border-bottom:1px solid #3d4460;">'
            '<th style="width:14%;text-align:center;padding:6px 4px;">順位</th>'
            '<th style="width:46%;text-align:left;padding:6px 4px;">相手の名前</th>'
            '<th style="width:28%;text-align:right;padding:6px 8px 6px 4px;">合計金額</th>'
            '<th style="width:12%;text-align:center;padding:6px 4px;">回数</th>'
            f'</tr></thead><tbody>{rows}</tbody></table>'
        )

    _tab_sent, _tab_recv = st.tabs(["💸 送った相手 TOP10", "💰 もらった相手 TOP10"])
    with _tab_sent:
        _sent_df = df_all_filtered[df_all_filtered["取引内容"] == "送った金額"].copy()
        if _sent_df.empty:
            st.info("送金の記録がありません。")
        else:
            _total_sent = int(_sent_df["出金金額（円）"].sum())
            st.markdown(
                f'<div style="font-size:13px;color:#8b92a8;margin-bottom:8px;">合計：<strong style="color:#e8eaf6;">¥{_total_sent:,}</strong></div>',
                unsafe_allow_html=True,
            )
            st.markdown(_build_transfer_table(_sent_df, "出金金額（円）"), unsafe_allow_html=True)

    with _tab_recv:
        _recv_df = df_all_filtered[df_all_filtered["取引内容"] == "受け取った金額"].copy()
        if _recv_df.empty:
            st.info("受取の記録がありません。")
        elif "入金金額（円）" not in _recv_df.columns:
            st.info("入金金額データがありません。")
        else:
            _total_recv = int(_recv_df["入金金額（円）"].sum())
            st.markdown(
                f'<div style="font-size:13px;color:#8b92a8;margin-bottom:8px;">合計：<strong style="color:#e8eaf6;">¥{_total_recv:,}</strong></div>',
                unsafe_allow_html=True,
            )
            st.markdown(_build_transfer_table(_recv_df, "入金金額（円）"), unsafe_allow_html=True)

    # ── 友人別 割り勘収支 ───────────────────────────────────────────────
    st.divider()
    st.markdown('<div class="pp-section-title">🔄 友人別 割り勘収支</div>', unsafe_allow_html=True)

    _sent_grp = (
        df_all_filtered[df_all_filtered["取引内容"] == "送った金額"]
        .groupby("取引先")["出金金額（円）"].sum()
    )
    if "入金金額（円）" in df_all_filtered.columns:
        _recv_grp = (
            df_all_filtered[df_all_filtered["取引内容"] == "受け取った金額"]
            .groupby("取引先")["入金金額（円）"].sum()
        )
    else:
        _recv_grp = pd.Series(dtype=int)

    _common = set(_sent_grp.index) & set(_recv_grp.index)
    if not _common:
        st.info("送金・受取の両方に登場する相手がいません。")
    else:
        warikan_df = pd.DataFrame({"相手": list(_common)})
        warikan_df["送った合計"]  = warikan_df["相手"].map(_sent_grp).fillna(0).astype(int)
        warikan_df["もらった合計"] = warikan_df["相手"].map(_recv_grp).fillna(0).astype(int)
        warikan_df["収支差"]      = warikan_df["もらった合計"] - warikan_df["送った合計"]
        warikan_df = warikan_df.sort_values("収支差", key=abs, ascending=False).reset_index(drop=True)

        _rows_w = ""
        for _, _wr in warikan_df.iterrows():
            _diff = int(_wr["収支差"])
            if _diff > 0:
                _diff_str  = f'✅ +¥{_diff:,}'
                _diff_color = "#2e7d32"
            elif _diff < 0:
                _diff_str  = f'🔴 -¥{abs(_diff):,}'
                _diff_color = "#c62828"
            else:
                _diff_str  = "⚖️ ¥0"
                _diff_color = "#8b92a8"
            _rows_w += (
                f'<tr style="border-bottom:1px solid #2d3250;">'
                f'<td style="padding:7px 6px;font-size:14px;word-break:break-all;color:#e8eaf6;">{_wr["相手"]}</td>'
                f'<td style="text-align:right;padding:7px 8px;font-size:14px;color:#ef9a9a;white-space:nowrap;">¥{int(_wr["送った合計"]):,}</td>'
                f'<td style="text-align:right;padding:7px 8px;font-size:14px;color:#80cbc4;white-space:nowrap;">¥{int(_wr["もらった合計"]):,}</td>'
                f'<td style="text-align:right;padding:7px 8px;font-size:14px;font-weight:600;color:{_diff_color};white-space:nowrap;">{_diff_str}</td>'
                f'</tr>'
            )
        st.markdown(
            '<table style="width:100%;border-collapse:collapse;">'
            '<thead><tr style="background:#1e2130;color:#8b92a8;font-size:12px;border-bottom:1px solid #3d4460;">'
            '<th style="width:30%;text-align:left;padding:6px 6px;">相手</th>'
            '<th style="width:23%;text-align:right;padding:6px 8px;">送った合計</th>'
            '<th style="width:23%;text-align:right;padding:6px 8px;">もらった合計</th>'
            '<th style="width:24%;text-align:right;padding:6px 8px;">収支差</th>'
            f'</tr></thead><tbody>{_rows_w}</tbody></table>',
            unsafe_allow_html=True,
        )

    # ── チャージ分析 ─────────────────────────────────────────────────
    st.divider()
    st.markdown('<div class="pp-section-title">💳 チャージ分析</div>', unsafe_allow_html=True)

    _charge_df = df_all_filtered[df_all_filtered["取引内容"] == "チャージ"].copy()
    if _charge_df.empty:
        st.info("チャージの記録がありません。")
    else:
        _amt_col = "入金金額（円）" if "入金金額（円）" in _charge_df.columns else "出金金額（円）"
        _charge_df["チャージ金額"] = _charge_df[_amt_col]
        _charge_df = _charge_df[_charge_df["チャージ金額"] > 0]

        if not _charge_df.empty:
            def _classify_charge(amt):
                if amt == 1000:   return "1,000円"
                elif amt == 3000: return "3,000円"
                elif amt == 5000: return "5,000円"
                elif amt == 10000: return "10,000円"
                else:             return "その他"

            _charge_df["チャージ区分"] = _charge_df["チャージ金額"].apply(_classify_charge)
            _cpie_df = (
                _charge_df.groupby("チャージ区分")["チャージ金額"]
                .agg(["sum", "count"])
                .reset_index()
                .rename(columns={"sum": "合計金額", "count": "回数"})
            )

            _col_cpie, _col_cbar = st.columns([1, 1])
            with _col_cpie:
                st.markdown("**① チャージ金額の内訳**")
                fig_cpie = px.pie(
                    _cpie_df, names="チャージ区分", values="回数", hole=0.4,
                    color_discrete_sequence=["#26a69a", "#42a5f5", "#5c6bc0", "#ffa726", "#78909c"],
                )
                fig_cpie.update_traces(
                    textinfo="label+percent",
                    hovertemplate="<b>%{label}</b><br>回数: %{value}回<br>%{percent}<extra></extra>",
                )
                fig_cpie.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)", font_color="#c5cae9",
                    showlegend=False, margin=dict(t=10, b=10, l=10, r=10), height=280,
                )
                st.plotly_chart(fig_cpie, use_container_width=True, config={"displayModeBar": False})

            with _col_cbar:
                st.markdown("**② 月別チャージ回数・合計金額**")
                _monthly_charge = (
                    _charge_df.groupby("年月")
                    .agg(合計金額=("チャージ金額", "sum"), 回数=("チャージ金額", "count"))
                    .reset_index()
                    .sort_values("年月")
                )
                _monthly_charge["年月"] = _monthly_charge["年月"].astype(str)

                fig_cbar_ch = go.Figure()
                fig_cbar_ch.add_trace(go.Bar(
                    name="合計金額", x=_monthly_charge["年月"], y=_monthly_charge["合計金額"],
                    marker_color="#26a69a",
                    text=_monthly_charge["合計金額"].apply(lambda v: f"¥{v:,}"),
                    textposition="outside", yaxis="y",
                ))
                fig_cbar_ch.add_trace(go.Scatter(
                    name="回数", x=_monthly_charge["年月"], y=_monthly_charge["回数"],
                    mode="lines+markers+text",
                    marker=dict(color="#ffa726", size=8),
                    line=dict(color="#ffa726"),
                    text=_monthly_charge["回数"].apply(str),
                    textposition="top center", yaxis="y2",
                ))
                fig_cbar_ch.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                    font_color="#c5cae9",
                    xaxis=dict(type="category", showgrid=False),
                    yaxis=dict(showgrid=True, gridcolor="#2d3250"),
                    yaxis2=dict(overlaying="y", side="right", showgrid=False),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                    margin=dict(t=40, b=10), height=280,
                )
                st.plotly_chart(fig_cbar_ch, use_container_width=True, config={"displayModeBar": False})

    # ── 6. 生データテーブル ──────────────────────────────────────────
    st.markdown('<div class="pp-section-title">全取引データ</div>', unsafe_allow_html=True)

    filter_col1, filter_col2, _ = st.columns([1, 1, 2])
    with filter_col1:
        month_filter = st.selectbox("月で絞り込み", ["すべて"] + all_months, key="pp_tbl_month")
    with filter_col2:
        cat_filter = st.selectbox(
            "カテゴリで絞り込み",
            ["すべて"] + list(CATEGORY_RULES.keys()) + ["その他"],
            key="pp_tbl_cat",
        )

    display_df = df_payments.copy()
    if month_filter != "すべて":
        display_df = display_df[display_df["年月"] == month_filter]
    if cat_filter != "すべて":
        display_df = display_df[display_df["カテゴリ"] == cat_filter]

    show_cols = ["取引日", "取引内容", "支出(円)", "取引先", "カテゴリ", "メモ"]
    show_cols = [c for c in show_cols if c in display_df.columns]
    display_df_show = display_df[show_cols].sort_values("取引日", ascending=False).reset_index(drop=True)
    display_df_show["取引日"] = display_df_show["取引日"].dt.strftime("%Y-%m-%d %H:%M")

    st.dataframe(
        display_df_show,
        use_container_width=True,
        height=360,
        column_config={
            "支出(円)": st.column_config.NumberColumn(format="¥%d"),
        },
    )

    csv_data = display_df_show.to_csv(index=False, encoding="utf-8-sig")
    st.download_button(
        label="CSVダウンロード",
        data=csv_data,
        file_name="paypay_filtered.csv",
        mime="text/csv",
        key="pp_download",
    )
