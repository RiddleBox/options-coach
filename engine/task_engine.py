"""训练任务引擎 — 四阶段渐进式训练"""
from datetime import datetime, timedelta
from typing import Optional
from database.schema import get_connection
from config import TRAINING_PHASES

def get_current_week() -> int:
    """获取当前周数（从第一个任务开始计算）"""
    conn = get_connection()
    row = conn.execute(
        "SELECT MIN(start_date) FROM tasks WHERE start_date IS NOT NULL"
    ).fetchone()
    conn.close()
    if not row or not row[0]:
        return 0
    start = datetime.strptime(row[0][:10], "%Y-%m-%d")
    now = datetime.now()
    return (now - start).days // 7 + 1

def get_current_phase() -> int:
    week = get_current_week()
    if week == 0:
        return 1
    for phase, info in TRAINING_PHASES.items():
        if week in info["weeks"]:
            return phase
    # 超过8周，重复第4阶段
    return 4

def get_phase_info(phase: int) -> Optional[dict]:
    return TRAINING_PHASES.get(phase)

def create_week_task(week_number: int, start_date: Optional[str] = None) -> int:
    """为指定周创建训练任务"""
    phase = 0
    for p, info in TRAINING_PHASES.items():
        if week_number in info["weeks"]:
            phase = p
            break
    if phase == 0:
        phase = 4  # 超出8周默认阶段4

    info = TRAINING_PHASES[phase]
    rules = info["rules"]

    if start_date is None:
        # 自动计算：从周一开始
        today = datetime.now()
        monday = today - timedelta(days=today.weekday())
        start_date = monday.strftime("%Y-%m-%d")
        end_date = (monday + timedelta(days=7)).strftime("%Y-%m-%d")

    variety = rules.get("variety", rules.get("varieties", ["不限"])[0] if isinstance(rules.get("varieties"), list) else "不限")
    strike_type = rules.get("strike_type", "不限")
    max_premium = rules.get("max_premium", None)
    min_trades = rules.get("min_trades_per_week", 5)

    description = f"阶段{phase}·{info['name']}：{info['goal']}"
    constraints = f"品种={variety}"
    if strike_type and strike_type != "不限":
        constraints += f" | 行权价={strike_type}"
    if max_premium:
        constraints += f" | 单笔权利金≤{max_premium}元"

    conn = get_connection()
    existing = conn.execute(
        "SELECT id FROM tasks WHERE week_number = ? AND phase = ?",
        (week_number, phase)
    ).fetchone()
    if existing:
        conn.close()
        return existing[0]

    conn.execute(
        """INSERT INTO tasks (week_number, phase, description, variety, strike_type,
           max_premium, min_trades, start_date, end_date, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')""",
        (week_number, phase, description, str(variety), strike_type,
         max_premium, min_trades, start_date, end_date)
    )
    conn.commit()
    task_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.close()
    return task_id

def get_active_task() -> Optional[dict]:
    """获取当前活跃任务"""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM tasks WHERE status = 'active' ORDER BY week_number DESC LIMIT 1"
    ).fetchone()
    conn.close()
    return dict(row) if row else None

def get_task_progress(task_id: int) -> dict:
    """获取任务完成进度"""
    conn = get_connection()
    task = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if not task:
        conn.close()
        return {"total": 0, "completed": 0, "progress_pct": 0}
    task = dict(task)

    trades = conn.execute(
        "SELECT COUNT(*) as count FROM trades WHERE trade_time >= ? AND trade_time <= ?",
        (task["start_date"], task["end_date"])
    ).fetchone()
    completed = trades["count"] if trades else 0
    conn.close()

    return {
        "total": task["min_trades"],
        "completed": completed,
        "progress_pct": round(completed / task["min_trades"] * 100, 1) if task["min_trades"] else 0,
        "task": task
    }

def complete_task(task_id: int) -> None:
    conn = get_connection()
    conn.execute(
        "UPDATE tasks SET status = 'completed', completed_at = datetime('now') WHERE id = ?",
        (task_id,)
    )
    conn.commit()
    conn.close()
