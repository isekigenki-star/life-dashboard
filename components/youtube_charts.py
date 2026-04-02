"""
components/youtube_charts.py
YouTube視聴履歴の可視化グラフ群。
"""

import pandas as pd
import plotly.graph_objects as go
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# カラーパレット（YouTubeレッドテーマ）
# ---------------------------------------------------------------------------

YT_PALETTE: Dict[str, str] = {
    "primary":    "#FF0000",
    "primary_dim": "rgba(255,0,0,0.5)",
    "bg":         "rgba(0,0,0,0)",
    "grid":       "rgba(255,255,255,0.08)",
    "font":       "#FAFAFA",
    "accent":     "#FF0000",
    "muted":      "#888888",
    "surface":    "rgba(255,0,0,0.12)",
    "sequential": "Reds",
}

LAYOUT_BASE: Dict[str, Any] = dict(
    plot_bgcolor=YT_PALETTE["bg"],
    paper_bgcolor=YT_PALETTE["bg"],
    font=dict(color=YT_PALETTE["font"], family="sans-serif"),
    margin=dict(t=50, l=10, r=10, b=10),
    xaxis=dict(gridcolor=YT_PALETTE["grid"], linecolor=YT_PALETTE["grid"]),
    yaxis=dict(gridcolor=YT_PALETTE["grid"], linecolor=YT_PALETTE["grid"]),
)

_WEEKDAY_ORDER = ["月", "火", "水", "木", "金", "土", "日"]
_WEEKDAY_MAP   = {0: "月", 1: "火", 2: "水", 3: "木", 4: "金", 5: "土", 6: "日"}


# ---------------------------------------------------------------------------
# サマリー統計
# ---------------------------------------------------------------------------

def yt_get_summary_stats(
    watch_df: pd.DataFrame,
    search_df: pd.DataFrame,
) -> Dict[str, Any]:
    total_views   = len(watch_df)
    total_searches = len(search_df)

    if total_views > 0:
        top_channel = (
            watch_df.groupby("channel")
            .size()
            .idxmax()
        )
        date_min = watch_df["datetime"].min().strftime("%Y/%m/%d")
        date_max = watch_df["datetime"].max().strftime("%Y/%m/%d")

        daily_est = _compute_estimated_hours(watch_df)
        if not daily_est.empty and daily_est["estimated_hours"].sum() > 0:
            max_day_row  = daily_est.loc[daily_est["estimated_hours"].idxmax()]
            max_watch_day = str(max_day_row["date"])
            avg_daily_hours = round(daily_est["estimated_hours"].mean(), 1)
        else:
            max_watch_day   = "—"
            avg_daily_hours = 0.0
    else:
        top_channel     = "—"
        date_min        = "—"
        date_max        = "—"
        max_watch_day   = "—"
        avg_daily_hours = 0.0

    return {
        "total_views":      total_views,
        "total_searches":   total_searches,
        "top_channel":      top_channel,
        "date_min":         date_min,
        "date_max":         date_max,
        "max_watch_day":    max_watch_day,
        "avg_daily_hours":  avg_daily_hours,
    }


# ---------------------------------------------------------------------------
# グラフ描画関数
# ---------------------------------------------------------------------------

def yt_plot_monthly_views(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return _empty_figure("データがありません")

    monthly = df.groupby("year_month").size().reset_index(name="count")
    monthly = monthly.sort_values("year_month")

    fig = go.Figure(go.Bar(
        x=monthly["year_month"],
        y=monthly["count"],
        marker=dict(
            color=monthly["count"],
            colorscale=YT_PALETTE["sequential"],
            showscale=True,
            colorbar=dict(
                title=dict(text="視聴数", font=dict(color=YT_PALETTE["font"])),
                tickfont=dict(color=YT_PALETTE["font"]),
            ),
        ),
        hovertemplate="%{x}<br>%{y} 件<extra></extra>",
    ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text="月別視聴数", font=dict(size=16)),
        "xaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            tickangle=-45,
            title="年月",
        ),
        "yaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            title="視聴数",
        ),
    }
    fig.update_layout(**layout)
    return fig


def yt_plot_hourly_pattern(df: pd.DataFrame) -> Tuple[go.Figure, str]:
    if df.empty:
        return _empty_figure("データがありません"), ""

    hourly = (
        df.groupby("hour")
        .size()
        .reindex(range(24), fill_value=0)
        .reset_index(name="count")
    )

    peak_hour  = int(hourly.loc[hourly["count"].idxmax(), "hour"])
    colors     = [
        YT_PALETTE["primary"] if h == peak_hour else YT_PALETTE["primary_dim"]
        for h in hourly["hour"]
    ]

    fig = go.Figure(go.Bar(
        x=hourly["hour"],
        y=hourly["count"],
        marker_color=colors,
        hovertemplate="%{x}時<br>%{y} 件<extra></extra>",
    ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text="時間帯別視聴パターン", font=dict(size=16)),
        "xaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            tickmode="array",
            tickvals=list(range(24)),
            ticktext=[f"{h}時" for h in range(24)],
            title="時間帯",
        ),
        "yaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            title="視聴数",
        ),
    }
    fig.update_layout(**layout)

    comment = _hourly_comment(peak_hour)
    return fig, comment


