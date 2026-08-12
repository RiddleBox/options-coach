"""交易记录的CRUD操作"""
from typing import Optional
from database.schema import get_connection

def add_trade(trade_data: dict) -> int:
    """新增交易记录，返回 trade_id"""
    conn = get_connection()
    sql = """INSERT INTO trades 
        (trade_time, variety, contract_code, strike_type, direction, 
         entry_premium, exit_premium, quantity, pnl, 
         entry_reason, emotion_score, followed_task, screenshot_path, source, notes)
        VALUES (:trade_time, :variety, :contract_code, :strike_type, :direction,
                :entry_premium, :exit_premium, :quantity, :pnl,
                :entry_reason, :emotion_score, :followed_task, :screenshot_path, :source, :notes)"""
    conn.execute(sql, trade_data)
    conn.commit()
    trade_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.close()
    return trade_id

def update_trade(trade_id: int, updates: dict) -> None:
    """更新交易记录字段"""
    if not updates:
        return
    conn = get_connection()
    set_clause = ", ".join(f"{k} = :{k}" for k in updates)
    updates["trade_id"] = trade_id
    conn.execute(f"UPDATE trades SET {set_clause} WHERE id = :trade_id", updates)
    conn.commit()
    conn.close()

def close_trade(trade_id: int, exit_premium: float, pnl: float) -> None:
    """平仓：填写出场权利金和盈亏"""
    update_trade(trade_id, {"exit_premium": exit_premium, "pnl": pnl, "status": "closed"})

def get_open_trades() -> list[dict]:
    """获取所有未平仓交易"""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM trades WHERE status = 'open' ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_all_trades(
    variety: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 500
) -> list[dict]:
    """按条件查询交易记录"""
    conn = get_connection()
    conditions = []
    params = {}
    if variety:
        conditions.append("variety = :variety")
        params["variety"] = variety
    if start_date:
        conditions.append("trade_time >= :start_date")
        params["start_date"] = start_date
    if end_date:
        conditions.append("trade_time <= :end_date")
        params["end_date"] = end_date
    if status:
        conditions.append("status = :status")
        params["status"] = status
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    rows = conn.execute(
        f"SELECT * FROM trades {where} ORDER BY created_at DESC LIMIT :limit",
        {**params, "limit": limit}
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_trade_by_id(trade_id: int) -> Optional[dict]:
    conn = get_connection()
    row = conn.execute("SELECT * FROM trades WHERE id = ?", (trade_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def delete_trade(trade_id: int) -> None:
    conn = get_connection()
    conn.execute("DELETE FROM trades WHERE id = ?", (trade_id,))
    conn.commit()
    conn.close()
