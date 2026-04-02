"""
components/amazon_loader.py
Amazon購入履歴CSVの解析モジュール。
"""

import io
import os
from typing import Optional

import pandas as pd

# ---------------------------------------------------------------------------
# カテゴリ分類
# ---------------------------------------------------------------------------

_AMAZON_CATEGORY_RULES = [
    ("デジタル・サブスク", [
        "Amazon Prime", "Kindle", "Prime Video", "Music Unlimited",
        "Audible", "Amazon Music", "Prime会費",
    ]),
    ("家電・ガジェット", [
        "Anker", "Amazon Echo", "Echo Dot", "Fire TV", "Fire HD",
        "SwitchBot", "Philips Hue", "Logicool", "USB", "スマート",
        "ハブ", "イヤホン", "マウス", "キーボード",
    ]),
    ("スポーツ・健康", [
        "テニス", "Wilson", "バスケ", "スポーツ", "プロテイン",
        "マイプロテイン", "ランニング", "ヨガ", "筋トレ",
    ]),
    ("本・書籍", [
        "思い込み", "習慣", "戦略", "大全", "勇気",
        "独学", "アドラー", "読書", "ビジネス書",
    ]),
    ("おもちゃ・ゲーム", [
        "LEGO", "レゴ", "ゲーム", "フィギュア", "ボードゲーム",
    ]),
    ("食品・飲料", [
        "コーヒー", "珈琲", "食品", "飲料", "AGF", "UCC",
        "プロテイン", "サプリ",
    ]),
    ("インテリア・日用品", [
        "タニタ", "体組成", "ニトリ", "掃除", "収納",
        "ライト", "照明",
    ]),
]


def _classify_amazon_category(title: str) -> str:
    if not title:
        return "その他"
    for category, keywords in _AMAZON_CATEGORY_RULES:
        for kw in keywords:
            if kw.lower() in title.lower():
                return category
    return "その他"


# ---------------------------------------------------------------------------
# 内部ユーティリティ
# ---------------------------------------------------------------------------

def _parse_amount(val) -> float:
    """金額文字列を数値に変換。"""
    if val is None or val != val:
        return 0.0
    s = str(val).strip().replace(",", "").replace('"', "")
    try:
        return float(s)
    except (ValueError, TypeError):
        return 0.0


def _add_time_columns(df: pd.DataFrame) -> pd.DataFrame:
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce", utc=True).dt.tz_convert(None)
    df = df.dropna(subset=["order_date"])
    df["year"]       = df["order_date"].dt.year
    df["month"]      = df["order_date"].dt.month
    df["year_month"] = df["order_date"].dt.to_period("M").astype(str)
    return df.sort_values("order_date").reset_index(drop=True)


# ---------------------------------------------------------------------------
# 公開 API
# ---------------------------------------------------------------------------