def yt_plot_weekday_pattern(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return _empty_figure("データがありません")

    df = df.copy()
    df["weekday_name"] = df["weekday"].map(_WEEKDAY_MAP)

    weekday_counts = (
        df.groupby("weekday")
        .size()
        .reindex(range(7), fill_value=0)
        .reset_index(name="count")
    )
    weekday_counts["weekday_name"] = weekday_counts["weekday"].map(_WEEKDAY_MAP)

    peak_idx = int(weekday_counts["count"].idxmax())
    colors   = [
        YT_PALETTE["primary"] if i == peak_idx else YT_PALETTE["primary_dim"]
        for i in range(7)
    ]

    fig = go.Figure(go.Bar(
        x=weekday_counts["weekday_name"],
        y=weekday_counts["count"],
        marker_color=colors,
        hovertemplate="%{x}<br>%{y} 件<extra></extra>",
    ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text="曜日別視聴パターン", font=dict(size=16)),
        "xaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            categoryorder="array",
            categoryarray=_WEEKDAY_ORDER,
            title="曜日",
        ),
        "yaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            title="視聴数",
        ),
    }
    fig.update_layout(**layout)
    return fig


def yt_plot_top_channels(df: pd.DataFrame, n: int = 10) -> go.Figure:
    if df.empty:
        return _empty_figure("データがありません")

    top = (
        df.groupby("channel")
        .size()
        .nlargest(n)
        .reset_index(name="count")
        .sort_values("count", ascending=True)
    )
    top["short_name"] = top["channel"].apply(
        lambda c: c[:25] + "…" if len(c) > 25 else c
    )

    fig = go.Figure(go.Bar(
        x=top["count"],
        y=top["short_name"],
        orientation="h",
        marker=dict(
            color=top["count"],
            colorscale=YT_PALETTE["sequential"],
            showscale=False,
        ),
        text=top["count"],
        textposition="outside",
        textfont=dict(color=YT_PALETTE["font"]),
        hovertemplate="%{y}<br>%{x} 回<extra></extra>",
    ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text=f"よく見るチャンネル TOP{n}", font=dict(size=16)),
        "xaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            title="視聴回数",
        ),
        "yaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            title="",
        ),
        "height": max(300, n * 40 + 80),
        "margin": dict(t=50, l=200, r=60, b=40),
    }
    fig.update_layout(**layout)
    return fig


def yt_plot_top_keywords(df: pd.DataFrame, n: int = 20) -> go.Figure:
    if df.empty:
        return _empty_figure("データがありません")

    top = (
        df.groupby("keyword")
        .size()
        .nlargest(n)
        .reset_index(name="count")
        .sort_values("count", ascending=True)
    )
    top["short_kw"] = top["keyword"].apply(
        lambda k: k[:30] + "…" if len(k) > 30 else k
    )

    fig = go.Figure(go.Bar(
        x=top["count"],
        y=top["short_kw"],
        orientation="h",
        marker=dict(
            color=top["count"],
            colorscale=YT_PALETTE["sequential"],
            showscale=False,
        ),
        text=top["count"],
        textposition="outside",
        textfont=dict(color=YT_PALETTE["font"]),
        hovertemplate="%{y}<br>%{x} 回<extra></extra>",
    ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text=f"よく検索するキーワード TOP{n}", font=dict(size=16)),
        "xaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            title="検索回数",
        ),
        "yaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            title="",
        ),
        "height": max(400, n * 35 + 80),
        "margin": dict(t=50, l=220, r=60, b=40),
    }
    fig.update_layout(**layout)
    return fig


# ---------------------------------------------------------------------------
# 視聴ジャンル自動分類
# ---------------------------------------------------------------------------

