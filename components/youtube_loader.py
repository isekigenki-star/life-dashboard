"""
components/youtube_loader.py
YouTube視聴履歴・検索履歴HTMLの解析モジュール。
"""

import os
import re
from datetime import datetime
from typing import Optional, Tuple

import pandas as pd


# ---------------------------------------------------------------------------
# 内部ユーティリティ
# ---------------------------------------------------------------------------

def _read_bytes(source) -> bytes:
    if isinstance(source, (str, os.PathLike)):
        with open(source, "rb") as f:
            return f.read()
    if hasattr(source, "read"):
        content = source.read()
        return content if isinstance(content, bytes) else content.encode("utf-8")
    return bytes(source)


def _add_time_columns(df: pd.DataFrame, dt_col: str = "datetime") -> pd.DataFrame:
    df[dt_col] = pd.to_datetime(df[dt_col])
    df["year"]       = df[dt_col].dt.year
    df["month"]      = df[dt_col].dt.month
    df["year_month"] = df[dt_col].dt.to_period("M").astype(str)
    df["hour"]       = df[dt_col].dt.hour
    df["weekday"]    = df[dt_col].dt.dayofweek
    return df.sort_values(dt_col).reset_index(drop=True)


def _empty_watch_df() -> pd.DataFrame:
    return pd.DataFrame(columns=[
        "datetime", "title", "channel", "video_url",
        "year", "month", "year_month", "hour", "weekday",
    ])


def _empty_search_df() -> pd.DataFrame:
    return pd.DataFrame(columns=[
        "datetime", "keyword",
        "year", "month", "year_month", "hour",
    ])


# ---------------------------------------------------------------------------
# 公開 API
# ---------------------------------------------------------------------------

def _parse_watch_history_fast(content: str) -> list:
    results = []
    blocks = content.split('class="outer-cell')

    for block in blocks[1:]:
        if "Google 広告から" in block:
            continue
        if "YouTube のトップページで広告" in block:
            continue
        if "を視聴しました" not in block:
            continue

        video_match = re.search(
            r'href="(https://www\.youtube\.com/watch\?v=[^"]+)">([^<]+)</a>\s*を視聴しました',
            block,
        )
        if not video_match:
            continue

        url   = video_match.group(1)
        title = video_match.group(2).strip()

        channel_match = re.search(
            r'href="https://www\.youtube\.com/channel/[^"]+">([^<]+)</a>',
            block,
        )
        if not channel_match:
            channel_match = re.search(
                r'href="https://www\.youtube\.com/@[^"]+">([^<]+)</a>',
                block,
            )
        if not channel_match:
            channel_match = re.search(
                r'href="https://www\.youtube\.com/user/[^"]+">([^<]+)</a>',
                block,
            )
        channel = channel_match.group(1).strip() if channel_match else "不明"

        date_match = re.search(r"(\d{4}/\d{2}/\d{2}\s+\d{1,2}:\d{2}:\d{2})\s+JST", block)
        if not date_match:
            continue

        results.append({
            "date_str": date_match.group(1),
            "title":    title,
            "url":      url,
            "channel":  channel,
        })

        if len(results) >= 10000:
            break

    return results


def parse_watch_history(source) -> pd.DataFrame:
    try:
        raw = _read_bytes(source)
        content = raw.decode("utf-8", errors="ignore")

        raw_records = _parse_watch_history_fast(content)
        if not raw_records:
            return _empty_watch_df()

        records = []
        for r in raw_records:
            try:
                dt = datetime.strptime(r["date_str"], "%Y/%m/%d %H:%M:%S")
            except ValueError:
                continue
            records.append({
                "datetime":  dt,
                "title":     r["title"],
                "channel":   r["channel"],
                "video_url": r["url"],
            })

        if not records:
            return _empty_watch_df()

        df = pd.DataFrame(records)
        return _add_time_columns(df, "datetime")

    except Exception as e:
        print(f"[youtube_loader] watch history parse error: {e}")
        return _empty_watch_df()


def _parse_search_history_fast(content: str) -> list:
    results = []
    blocks = content.split('class="outer-cell')

    for block in blocks[1:]:
        if "を検索しました" not in block:
            continue

        keyword_match = re.search(
            r'href="https://www\.youtube\.com/results\?search_query=[^"]+">([^<]+)</a>',
            block,
        )
        if not keyword_match:
            continue

        keyword = keyword_match.group(1).strip()

        date_match = re.search(r"(\d{4}/\d{2}/\d{2}\s+\d{1,2}:\d{2}:\d{2})\s+JST", block)
        if not date_match:
            continue

        results.append({
            "date_str": date_match.group(1),
            "keyword":  keyword,
        })

        if len(results) >= 10000:
            break

    return results


def parse_search_history(source) -> pd.DataFrame:
    try:
        raw = _read_bytes(source)
        content = raw.decode("utf-8", errors="ignore")

        raw_records = _parse_search_history_fast(content)
        if not raw_records:
            return _empty_search_df()

        records = []
        for r in raw_records:
            try:
                dt = datetime.strptime(r["date_str"], "%Y/%m/%d %H:%M:%S")
            except ValueError:
                continue
            records.append({"datetime": dt, "keyword": r["keyword"]})

        if not records:
            return _empty_search_df()

        df = pd.DataFrame(records)
        return _add_time_columns(df, "datetime")

    except Exception as e:
        print(f"[youtube_loader] search history parse error: {e}")
        return _empty_search_df()


def load_yt_sample_data() -> Tuple[pd.DataFrame, pd.DataFrame]:
    """sample_data/ ディレクトリのサンプルHTMLを読み込む。"""
    base        = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_data")
    watch_path  = os.path.join(base, "watch_sample.html")
    search_path = os.path.join(base, "search_sample.html")

    watch_df  = _empty_watch_df()
    search_df = _empty_search_df()

    if os.path.exists(watch_path):
        with open(watch_path, "rb") as f:
            watch_df = parse_watch_history(f)

    if os.path.exists(search_path):
        with open(search_path, "rb") as f:
            search_df = parse_search_history(f)

    return watch_df, search_df
