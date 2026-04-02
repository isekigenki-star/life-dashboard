"""
components/paypay_loader.py
PayPay利用履歴CSVの解析モジュール。
"""

import os
from io import StringIO
from typing import Optional

import pandas as pd

# ---------------------------------------------------------------------------
# カテゴリ分類ルール
# ---------------------------------------------------------------------------

CATEGORY_RULES = {
    "コンビニ": [
        "セブン", "7-eleven", "ファミリーマート", "ファミマ", "ローソン",
        "ミニストップ", "デイリーヤマザキ", "ヤマザキ", "ポプラ", "セイコーマート",
    ],
    "スーパー": [
        "イオン", "ライフ", "西友", "ダイエー", "マルエツ", "ヨーカドー",
        "ヨークベニマル", "ハローズ", "スパーク", "フジ", "ゆめタウン", "ゆめマート",
        "マックスバリュ", "サミット", "東急ストア", "オーケー", "ベルク", "バロー",
        "アピタ", "コープ", "業務スーパー",
    ],
    "ドラッグストア": [
        "ウォンツ", "ツルハ", "マツキヨ", "マツモトキヨシ", "ウエルシア",
        "スギ薬局", "コスモス", "サンドラッグ", "トモズ", "ドラッグ",
    ],
    "飲食": [
        "マクドナルド", "マック", "モスバーガー", "モス", "吉野家", "すき家",
        "松屋", "なか卯", "ケンタッキー", "KFC", "スタバ", "スターバックス",
        "ドトール", "コメダ", "サイゼ", "サイゼリヤ", "ガスト", "デニーズ",
        "ジョナサン", "バーミヤン", "しゃぶ葉", "CoCo壱", "幸楽苑",
        "丸源", "びっくりドンキー", "山岡家", "とんから亭", "21番地",
        "鉄板焼", "ラーメン", "焼肉", "寿司", "居酒屋", "カフェ",
        "レストラン", "BakeryCafe", "SOAR", "バーガーキング",
        "天丼てんや", "餃子の王将",
    ],
    "ホームセンター・雑貨": [
        "ダイソー", "セリア", "キャンドゥ", "ニトリ", "DCM", "コーナン",
        "カインズ", "島忠",
    ],
    "美容・サロン": [
        "beauty", "ビューティ", "サロン", "美容", "hair", "ヘア",
        "クリーニング", "MORE",
    ],
    "交通": [
        "電車", "バス", "タクシー", "SUICA", "交通", "鉄道", "JR",
        "NEXCO", "高速", "サービスエリア", "小田急", "東京メトロ", "都営",
        "京急", "京王", "西武", "東武", "近鉄", "阪急", "阪神", "南海",
        "Uber", "GO タクシー",
    ],
}

EXPENSE_TYPES  = {"支払い", "送った金額"}
EXCLUDE_TYPES  = {"チャージ", "受け取った金額", "投資", "ポイント"}


def classify_category(merchant: str) -> str:
    if not isinstance(merchant, str) or merchant.strip() == "":
        return "その他"
    m = merchant.lower()
    for cat, keywords in CATEGORY_RULES.items():
        for kw in keywords:
            if kw.lower() in m:
                return cat
    return "その他"


# ---------------------------------------------------------------------------
# CSV 読み込み
# ---------------------------------------------------------------------------

def detect_and_load_csv(content_bytes: bytes) -> pd.DataFrame:
    """PayPay CSVを読み込む。ヘッダー行を動的検出し、UTF-8/Shift-JIS 両対応。"""
    for enc in ("utf-8-sig", "utf-8", "shift-jis", "cp932"):
        try:
            text = content_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("文字コードを判別できませんでした。")

    lines = text.splitlines()
    header_row = None
    for i, line in enumerate(lines):
        if "取引日" in line:
            header_row = i
            break
    if header_row is None:
        raise ValueError("'取引日' 列が見つかりませんでした。")

    csv_body = "\n".join(lines[header_row:])
    df = pd.read_csv(StringIO(csv_body), dtype=str)
    return df


def parse_amount(series: pd.Series) -> pd.Series:
    """金額列をパース。カンマ区切り・「-」をゼロとして整数に変換する。"""
    return (
        series.fillna("-")
        .astype(str)
        .str.strip()
        .str.replace(",", "", regex=False)
        .replace("-", "0")
        .pipe(lambda s: s.where(s != "", "0"))
        .pipe(pd.to_numeric, errors="coerce")
        .fillna(0)
        .astype(int)
    )


def normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    """列名の前後スペースを除去し、必要列を整形する。"""
    df = df.copy()
    df.columns = df.columns.str.strip()

    required = {"取引日", "取引内容", "出金金額（円）"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"必須列が不足しています: {missing}")

    df["取引日"] = pd.to_datetime(df["取引日"], errors="coerce")
    df = df.dropna(subset=["取引日"])

    df["出金金額（円）"] = parse_amount(df["出金金額（円）"])
    if "入金金額（円）" in df.columns:
        df["入金金額（円）"] = parse_amount(df["入金金額（円）"])

    if "取引先" not in df.columns:
        df["取引先"] = ""
    if "メモ" not in df.columns:
        df["メモ"] = ""
    df["取引先"] = df["取引先"].fillna("").str.strip()
    df["メモ"]   = df["メモ"].fillna("").str.strip()
    df["取引内容"] = df["取引内容"].fillna("").str.strip()

    df["カテゴリ"] = df.apply(
        lambda r: "送金" if r["取引内容"] == "送った金額" else classify_category(r["取引先"]),
        axis=1,
    )
    df["年月"] = df["取引日"].dt.to_period("M").astype(str)
    df["日付"] = df["取引日"].dt.date

    return df


def load_sample() -> Optional[pd.DataFrame]:
    """sample_data/paypay_sample.csv を読み込む。"""
    try:
        base = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_data")
        path = os.path.join(base, "paypay_sample.csv")
        with open(path, "rb") as f:
            raw = f.read()
        df = detect_and_load_csv(raw)
        return normalize_df(df)
    except Exception as e:
        print(f"[paypay_loader] sample load error: {e}")
        return None