_GENRE_RULES: List[Tuple[str, List[str]]] = [
    ("テニス",        ["テニス", "tennis", "Tennis", "ラケット", "サーブ", "ボレー", "スマッシュ",
                       "ダブルス", "シングルス", "錦織", "ナダル", "フェデラー", "ジョコビッチ",
                       "シナー", "アルカラス"]),
    ("ポケモン",      ["ポケモン", "pokemon", "ポケスリ", "ファイアレッド", "リーフグリーン",
                       "プラチナ", "ポケカ"]),
    ("アニメ・マンガ", ["ワンピース", "ハンター", "リボーン", "斉木", "ハイキュー",
                       "ドラゴンボール", "ナルト", "デスノート", "トリコ", "アニメ", "anime", "漫画"]),
    ("バスケ・スポーツ", ["バスケ", "basketball", "NBA", "Bリーグ", "バレー", "野球",
                          "サッカー", "スポーツ"]),
    ("受験・学歴",    ["東大", "灘", "受験", "大学", "勉強", "数学", "雷獣",
                       "積分サークル", "wakatte", "武田塾", "河野玄斗"]),
    ("キャバ・エンタメ", ["バルセロナ", "キャバ", "キャスト"]),
    ("YouTube・ゲーム", ["ゲーム", "game", "RTA"]),
]

_GENRE_COLORS = [
    "#FF0000", "#FF6600", "#FFCC00", "#00CC66",
    "#0099FF", "#AA44FF", "#FF66AA", "#888888",
]


def _classify_genre(title: str, channel: str) -> str:
    text = (title or "") + " " + (channel or "")
    for genre, keywords in _GENRE_RULES:
        for kw in keywords:
            if kw in text:
                return genre
    return "その他"


def yt_plot_genre_pie(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return _empty_figure("データがありません")

    df = df.copy()
    df["genre"] = df.apply(lambda r: _classify_genre(r["title"], r["channel"]), axis=1)
    genre_counts = df.groupby("genre").size().reset_index(name="count")

    order = [g for g, _ in _GENRE_RULES] + ["その他"]
    genre_counts["sort_key"] = genre_counts["genre"].apply(
        lambda g: order.index(g) if g in order else len(order)
    )
    genre_counts = genre_counts.sort_values("sort_key")

    colors = [_GENRE_COLORS[order.index(g) % len(_GENRE_COLORS)]
              if g in order else "#888888"
              for g in genre_counts["genre"]]

    fig = go.Figure(go.Pie(
        labels=genre_counts["genre"],
        values=genre_counts["count"],
        marker=dict(colors=colors),
        hovertemplate="%{label}<br>%{value} 件 (%{percent})<extra></extra>",
        textinfo="label+percent",
        textfont=dict(color=YT_PALETTE["font"]),
    ))

    layout = {
        k: v for k, v in LAYOUT_BASE.items() if k not in ("xaxis", "yaxis")
    }
    layout["title"] = dict(text="視聴ジャンル分類", font=dict(size=16))
    layout["legend"] = dict(font=dict(color=YT_PALETTE["font"]), bgcolor="rgba(0,0,0,0)")
    fig.update_layout(**layout)
    return fig


# ---------------------------------------------------------------------------
# 推定視聴時間
# ---------------------------------------------------------------------------

def _compute_estimated_hours(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["date", "estimated_hours"])

    df = df.sort_values("datetime").copy()
    df["date"] = df["datetime"].dt.date

    results = []
    for date, group in df.groupby("date"):
        times = sorted(group["datetime"].tolist())
        total_minutes = 0.0
        for i in range(len(times) - 1):
            gap = (times[i + 1] - times[i]).total_seconds() / 60
            if gap <= 30:
                total_minutes += gap
        results.append({"date": date, "estimated_hours": total_minutes / 60})

    return pd.DataFrame(results)


def yt_plot_estimated_watch_time(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return _empty_figure("データがありません")

    daily = _compute_estimated_hours(df)
    if daily.empty or daily["estimated_hours"].sum() == 0:
        return _empty_figure("推定視聴時間を計算できませんでした")

    daily["year_month"] = pd.to_datetime(daily["date"]).dt.to_period("M").astype(str)
    monthly = daily.groupby("year_month")["estimated_hours"].sum().reset_index()
    monthly = monthly.sort_values("year_month")

    fig = go.Figure(go.Bar(
        x=monthly["year_month"],
        y=monthly["estimated_hours"].round(1),
        marker=dict(
            color=monthly["estimated_hours"],
            colorscale=YT_PALETTE["sequential"],
            showscale=True,
            colorbar=dict(
                title=dict(text="時間", font=dict(color=YT_PALETTE["font"])),
                tickfont=dict(color=YT_PALETTE["font"]),
            ),
        ),
        hovertemplate="%{x}<br>推定 %{y:.1f} 時間<extra></extra>",
    ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text="月別推定視聴時間", font=dict(size=16)),
        "xaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            tickangle=-45,
            title="年月",
        ),
        "yaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            title="推定視聴時間（時間）",
        ),
    }
    fig.update_layout(**layout)
    return fig


