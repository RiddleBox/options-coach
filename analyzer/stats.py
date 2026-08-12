"""统计分析引擎"""
from typing import Optional
import pandas as pd
from database.schema import get_connection
from datetime import datetime, timedelta

def get_trades_df(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    variety: Optional[str] = None
) -> pd.DataFrame:
    """获取交易记录DataFrame"""
    conn = get_connection()
    conditions = []
    params = []
    if start_date:
        conditions.append("trade_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("trade_time <= ?")
        params.append(end_date)
    if variety:
        conditions.append("variety = ?")
        params.append(variety)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    df = pd.read_sql_query(
        f"SELECT * FROM trades {where} ORDER BY created_at DESC",
        conn,
        params=params
    )
    conn.close()
    return df

def get_basic_stats(df: pd.DataFrame) -> dict:
    """基础统计"""
    total = len(df)
    if total == 0:
        return {"total": 0, "wins": 0, "losses": 0, "win_rate": 0,
                "total_pnl": 0, "avg_pnl": 0, "profit_factor": 0,
                "max_consecutive_losses": 0}

    wins = len(df[df["pnl"] > 0])
    losses = len(df[df["pnl"] < 0])
    win_rate = round(wins / total * 100, 1) if total > 0 else 0

    total_pnl = df["pnl"].sum()
    avg_pnl = round(df["pnl"].mean(), 2)

    # 盈亏比
    avg_win = df[df["pnl"] > 0]["pnl"].mean() if wins > 0 else 0
    avg_loss = abs(df[df["pnl"] < 0]["pnl"].mean()) if losses > 0 else 0
    profit_factor = round(avg_win / avg_loss, 2) if avg_loss > 0 else 0

    # 最大连续亏损
    max_consecutive = 0
    current = 0
    for pnl in df.sort_values("trade_time")["pnl"].values:
        if pnl < 0:
            current += 1
            max_consecutive = max(max_consecutive, current)
        else:
            current = 0

    return {
        "total": total,
        "wins": wins,
        "losses": losses,
        "win_rate": win_rate,
        "total_pnl": round(total_pnl, 2),
        "avg_pnl": avg_pnl,
        "profit_factor": profit_factor,
        "max_consecutive_losses": max_consecutive,
    }

def get_cross_analysis(df: pd.DataFrame, field: str) -> pd.DataFrame:
    """
    交叉分析：按指定字段分组统计胜率和盈亏
    field: 'entry_reason', 'strike_type', 'variety', 'direction'
    """
    if df.empty:
        return pd.DataFrame()

    df["is_win"] = df["pnl"] > 0
    grouped = df.groupby(field).agg(
        total=("pnl", "count"),
        wins=("is_win", "sum"),
        total_pnl=("pnl", "sum"),
        avg_pnl=("pnl", "mean"),
    ).reset_index()
    grouped["win_rate"] = round(grouped["wins"] / grouped["total"] * 100, 1)
    grouped["total_pnl"] = grouped["total_pnl"].round(2)
    grouped["avg_pnl"] = grouped["avg_pnl"].round(2)
    return grouped.sort_values("total", ascending=False)

def get_emotion_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """按情绪分段分析"""
    if df.empty or "emotion_score" not in df.columns:
        return pd.DataFrame()

    bins = [0, 2, 3, 5]
    labels = ["冷静 (1-2)", "中性 (3)", "冲动 (4-5)"]
    df["emotion_segment"] = pd.cut(df["emotion_score"], bins=bins, labels=labels)

    grouped = df.groupby("emotion_segment", observed=False).agg(
        total=("pnl", "count"),
        wins=("pnl", lambda x: (x > 0).sum()),
        total_pnl=("pnl", "sum"),
        win_rate=("pnl", lambda x: round((x > 0).sum() / len(x) * 100, 1)),
    ).reset_index()
    return grouped

def get_pnl_curve(df: pd.DataFrame) -> pd.DataFrame:
    """每日累计盈亏曲线"""
    if df.empty:
        return pd.DataFrame()
    df = df.copy()
    df["trade_date"] = pd.to_datetime(df["trade_time"]).dt.date
    daily = df.groupby("trade_date")["pnl"].sum().reset_index()
    daily["cumulative_pnl"] = daily["pnl"].cumsum()
    return daily.sort_values("trade_date")

def get_weekly_summary() -> dict:
    """本周汇总"""
    today = datetime.now()
    week_start = (today - timedelta(days=today.weekday())).strftime("%Y-%m-%d")
    week_end = (today + timedelta(days=6 - today.weekday())).strftime("%Y-%m-%d")

    df = get_trades_df(start_date=week_start, end_date=week_end)

    if df.empty:
        return {
            "week_range": f"{week_start} ~ {week_end}",
            "total_trades": 0,
            "message": "本周暂无交易记录"
        }

    stats = get_basic_stats(df)

    # 按理由分类
    reason_stats = get_cross_analysis(df, "entry_reason") if "entry_reason" in df.columns else None
    # 按品种分类
    variety_stats = get_cross_analysis(df, "variety")
    # 情绪分析
    emotion_stats = get_emotion_analysis(df)
    # 盈亏曲线
    pnl_curve = get_pnl_curve(df)

    return {
        "week_range": f"{week_start} ~ {week_end}",
        "total_trades": stats["total"],
        "basic_stats": stats,
        "reason_stats": reason_stats.to_dict("records") if reason_stats is not None else [],
        "variety_stats": variety_stats.to_dict("records"),
        "emotion_stats": emotion_stats.to_dict("records") if not emotion_stats.empty else [],
        "pnl_curve": pnl_curve.to_dict("records") if not pnl_curve.empty else [],
    }
