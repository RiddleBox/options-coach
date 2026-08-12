"""AI周报生成器 — 调用DeepSeek API"""
import json
from openai import OpenAI
from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL
from analyzer.stats import get_weekly_summary
from database.schema import get_connection

COACH_PROMPT = """你是一个期货期权交易教练。你的学员是期权新手，正在通过模拟交易学习商品期权（玉米、豆粕等）。

以下是学员本周的交易数据和统计分析。请作为教练进行分析：

## 本周数据
{stats_text}

## 分析要求
1. **亏损共同特征**：学员的亏损交易有什么共同特征？（从入场理由、品种、情绪、行权价等维度分析）
2. **最佳表现场景**：学员在什么情况下表现最好？
3. **3条具体改进建议**：给出下周可执行的具体建议（不要笼统的"控制情绪"，要有具体动作）

## 输出格式
请以Markdown输出，包含以下章节：
### 📊 本周概况
### 🔍 亏损归因
### ✅ 最佳实践
### 💡 下周建议（3条）
"""

def generate_weekly_report(week_number: int) -> dict:
    """生成AI周报"""
    if not DEEPSEEK_API_KEY:
        return {"error": "DeepSeek API Key 未配置，请在.env中设置 DEEPSEEK_API_KEY"}

    summary = get_weekly_summary()
    if summary["total_trades"] == 0:
        return {"error": "本周暂无交易记录"}

    # 格式化统计数据
    stats_text = f"""
总交易：{summary['basic_stats']['total']}笔
盈利：{summary['basic_stats']['wins']}笔 | 亏损：{summary['basic_stats']['losses']}笔
胜率：{summary['basic_stats']['win_rate']}%
总盈亏：{summary['basic_stats']['total_pnl']}元
盈亏比：{summary['basic_stats']['profit_factor']}
最大连续亏损：{summary['basic_stats']['max_consecutive_losses']}次

按品种分析：
{json.dumps(summary.get('variety_stats', []), ensure_ascii=False, indent=2)}

按入场理由分析：
{json.dumps(summary.get('reason_stats', []), ensure_ascii=False, indent=2)}

按情绪分段分析：
{json.dumps(summary.get('emotion_stats', []), ensure_ascii=False, indent=2)}
"""

    client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)
    try:
        response = client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": "你是一个专业、直率、有用的交易教练。"},
                {"role": "user", "content": COACH_PROMPT.format(stats_text=stats_text)}
            ],
            temperature=0.7,
            max_tokens=2000,
        )
        report_text = response.choices[0].message.content
    except Exception as e:
        return {"error": f"AI报告生成失败: {e}"}

    # 保存到数据库
    conn = get_connection()
    existing = conn.execute(
        "SELECT id FROM weekly_reports WHERE week_number = ? AND year = ?",
        (week_number, 2026)
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE weekly_reports SET raw_stats=?, ai_report=?, created_at=CURRENT_TIMESTAMP WHERE id=?",
            (json.dumps(summary, ensure_ascii=False), report_text, existing["id"])
        )
    else:
        conn.execute(
            "INSERT INTO weekly_reports (week_number, year, raw_stats, ai_report) VALUES (?, ?, ?, ?)",
            (week_number, 2026, json.dumps(summary, ensure_ascii=False), report_text)
        )
    conn.commit()
    conn.close()

    return {
        "week_number": week_number,
        "summary": summary,
        "report": report_text,
        "timestamp": summary.get("week_range", ""),
    }
