"""个人交易系统构建器 — 从交易记录中提取系统维度 + 与标本库对比"""
from database.schema import get_connection
from analyzer.stats import get_trades_df
from coach.convergence import scan_convergence_rules, get_convergence_timeline
from specimens.loader import (
    load_specimens, STANDARD_DIMENSIONS, get_dimension_ids,
    get_dimension_info, get_all_dimension_values,
)
from config import DEEPSEEK_API_KEY
import pandas as pd


def extract_personal_system() -> dict:
    """
    从交易记录 + 收敛规则中提取个人系统的当前维度。
    只基于实际交易数据，不做任何推断。
    """
    conn = get_connection()
    total_trades = conn.execute("SELECT COUNT(*) as c FROM trades").fetchone()["c"]
    closed_trades = conn.execute("SELECT COUNT(*) as c FROM trades WHERE status='closed'").fetchone()["c"]
    conn.close()

    if total_trades < 5:
        return {
            "status": "insufficient_data",
            "message": f"需要至少5笔交易才能开始构建系统（当前{total_trades}笔）",
            "dimensions": {},
        }

    df = get_trades_df()
    rules = get_convergence_timeline()

    system_dims = {}

    # 从规则中提取各维度
    for rule in rules:
        rtype = rule.get("type", "")
        rule_name = rule.get("rule_name", "")
        win_rate = rule.get("win_rate", 0)
        description = rule.get("rule_description", "")

        # 入场信号 → entry
        if "入场" in rtype or "信号" in rtype or "entry" in rtype.lower():
            if win_rate >= 50:
                system_dims["entry"] = {
                    "rule": rule_name,
                    "signals": [description],
                    "win_rate": win_rate,
                    "trades": rule.get("total_trades", 0),
                    "confidence": "high" if win_rate >= 55 else "medium",
                    "source": "交易数据收敛",
                }

        # 品种+方向 → entry相关或单独维度
        if "品种" in rtype:
            if "entry" not in system_dims:
                system_dims["entry"] = {"rule": "", "signals": []}
            system_dims["entry"].setdefault("variety_preference", []).append({
                "name": rule_name,
                "win_rate": win_rate,
            })

    # 检查已覆盖的维度
    covered = set(system_dims.keys())
    all_dims = set(get_dimension_ids())

    # 补全空维度
    for dim_id in all_dims:
        if dim_id not in system_dims:
            system_dims[dim_id] = {
                "rule": None,
                "confidence": "undefined",
                "source": "尚未发现",
            }

    return {
        "status": "growing",
        "total_trades": total_trades,
        "closed_trades": closed_trades,
        "dimensions": system_dims,
        "covered_count": len([d for d in all_dims if d in covered and system_dims.get(d, {}).get("confidence") != "undefined"]),
        "total_dimensions": len(all_dims),
        "completion_pct": round(
            len([d for d in all_dims if d in covered and system_dims.get(d, {}).get("confidence") != "undefined"])
            / len(all_dims) * 100, 1
        ),
    }


def compare_with_specimen(personal_system: dict, specimen_name: str) -> dict:
    """
    将个人系统与指定标本对比，输出维度差距。
    """
    specimen = None
    for s in load_specimens():
        if s["name"] == specimen_name:
            specimen = s
            break
    if not specimen:
        return {"error": f"未找到标本: {specimen_name}"}

    personal_dims = personal_system.get("dimensions", {})
    specimen_dims = specimen.get("dimensions", {})

    comparison = []
    for d in STANDARD_DIMENSIONS:
        dim_id = d["id"]
        your_val = personal_dims.get(dim_id, {}).get("rule")
        ref_val = specimen_dims.get(dim_id, {}).get("rule") if dim_id in specimen_dims else None
        ref_detail = specimen_dims.get(dim_id, {}) if dim_id in specimen_dims else {}

        comparison.append({
            "dimension_id": dim_id,
            "dimension_name": d["name"],
            "icon": d["icon"],
            "your_value": your_val,
            "ref_value": ref_val,
            "ref_detail": ref_detail,
            "gap": "missing" if not your_val else ("partial" if not ref_val else "filled" if your_val and ref_val else "none"),
        })

    return {
        "specimen_name": specimen["name"],
        "specimen_source": specimen.get("source", ""),
        "specimen_summary": specimen.get("summary", ""),
        "comparison": comparison,
        "gaps": [c for c in comparison if c["gap"] in ("missing", "partial")],
        "filled": [c for c in comparison if c["gap"] == "filled"],
    }


def generate_dimension_suggestions(personal_system: dict, target_dimension: str) -> str:
    """
    针对个人系统中缺失的某个维度，从标本库中收集该维度的各种做法，
    生成选项列表供用户选择，而非给出"正确答案"。
    """
    if not DEEPSEEK_API_KEY:
        return "需要配置 DeepSeek API Key 才能生成建议。"

    dim_info = get_dimension_info(target_dimension)
    values = get_all_dimension_values(target_dimension)

    if not values:
        return f"标本库中没有找到'{dim_info.get('name', target_dimension)}'维度的参考数据。"

    from openai import OpenAI
    from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL

    # 从个人系统收集上下文
    personal_context = {}
    for dim_id, dim_data in personal_system.get("dimensions", {}).items():
        if dim_data.get("rule"):
            personal_context[dim_id] = dim_data["rule"]

    prompt = f"""你是一个交易系统教练，帮助学员构建自己的交易系统。

学员的当前系统维度：
{personal_context}

学员现在要补全 **{dim_info['name']}** 维度（{dim_info['description']}）。

以下是经典交易系统中这个维度的各种做法（作为选项参考，不是标准答案）：
{chr(10).join(f'- {v}' for v in values[:10])}

请：
1. 将这些做法归类为2-3个思路方向
2. 结合学员已有的其他维度（品种偏好、入场信号等），分析哪个方向可能更适合他
3. 给学员一个"下周实验"的建议——他应该用模拟盘试什么具体规则？

输出格式：Markdown，语气像教练对学员说话，直接、不废话。"""

    client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)
    try:
        response = client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=1500,
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"生成建议失败: {e}"
