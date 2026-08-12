"""规则收敛追踪器 — 发现高胜率模式并标记为"潜力规则" """
from database.schema import get_connection

def scan_convergence_rules() -> list[dict]:
    """
    扫描所有已平仓交易，发现潜在的高胜率模式。
    规则：某模式下交易≥5笔且胜率>50% → 标记为潜力规则
    """
    conn = get_connection()
    trades = conn.execute(
        "SELECT * FROM trades WHERE status = 'closed' AND pnl IS NOT NULL"
    ).fetchall()
    conn.close()

    if len(trades) < 5:
        return []

    results = []

    # 按入场理由分组
    reason_groups = {}
    for t in trades:
        reason = t["entry_reason"] or "未记录"
        if reason not in reason_groups:
            reason_groups[reason] = []
        reason_groups[reason].append(t)

    for reason, group in reason_groups.items():
        if len(group) < 5:
            continue
        wins = sum(1 for t in group if t["pnl"] > 0)
        win_rate = wins / len(group) * 100
        total_pnl = sum(t["pnl"] for t in group)
        if win_rate > 50:
            results.append({
                "type": "入场信号",
                "rule_name": f"入场信号: {reason}",
                "rule_description": f"以'{reason}'为入场信号",
                "total_trades": len(group),
                "win_rate": round(win_rate, 1),
                "total_pnl": round(total_pnl, 2),
                "status": "潜力规则" if win_rate >= 55 else "观察中",
            })

    # 按品种+方向组合
    combo_groups = {}
    for t in trades:
        key = f"{t['variety']}·{t['direction']}"
        if key not in combo_groups:
            combo_groups[key] = []
        combo_groups[key].append(t)

    for key, group in combo_groups.items():
        if len(group) < 5:
            continue
        wins = sum(1 for t in group if t["pnl"] > 0)
        win_rate = wins / len(group) * 100
        if win_rate > 50:
            results.append({
                "type": "品种+方向",
                "rule_name": key,
                "rule_description": f"交易{key}",
                "total_trades": len(group),
                "win_rate": round(win_rate, 1),
                "total_pnl": round(sum(t["pnl"] for t in group), 2),
                "status": "潜力规则" if win_rate >= 55 else "观察中",
            })

    # 按胜率排序
    results.sort(key=lambda r: r["win_rate"], reverse=True)
    return results


def save_convergence_rules(rules: list[dict]) -> None:
    """将收敛规则写入数据库"""
    conn = get_connection()
    for r in rules:
        existing = conn.execute(
            "SELECT id FROM convergence_rules WHERE rule_name = ?", (r["rule_name"],)
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE convergence_rules SET win_rate=?, pnl_ratio=?, total_trades=?, status=? WHERE id=?",
                (r["win_rate"], r["total_pnl"], r["total_trades"], r["status"], existing["id"])
            )
        else:
            conn.execute(
                """INSERT INTO convergence_rules (rule_name, rule_description, win_rate, pnl_ratio, total_trades, status)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (r["rule_name"], r["rule_description"], r["win_rate"], r["total_pnl"], r["total_trades"], r["status"])
            )
    conn.commit()
    conn.close()


def get_convergence_timeline() -> list[dict]:
    """获取规则演变时间线"""
    conn = get_connection()
    rules = conn.execute(
        "SELECT * FROM convergence_rules ORDER BY win_rate DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rules]


def auto_converge() -> dict:
    """自动执行收敛分析并保存结果"""
    rules = scan_convergence_rules()
    save_convergence_rules(rules)
    return {
        "total_rules_found": len(rules),
        "potential_rules": [r for r in rules if r["status"] == "潜力规则"],
        "observed_rules": [r for r in rules if r["status"] == "观察中"],
    }