# ---------------------------------------------------------------------------
# 検索→視聴の導線分析
# ---------------------------------------------------------------------------

def yt_analyze_search_to_watch(
    watch_df: pd.DataFrame,
    search_df: pd.DataFrame,
    window_minutes: int = 30,
    top_n: int = 20,
) -> pd.DataFrame:
    if watch_df.empty or search_df.empty:
        return pd.DataFrame()

    watch_sorted = watch_df.sort_values("datetime").reset_index(drop=True)
    search_sorted = search_df.sort_values("datetime").reset_index(drop=True)

    pairs = []
    window = pd.Timedelta(minutes=window_minutes)

    for _, s_row in search_sorted.iterrows():
        t0 = s_row["datetime"]
        t1 = t0 + window
        mask = (watch_sorted["datetime"] >= t0) & (watch_sorted["datetime"] <= t1)
        for _, w_row in watch_sorted[mask].iterrows():
            diff_min = int((w_row["datetime"] - t0).total_seconds() / 60)
            title = w_row["title"]
            pairs.append({
                "検索日時":      t0.strftime("%Y-%m-%d %H:%M"),
                "検索キーワード": s_row["keyword"],
                "視聴タイトル":  title[:50] + ("…" if len(title) > 50 else ""),
                "チャンネル":    w_row["channel"],
                "視聴日時":      w_row["datetime"].strftime("%Y-%m-%d %H:%M"),
                "間隔(分)":      diff_min,
            })
        if len(pairs) >= top_n * 3:
            break

    if not pairs:
        return pd.DataFrame()

    return pd.DataFrame(pairs).drop_duplicates().head(top_n).reset_index(drop=True)


# ---------------------------------------------------------------------------
# チャンネル変遷グラフ
# ---------------------------------------------------------------------------

def yt_plot_channel_trend(df: pd.DataFrame, n: int = 5) -> go.Figure:
    if df.empty:
        return _empty_figure("データがありません")

    top_channels = df.groupby("channel").size().nlargest(n).index.tolist()
    df_top   = df[df["channel"].isin(top_channels)].copy()
    monthly  = df_top.groupby(["year_month", "channel"]).size().reset_index(name="count")
    all_months = sorted(df["year_month"].unique().tolist())

    trend_colors = ["#FF0000", "#FF6600", "#FFCC00", "#00AAFF", "#AA44FF"]

    fig = go.Figure()
    for i, ch in enumerate(top_channels):
        ch_data   = monthly[monthly["channel"] == ch].set_index("year_month")["count"]
        ch_series = ch_data.reindex(all_months, fill_value=0)
        short     = ch[:20] + "…" if len(ch) > 20 else ch

        fig.add_trace(go.Scatter(
            x=ch_series.index.tolist(),
            y=ch_series.values.tolist(),
            mode="lines+markers",
            name=short,
            line=dict(color=trend_colors[i % len(trend_colors)], width=2),
            marker=dict(size=6),
            hovertemplate=f"%{{x}}<br>{short}: %{{y}} 件<extra></extra>",
        ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text=f"お気に入りチャンネルの変遷 TOP{n}", font=dict(size=16)),
        "xaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            tickangle=-45,
            title="年月",
        ),
        "yaxis": dict(
            gridcolor=YT_PALETTE["grid"],
            linecolor=YT_PALETTE["grid"],
            title="視聴数",
        ),
        "legend": dict(
            font=dict(color=YT_PALETTE["font"]),
            bgcolor="rgba(0,0,0,0)",
        ),
    }
    fig.update_layout(**layout)
    return fig


# ---------------------------------------------------------------------------
# ヘルパー
# ---------------------------------------------------------------------------

def _hourly_comment(peak_hour: int) -> str:
    if peak_hour in [22, 23, 0, 1, 2, 3]:
        return f"🌙 深夜型　最も視聴が多い時間帯: {peak_hour}時"
    if peak_hour in [4, 5, 6, 7, 8, 9]:
        return f"🌅 朝型　最も視聴が多い時間帯: {peak_hour}時"
    if peak_hour in [10, 11, 12, 13, 14]:
        return f"☀️ 昼型　最も視聴が多い時間帯: {peak_hour}時"
    return f"🌆 夜型　最も視聴が多い時間帯: {peak_hour}時"


def _empty_figure(message: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper", yref="paper",
        x=0.5, y=0.5,
        showarrow=False,
        font=dict(size=16, color=YT_PALETTE["font"]),
    )
    layout = {
        k: v for k, v in LAYOUT_BASE.items() if k not in ("xaxis", "yaxis")
    }
    layout["xaxis"] = dict(visible=False)
    layout["yaxis"] = dict(visible=False)
    fig.update_layout(**layout)
    return fig
