"""
components/amazon_charts.py
Amazon購入履歴の可視化グラフ群。
"""

from typing import Any, Dict

import pandas as pd
import plotly.graph_objects as go

# ---------------------------------------------------------------------------
# カラーパレット（Amazonオレンジテーマ）
# ---------------------------------------------------------------------------

AMZ_PALETTE: Dict[str, str] = {
    "primary":     "#FF9900",
    "primary_dim": "rgba(255,153,0,0.5)",
    "bg":          "rgba(0,0,0,0)",
    "grid":        "rgba(255,255,255,0.08)",
    "font":        "#FAFAFA",
    "sequential":  "Oranges",
}

LAYOUT_BASE: Dict[str, Any] = dict(
    plot_bgcolor=AMZ_PALETTE["bg"],
    paper_bgcolor=AMZ_PALETTE["bg"],
    font=dict(color=AMZ_PALETTE["font"], family="sans-serif"),
    margin=dict(t=50, l=10, r=10, b=10),
    xaxis=dict(gridcolor=AMZ_PALETTE["grid"], linecolor=AMZ_PALETTE["grid"]),
    yaxis=dict(gridcolor=AMZ_PALETTE["grid"], linecolor=AMZ_PALETTE["grid"]),
)

_CATEGORY_COLORS = [
    "#FF9900", "#FF6600", "#FFCC00", "#00CC66",
    "#0099FF", "#AA44FF", "#FF66AA", "#888888",
]


# ---------------------------------------------------------------------------
# サマリー統計
# ---------------------------------------------------------------------------

def get_summary_stats(df: pd.DataFrame) -> Dict[str, Any]:
    if df.empty:
        return {
            "total_amount":  0,
            "total_orders":  0,
            "avg_monthly":   0,
            "top_category":  "—",
        }

    total_amount = df["amount"].sum()
    total_orders = len(df)
    months       = df["year_month"].nunique() or 1
    avg_monthly  = total_amount / months
    top_category = (
        df.groupby("category")["amount"].sum().idxmax()
        if not df.empty else "—"
    )

    return {
        "total_amount":  total_amount,
        "total_orders":  total_orders,
        "avg_monthly":   avg_monthly,
        "top_category":  top_category,
    }


# ---------------------------------------------------------------------------
# グラフ描画関数
# ---------------------------------------------------------------------------

def plot_monthly_spending(df: pd.DataFrame) -> go.Figure:
    """月別支出の棒グラフ。"""
    if df.empty:
        return _empty_figure("データがありません")

    monthly = (
        df.groupby("year_month")["amount"]
        .sum()
        .reset_index()
        .sort_values("year_month")
    )

    fig = go.Figure(go.Bar(
        x=monthly["year_month"],
        y=monthly["amount"],
        marker=dict(
            color=monthly["amount"],
            colorscale=AMZ_PALETTE["sequential"],
            showscale=True,
            colorbar=dict(
                title=dict(text="支出(円)", font=dict(color=AMZ_PALETTE["font"])),
                tickfont=dict(color=AMZ_PALETTE["font"]),
            ),
        ),
        text=monthly["amount"].apply(lambda v: f"¥{v:,.0f}"),
        textposition="outside",
        textfont=dict(color=AMZ_PALETTE["font"], size=11),
        hovertemplate="%{x}<br>¥%{y:,.0f}<extra></extra>",
    ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text="月別支出", font=dict(size=16)),
        "xaxis": dict(
            gridcolor=AMZ_PALETTE["grid"],
            linecolor=AMZ_PALETTE["grid"],
            tickangle=-45,
            title="年月",
            type="category",
        ),
        "yaxis": dict(
            gridcolor=AMZ_PALETTE["grid"],
            linecolor=AMZ_PALETTE["grid"],
            title="支出 (円)",
        ),
        "height": 380,
    }
    fig.update_layout(**layout)
    return fig


def plot_category_pie(df: pd.DataFrame) -> go.Figure:
    """カテゴリ別支出の円グラフ。"""
    if df.empty:
        return _empty_figure("データがありません")

    cat_df = (
        df.groupby("category")["amount"]
        .sum()
        .reset_index()
        .sort_values("amount", ascending=False)
    )

    colors = [
        _CATEGORY_COLORS[i % len(_CATEGORY_COLORS)]
        for i in range(len(cat_df))
    ]

    fig = go.Figure(go.Pie(
        labels=cat_df["category"],
        values=cat_df["amount"],
        marker=dict(colors=colors),
        hole=0.4,
        hovertemplate="%{label}<br>¥%{value:,.0f} (%{percent})<extra></extra>",
        textinfo="label+percent",
        textfont=dict(color=AMZ_PALETTE["font"]),
    ))

    layout = {k: v for k, v in LAYOUT_BASE.items() if k not in ("xaxis", "yaxis")}
    layout["title"]  = dict(text="カテゴリ別支出", font=dict(size=16))
    layout["legend"] = dict(font=dict(color=AMZ_PALETTE["font"]), bgcolor="rgba(0,0,0,0)")
    fig.update_layout(**layout)
    return fig