def load_retail_csv(source) -> Optional[pd.DataFrame]:
    """
    通販注文履歴CSVを読み込む。
    列: Order Date, Order ID, Product Name, ..., Total Amount, Order Status
    """
    try:
        if hasattr(source, "read"):
            raw = source.read()
        elif isinstance(source, (str, os.PathLike)):
            with open(source, "rb") as f:
                raw = f.read()
        else:
            raw = bytes(source)

        for enc in ("utf-8-sig", "utf-8", "shift-jis", "cp932"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            return None

        df = pd.read_csv(io.StringIO(text), dtype=str)
        df.columns = df.columns.str.strip()

        # 必須列の確認
        if "Order Date" not in df.columns:
            return None

        # 金額列の特定（Total Amount → Shipment Item Subtotal → Unit Price）
        amount_col = None
        for col in ["Total Amount", "Shipment Item Subtotal", "Unit Price"]:
            if col in df.columns:
                amount_col = col
                break
        if amount_col is None:
            return None

        # キャンセル除外
        if "Order Status" in df.columns:
            df = df[df["Order Status"].str.strip() != "Cancelled"]

        title_col = "Product Name" if "Product Name" in df.columns else df.columns[2]
        id_col    = "Order ID"     if "Order ID"     in df.columns else df.columns[1]

        records = []
        for _, row in df.iterrows():
            amount = _parse_amount(row[amount_col])
            if amount <= 0:
                continue
            title = str(row.get(title_col, "")).strip()
            records.append({
                "order_date": row["Order Date"],
                "order_id":   str(row.get(id_col, "")).strip(),
                "title":      title,
                "amount":     amount,
                "type":       "通販",
                "category":   _classify_amazon_category(title),
            })

        if not records:
            return None

        result = pd.DataFrame(records)
        return _add_time_columns(result)

    except Exception as e:
        print(f"[amazon_loader] retail csv error: {e}")
        return None


def load_digital_csv(source) -> Optional[pd.DataFrame]:
    """
    デジタルコンテンツ注文履歴CSVを読み込む。
    列: Order Date, Order ID, Product Name, Price, Component Type, Order Status
    """
    try:
        if hasattr(source, "read"):
            raw = source.read()
        elif isinstance(source, (str, os.PathLike)):
            with open(source, "rb") as f:
                raw = f.read()
        else:
            raw = bytes(source)

        for enc in ("utf-8-sig", "utf-8", "shift-jis", "cp932"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            return None

        df = pd.read_csv(io.StringIO(text), dtype=str)
        df.columns = df.columns.str.strip()

        if "Order Date" not in df.columns:
            return None

        # "Price Amount" 行のみ使用（Tax行を除外）
        if "Component Type" in df.columns:
            df = df[df["Component Type"].str.strip() == "Price Amount"]

        # 成功ステータスのみ
        if "Order Status" in df.columns:
            df = df[df["Order Status"].str.strip() == "SUCCESS"]

        price_col = "Price" if "Price" in df.columns else None
        if price_col is None:
            return None

        title_col = "Product Name" if "Product Name" in df.columns else df.columns[2]
        id_col    = "Order ID"     if "Order ID"     in df.columns else df.columns[1]

        records = []
        for _, row in df.iterrows():
            amount = _parse_amount(row[price_col])
            if amount <= 0:
                continue
            title = str(row.get(title_col, "")).strip()
            records.append({
                "order_date": row["Order Date"],
                "order_id":   str(row.get(id_col, "")).strip(),
                "title":      title,
                "amount":     amount,
                "type":       "デジタル",
                "category":   _classify_amazon_category(title),
            })

        if not records:
            return None

        result = pd.DataFrame(records)
        return _add_time_columns(result)

    except Exception as e:
        print(f"[amazon_loader] digital csv error: {e}")
        return None


def combine_dataframes(
    retail_df: Optional[pd.DataFrame],
    digital_df: Optional[pd.DataFrame],
) -> pd.DataFrame:
    """通販・デジタルのDataFrameを結合する。"""
    frames = [df for df in [retail_df, digital_df] if df is not None and not df.empty]
    if not frames:
        return _empty_amazon_df()
    combined = pd.concat(frames, ignore_index=True)
    return combined.sort_values("order_date").reset_index(drop=True)


def load_sample_data() -> pd.DataFrame:
    """sample_data/ のサンプルCSVを読み込む。"""
    base         = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_data")
    retail_path  = os.path.join(base, "retail_sample.csv")
    digital_path = os.path.join(base, "digital_sample.csv")

    r_df = load_retail_csv(retail_path)  if os.path.exists(retail_path)  else None
    d_df = load_digital_csv(digital_path) if os.path.exists(digital_path) else None
    return combine_dataframes(r_df, d_df)


def _empty_amazon_df() -> pd.DataFrame:
    return pd.DataFrame(columns=[
        "order_date", "order_id", "title", "amount", "type", "category",
        "year", "month", "year_month",
    ])
