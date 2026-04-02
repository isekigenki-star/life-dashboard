"""
pages/youtube.py
YouTube視聴履歴ビジュアライザー（Life Dashboardタブ用）
"""

import hashlib
import io

import pandas as pd
import streamlit as st

from components.youtube_loader import (
    parse_watch_history,
    parse_search_history,
    load_yt_sample_data,
)
from components.youtube_charts import (
    yt_get_summary_stats,
    yt_plot_monthly_views,
    yt_plot_hourly_pattern,
    yt_plot_weekday_pattern,
    yt_plot_top_channels,
    yt_plot_top_keywords,
    yt_plot_genre_pie,
    yt_plot_channel_trend,
    yt_plot_estimated_watch_time,
    yt_analyze_search_to_watch,
)


@st.cache_data(show_spinner=False)
def _yt_load_data(watch_hash: str, search_hash: str, watch_bytes: bytes, search_bytes: bytes):
    if not watch_bytes and not search_bytes:
        watch_df, search_df = load_yt_sample_data()
        return watch_df, search_df, True

    watch_df  = parse_watch_history(io.BytesIO(watch_bytes))  if watch_bytes  else _empty_watch_df()
    search_df = parse_search_history(io.BytesIO(search_bytes)) if search_bytes else _empty_search_df()
    return watch_df, search_df, False


def _empty_watch_df():
    return pd.DataFrame(
        columns=["datetime", "title", "channel", "video_url",
                 "year", "month", "year_month", "hour", "weekday"]
    )


def _empty_search_df():
    return pd.DataFrame(
        columns=["datetime", "keyword", "year", "month", "year_month", "hour"]
    )