def plot_top10_spending(df: pd.DataFrame) -> go.Figure:
    """支出TOP10の横棒グラフ。"""
    if df.empty:
        return _empty_figure("データがありません")

    top = (
        df.groupby("title")["amount"]
        .sum()
        .nlargest(10)
        .reset_index()
        .sort_values("amount", ascending=True)
    )
    top["short_title"] = top["title"].apply(
        lambda t: t[:30] + "…" if len(t) > 30 else t
    )

    fig = go.Figure(go.Bar(
        x=top["amount"],
        y=top["short_title"],
        orientation="h",
        marker=dict(
            color=top["amount"],
            colorscale=AMZ_PALETTE["sequential"],
            showscale=False,
        ),
        text=top["amount"].apply(lambda v: f"¥{v:,.0f}"),
        textposition="outside",
        textfont=dict(color=AMZ_PALETTE["font"]),
        hovertemplate="%{y}<br>¥%{x:,.0f}<extra></extra>",
    ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text="支出ランキング TOP10", font=dict(size=16)),
        "xaxis": dict(
            gridcolor=AMZ_PALETTE["grid"],
            linecolor=AMZ_PALETTE["grid"],
            title="合計金額 (円)",
        ),
        "yaxis": dict(
            gridcolor=AMZ_PALETTE["grid"],
            linecolor=AMZ_PALETTE["grid"],
            title="",
        ),
        "height": max(400, len(top) * 45 + 80),
        "margin": dict(t=50, l=250, r=80, b=40),
    }
    fig.update_layout(**layout)
    return fig


def plot_yearly_comparison(df: pd.DataFrame) -> go.Figure:
    """年別支出比較の棒グラフ。"""
    if df.empty:
        return _empty_figure("データがありません")

    yearly = (
        df.groupby("year")["amount"]
        .sum()
        .reset_index()
        .sort_values("year")
    )
    yearly["year"] = yearly["year"].astype(str)

    fig = go.Figure(go.Bar(
        x=yearly["year"],
        y=yearly["amount"],
        marker=dict(
            color=yearly["amount"],
            colorscale=AMZ_PALETTE["sequential"],
            showscale=False,
        ),
        text=yearly["amount"].apply(lambda v: f"¥{v:,.0f}"),
        textposition="outside",
        textfont=dict(color=AMZ_PALETTE["font"]),
        hovertemplate="%{x}年<br>¥%{y:,.0f}<extra></extra>",
    ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text="年別支出比較", font=dict(size=16)),
        "xaxis": dict(
            gridcolor=AMZ_PALETTE["grid"],
            linecolor=AMZ_PALETTE["grid"],
            title="年",
            type="category",
        ),
        "yaxis": dict(
            gridcolor=AMZ_PALETTE["grid"],
            linecolor=AMZ_PALETTE["grid"],
            title="支出 (円)",
        ),
    }
    fig.update_layout(**layout)
    return fig


def plot_subscription(df: pd.DataFrame) -> go.Figure:
    """サブスク・デジタルコンテンツ費用の月別推移。"""
    if df.empty:
        return _empty_figure("データがありません")

    sub_df = df[df["type"] == "デジタル"].copy()
    if sub_df.empty:
        return _empty_figure("デジタルコンテンツのデータがありません")

    monthly = (
        sub_df.groupby(["year_month", "title"])["amount"]
        .sum()
        .reset_index()
        .sort_values("year_month")
    )

    top_items = (
        sub_df.groupby("title")["amount"].sum().nlargest(5).index.tolist()
    )

    sub_colors = ["#FF9900", "#FF6600", "#FFCC00", "#00AAFF", "#AA44FF"]
    all_months = sorted(monthly["year_month"].unique().tolist())

    fig = go.Figure()
    for i, item in enumerate(top_items):
        item_data = monthly[monthly["title"] == item].set_index("year_month")["amount"]
        item_series = item_data.reindex(all_months, fill_value=0)
        short = item[:25] + "…" if len(item) > 25 else item

        fig.add_trace(go.Scatter(
            x=item_series.index.tolist(),
            y=item_series.values.tolist(),
            mode="lines+markers",
            name=short,
            line=dict(color=sub_colors[i % len(sub_colors)], width=2),
            marker=dict(size=6),
            hovertemplate=f"%{{x}}<br>{short}: ¥%{{y:,.0f}}<extra></extra>",
        ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text="サブスク費用の推移 TOP5", font=dict(size=16)),
        "xaxis": dict(
            gridcolor=AMZ_PALETTE["grid"],
            linecolor=AMZ_PALETTE["grid"],
            tickangle=-45,
            title="年月",
        ),
        "yaxis": dict(
            gridcolor=AMZ_PALETTE["grid"],
            linecolor=AMZ_PALETTE["grid"],
            title="支出 (円)",
        ),
        "legend": dict(
            font=dict(color=AMZ_PALETTE["font"]),
            bgcolor="rgba(0,0,0,0)",
        ),
    }
    fig.update_layout(**layout)
    return fig


def plot_yearly_category(df: pd.DataFrame) -> go.Figure:
    """年別・カテゴリ別支出の積み上げ棒グラフ。"""
    if df.empty:
        return _empty_figure("データがありません")

    pivot = (
        df.groupby(["year", "category"])["amount"]
        .sum()
        .unstack(fill_value=0)
        .reset_index()
    )
    pivot["year"] = pivot["year"].astype(str)

    fig = go.Figure()
    categories = [c for c in pivot.columns if c != "year"]
    for i, cat in enumerate(categories):
        color = _CATEGORY_COLORS[i % len(_CATEGORY_COLORS)]
        fig.add_trace(go.Bar(
            name=cat,
            x=pivot["year"],
            y=pivot[cat],
            marker_color=color,
            hovertemplate=f"%{{x}}年<br>{cat}: ¥%{{y:,.0f}}<extra></extra>",
        ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text="年別・カテゴリ別支出", font=dict(size=16)),
        "barmode": "stack",
        "xaxis": dict(
            gridcolor=AMZ_PALETTE["grid"],
            linecolor=AMZ_PALETTE["grid"],
            title="年",
            type="category",
        ),
        "yaxis": dict(
            gridcolor=AMZ_PALETTE["grid"],
            linecolor=AMZ_PALETTE["grid"],
            title="支出 (円)",
        ),
        "legend": dict(
            font=dict(color=AMZ_PALETTE["font"]),
            bgcolor="rgba(0,0,0,0)",
        ),
    }
    fig.update_layout(**layout)
    return fig


def plot_cumulative(df: pd.DataFrame) -> go.Figure:
    """累積支出の折れ線グラフ。"""
    if df.empty:
        return _empty_figure("データがありません")

    daily = (
        df.groupby("order_date")["amount"]
        .sum()
        .reset_index()
        .sort_values("order_date")
    )
    daily["cumulative"] = daily["amount"].cumsum()
    daily["order_date_str"] = daily["order_date"].dt.strftime("%Y-%m-%d")

    fig = go.Figure(go.Scatter(
        x=daily["order_date_str"],
        y=daily["cumulative"],
        mode="lines",
        line=dict(color=AMZ_PALETTE["primary"], width=2),
        fill="tozeroy",
        fillcolor=AMZ_PALETTE["primary_dim"],
        hovertemplate="%{x}<br>累積: ¥%{y:,.0f}<extra></extra>",
    ))

    layout = {
        **LAYOUT_BASE,
        "title": dict(text="累積支出グラフ", font=dict(size=16)),
        "xaxis": dict(
            gridcolor=AMZ_PALETTE["grid"],
            linecolor=AMZ_PALETTE["grid"],
            tickangle=-45,
            title="日付",
        ),
        "yaxis": dict(
            gridcolor=AMZ_PALETTE["grid"],
            linecolor=AMZ_PALETTE["grid"],
            title="累積支出 (円)",
        ),
    }
    fig.update_layout(**layout)
    return fig


# ---------------------------------------------------------------------------
# ヘルパー
# ---------------------------------------------------------------------------

def _empty_figure(message: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper", yref="paper",
        x=0.5, y=0.5,
        showarrow=False,
        font=dict(size=16, color=AMZ_PALETTE["font"]),
    )
    layout = {k: v for k, v in LAYOUT_BASE.items() if k not in ("xaxis", "yaxis")}
    layout["xaxis"] = dict(visible=False)
    layout["yaxis"] = dict(visible=False)
    fig.update_layout(**layout)
    return fig