def show():
    # ── CSS ──────────────────────────────────────────────────────────────
    st.markdown(
        """
        <style>
        .yt-metric-card {
            background: linear-gradient(135deg, #1a0505 0%, #1e1010 100%);
            border: 1px solid #FF0000;
            border-radius: 12px;
            padding: 20px 24px;
            text-align: center;
        }
        .yt-metric-label {
            font-size: 0.78rem;
            color: #aaa;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            margin-bottom: 6px;
        }
        .yt-metric-value {
            font-size: 1.75rem;
            font-weight: 700;
            color: #FF0000;
            line-height: 1.1;
        }
        .yt-metric-sub {
            font-size: 0.8rem;
            color: #888;
            margin-top: 4px;
        }
        .yt-section-title {
            font-size: 1.1rem;
            font-weight: 600;
            color: #FF0000;
            padding: 6px 0 2px;
            border-bottom: 1px solid #FF000044;
            margin-bottom: 12px;
        }
        .yt-sample-banner {
            background: #1a1a2e;
            border: 1px solid #FF000066;
            border-radius: 8px;
            padding: 10px 16px;
            color: #FF6666;
            font-size: 0.88rem;
            margin-bottom: 16px;
        }
        .yt-hour-comment {
            background: rgba(255,0,0,0.08);
            border-left: 3px solid #FF0000;
            border-radius: 4px;
            padding: 8px 14px;
            color: #fafafa;
            font-size: 0.95rem;
            margin-top: 8px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # ── サイドバー ────────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown("### ▶ YouTube")
        st.divider()

        watch_file = st.file_uploader(
            "再生履歴 (watch-history.html)",
            type=["html", "htm"],
            key="yt_watch",
        )
        if watch_file:
            st.markdown("✅ **再生履歴アップロード済み**")

        search_file = st.file_uploader(
            "検索履歴 (検索履歴.html)",
            type=["html", "htm"],
            key="yt_search",
        )
        if search_file:
            st.markdown("✅ **検索履歴アップロード済み**")

        watch_bytes  = watch_file.read()  if watch_file  else b""
        search_bytes = search_file.read() if search_file else b""

        watch_hash  = hashlib.md5(watch_bytes).hexdigest()  if watch_bytes  else ""
        search_hash = hashlib.md5(search_bytes).hexdigest() if search_bytes else ""

        if watch_bytes or search_bytes:
            with st.spinner("履歴を解析中..."):
                watch_df, search_df, is_sample = _yt_load_data(watch_hash, search_hash, watch_bytes, search_bytes)
            if not watch_df.empty:
                st.success(f"{len(watch_df):,} 件の視聴履歴")
            if not search_df.empty:
                st.success(f"{len(search_df):,} 件の検索履歴")
        else:
            watch_df, search_df, is_sample = _yt_load_data(watch_hash, search_hash, watch_bytes, search_bytes)

        if (watch_bytes or search_bytes) and watch_df.empty and search_df.empty:
            st.error("HTMLの読み込みに失敗しました。")

        st.divider()
        st.subheader("表示期間の絞り込み")

        if not watch_df.empty:
            all_years = sorted(watch_df["year"].unique().tolist())
        else:
            all_years = []

        year_options  = ["すべて"] + [str(y) for y in all_years]
        sel_year_yt   = st.selectbox("年", year_options, index=0, key="yt_year")
        month_options = ["すべて"] + [f"{m}月" for m in range(1, 13)]
        sel_month_yt  = st.selectbox("月", month_options, index=0, key="yt_month")

    # ── フィルタ適用 ────────────────────────────────────────────────────
    def _apply_filter(df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            return df
        if sel_year_yt != "すべて":
            df = df[df["year"] == int(sel_year_yt)]
        if sel_month_yt != "すべて":
            df = df[df["month"] == int(sel_month_yt.rstrip("月"))]
        return df

    watch_filtered  = _apply_filter(watch_df.copy())
    search_filtered = _apply_filter(search_df.copy())

    # ── ヘッダー ─────────────────────────────────────────────────────────
    st.title("▶ YouTube 視聴履歴ビジュアライザー")

    if is_sample:
        st.markdown(
            '<div class="yt-sample-banner">📋 サンプルデータを表示中です。'
            'サイドバーからHTMLファイルをアップロードすると実際のデータが表示されます。</div>',
            unsafe_allow_html=True,
        )

    if watch_filtered.empty and search_filtered.empty:
        st.warning("表示できるデータがありません。期間フィルタを変更するか、HTMLをアップロードしてください。")
        return

    # ── サマリーカード ───────────────────────────────────────────────────
    stats = yt_get_summary_stats(watch_filtered, search_filtered)

    def _card(col, label: str, value: str, sub: str = ""):
        col.markdown(
            f"""
            <div class="yt-metric-card">
              <div class="yt-metric-label">{label}</div>
              <div class="yt-metric-value">{value}</div>
              {'<div class="yt-metric-sub">' + sub + '</div>' if sub else ''}
            </div>
            """,
            unsafe_allow_html=True,
        )

    c1, c2, c3, c4 = st.columns(4)
    _card(c1, "総視聴動画数",       f"{stats['total_views']:,} 本")
    _card(c2, "総検索回数",         f"{stats['total_searches']:,} 回")
    _card(c3, "最多視聴チャンネル", stats["top_channel"])
    _card(c4, "データ期間",         stats["date_min"], f"〜 {stats['date_max']}")

    st.write("")
    c5, c6, _ = st.columns([1, 1, 2])
    _card(c5, "最も視聴した日",  stats["max_watch_day"])
    _card(c6, "平均視聴時間/日", f"{stats['avg_daily_hours']} 時間")
    st.write("")

    # ── 月別視聴数 ────────────────────────────────────────────────────
    if not watch_filtered.empty:
        st.markdown('<div class="yt-section-title">📅 月別視聴数</div>', unsafe_allow_html=True)
        st.plotly_chart(yt_plot_monthly_views(watch_filtered), use_container_width=True)
        st.divider()

    # ── 視聴ジャンル分類 ─────────────────────────────────────────────
    if not watch_filtered.empty:
        st.markdown('<div class="yt-section-title">🎬 視聴ジャンル分類</div>', unsafe_allow_html=True)
        st.plotly_chart(yt_plot_genre_pie(watch_filtered), use_container_width=True)
        st.divider()

    # ── 時間帯別 ＋ 曜日別 ──────────────────────────────────────────
    if not watch_filtered.empty:
        col_hour, col_wday = st.columns(2)

        with col_hour:
            st.markdown('<div class="yt-section-title">🕐 時間帯別視聴パターン</div>', unsafe_allow_html=True)
            hour_fig, hour_comment = yt_plot_hourly_pattern(watch_filtered)
            st.plotly_chart(hour_fig, use_container_width=True)
            if hour_comment:
                st.markdown(
                    f'<div class="yt-hour-comment">{hour_comment}</div>',
                    unsafe_allow_html=True,
                )

        with col_wday:
            st.markdown('<div class="yt-section-title">📆 曜日別視聴パターン</div>', unsafe_allow_html=True)
            st.plotly_chart(yt_plot_weekday_pattern(watch_filtered), use_container_width=True)

        st.divider()

    # ── よく見るチャンネル TOP10 ─────────────────────────────────────
    if not watch_filtered.empty:
        st.markdown('<div class="yt-section-title">📺 よく見るチャンネル TOP10</div>', unsafe_allow_html=True)
        st.plotly_chart(yt_plot_top_channels(watch_filtered, n=10), use_container_width=True)
        st.divider()

    # ── チャンネル変遷 ───────────────────────────────────────────────
    if not watch_filtered.empty:
        st.markdown('<div class="yt-section-title">📈 お気に入りチャンネルの変遷</div>', unsafe_allow_html=True)
        st.plotly_chart(yt_plot_channel_trend(watch_filtered, n=5), use_container_width=True)
        st.divider()

    # ── 推定視聴時間 ─────────────────────────────────────────────────
    if not watch_filtered.empty:
        st.markdown('<div class="yt-section-title">⏱ 推定視聴時間</div>', unsafe_allow_html=True)
        st.plotly_chart(yt_plot_estimated_watch_time(watch_filtered), use_container_width=True)
        st.divider()

    # ── 検索→視聴の導線分析 ──────────────────────────────────────────
    if not watch_filtered.empty and not search_filtered.empty:
        st.markdown('<div class="yt-section-title">🔗 検索→視聴の導線分析</div>', unsafe_allow_html=True)
        st.caption("検索から30分以内に視聴した動画のペア（上位20件）")

        funnel_df = yt_analyze_search_to_watch(watch_filtered, search_filtered)
        if funnel_df.empty:
            st.info("検索と視聴の対応ペアが見つかりませんでした。")
        else:
            funnel_df.index = range(1, len(funnel_df) + 1)
            st.dataframe(funnel_df, use_container_width=True, height=400)
        st.divider()

    # ── よく検索するキーワード TOP20 ──────────────────────────────────
    if not search_filtered.empty:
        st.markdown('<div class="yt-section-title">🔍 よく検索するキーワード TOP20</div>', unsafe_allow_html=True)

        col_kw_tbl, col_kw_chart = st.columns([1, 2])

        with col_kw_tbl:
            top_kw = (
                search_filtered.groupby("keyword")
                .size()
                .nlargest(20)
                .reset_index(name="検索回数")
                .rename(columns={"keyword": "キーワード"})
            )
            top_kw.index = range(1, len(top_kw) + 1)
            st.dataframe(top_kw, use_container_width=True, height=500)

        with col_kw_chart:
            st.plotly_chart(yt_plot_top_keywords(search_filtered, n=20), use_container_width=True)

        st.divider()

    # ── 生データテーブル ──────────────────────────────────────────────
    if not watch_filtered.empty:
        st.markdown('<div class="yt-section-title">🗂 生データ（再生履歴）</div>', unsafe_allow_html=True)

        f1, f2 = st.columns(2)
        with f1:
            month_tbl_opts = ["すべて"] + [f"{m}月" for m in range(1, 13)]
            sel_month_tbl  = st.selectbox("月で絞り込み", month_tbl_opts, key="yt_tbl_month")
        with f2:
            ch_options = ["すべて"] + sorted(watch_filtered["channel"].unique().tolist())
            sel_ch     = st.selectbox("チャンネルで絞り込み", ch_options, key="yt_tbl_ch")

        tbl_df = watch_filtered.copy()
        if sel_month_tbl != "すべて":
            tbl_df = tbl_df[tbl_df["month"] == int(sel_month_tbl.rstrip("月"))]
        if sel_ch != "すべて":
            tbl_df = tbl_df[tbl_df["channel"] == sel_ch]

        display_df = tbl_df[["datetime", "title", "channel"]].rename(columns={
            "datetime": "日時",
            "title":    "動画タイトル",
            "channel":  "チャンネル名",
        })
        display_df["日時"] = display_df["日時"].dt.strftime("%Y-%m-%d %H:%M:%S")

        st.dataframe(display_df, use_container_width=True, height=400)

        csv_bytes = display_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="⬇️ CSVダウンロード",
            data=csv_bytes,
            file_name="youtube_watch_history.csv",
            mime="text/csv",
            key="yt_download",
        )
