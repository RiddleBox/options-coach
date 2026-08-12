"""交易系统标本库 — 加载与维度提取"""
import os
import yaml
from pathlib import Path

SPECIMENS_DIR = Path(__file__).parent
SYSTEMS_FILE = SPECIMENS_DIR / "systems.yaml"

# ── 标准维度定义 ──
STANDARD_DIMENSIONS = [
    {
        "id": "entry",
        "name": "入场条件",
        "icon": "🎯",
        "description": "在什么条件下开仓？信号类型是什么？",
        "examples": ["均线金叉", "通道突破", "VCP收缩", "形态确认"],
    },
    {
        "id": "position_sizing",
        "name": "仓位管理",
        "icon": "⚖️",
        "description": "每笔交易下多少仓位？如何计算？",
        "examples": ["固定手数", "ATR波动调整", "凯利公式", "固定比例"],
    },
    {
        "id": "stop_loss",
        "name": "止损策略",
        "icon": "🛑",
        "description": "什么条件下止损？止损多大？",
        "examples": ["固定金额", "技术位止损", "时间止损", "波动率止损"],
    },
    {
        "id": "add_position",
        "name": "加仓策略",
        "icon": "📈",
        "description": "盈利时是否加仓？如何加？",
        "examples": ["金字塔加仓", "等量加仓", "不加仓", "浮盈加仓"],
    },
    {
        "id": "exit",
        "name": "出场/止盈",
        "icon": "🏁",
        "description": "什么条件下止盈出场？",
        "examples": ["目标价位", "反向信号", "跟踪止盈", "时间到期"],
    },
    {
        "id": "market_filter",
        "name": "市场环境过滤",
        "icon": "🌤️",
        "description": "在什么市场环境下才交易？什么环境休息？",
        "examples": ["趋势市场", "高波动", "牛市", "震荡市"],
    },
    {
        "id": "equity_management",
        "name": "资金曲线管理",
        "icon": "💰",
        "description": "如何控制整体风险？回撤过大时怎么办？",
        "examples": ["单日最大亏损限额", "连续亏损停手", "回撤熔断"],
    },
    {
        "id": "trade_frequency",
        "name": "交易频率",
        "icon": "⏱️",
        "description": "每天/每周交易几次？什么时间交易？",
        "examples": ["日内", "波段", "中线", "每周N笔上限"],
    },
]

def get_dimension_ids() -> list[str]:
    return [d["id"] for d in STANDARD_DIMENSIONS]

def get_dimension_info(dim_id: str) -> dict:
    for d in STANDARD_DIMENSIONS:
        if d["id"] == dim_id:
            return d
    return {}

def load_specimens() -> list[dict]:
    """加载标本库"""
    if not SYSTEMS_FILE.exists():
        return []
    with open(SYSTEMS_FILE, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not data or "systems" not in data:
        return []
    return data["systems"]

def get_specimen_names() -> list[str]:
    return [s["name"] for s in load_specimens()]

def get_specimen(name: str) -> dict:
    for s in load_specimens():
        if s["name"] == name:
            return s
    return {}

def get_all_dimension_values(dim_id: str) -> list[str]:
    """获取某个维度在所有标本中的取值（去重）"""
    values = set()
    for s in load_specimens():
        dims = s.get("dimensions", {})
        if dim_id in dims:
            v = dims[dim_id].get("rule", "")
            if v:
                values.add(v)
    return sorted(values)

def add_specimen(system: dict) -> None:
    """手动添加新标本"""
    specimens = load_specimens()
    # 检查重名
    existing_names = {s["name"] for s in specimens}
    if system["name"] in existing_names:
        # 更新已有
        for i, s in enumerate(specimens):
            if s["name"] == system["name"]:
                specimens[i] = system
                break
    else:
        specimens.append(system)

    with open(SYSTEMS_FILE, "w", encoding="utf-8") as f:
        yaml.dump({"systems": specimens}, f, allow_unicode=True, default_flow_style=False, sort_keys=False)

def import_from_text(text: str) -> dict:
    """从用户粘贴的文本中提取交易系统维度（调用DeepSeek）"""
    from openai import OpenAI
    from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL

    if not DEEPSEEK_API_KEY:
        return {"error": "DeepSeek API Key未配置"}

    prompt = f"""你是一个交易系统分析师。从以下文本中提取交易系统的维度信息。

文本：
{text[:5000]}

请以JSON格式返回（只返回JSON，不要其他内容）：
{{
  "name": "系统名称",
  "source": "来源/作者",
  "market_type": "适用市场类型",
  "summary": "一句话概述",
  "dimensions": {{
    "entry": {{"rule": "入场规则", "signals": ["信号1"]}},
    "position_sizing": {{"rule": "仓位规则", "method": "计算方法"}},
    "stop_loss": {{"rule": "止损规则", "type": "止损类型"}},
    "add_position": {{"rule": "加仓规则", "method": "加仓方式"}},
    "exit": {{"rule": "出场规则", "type": "出场类型"}},
    "market_filter": {{"rule": "市场环境规则"}},
    "equity_management": {{"rule": "资金管理规则"}},
    "trade_frequency": {{"rule": "交易频率规则"}}
  }}
}}

无法确定的字段填null。不要编造。"""

    client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)
    try:
        response = client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=2000,
        )
        content = response.choices[0].message.content.strip()
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        import json
        system = json.loads(content)
        add_specimen(system)
        return system
    except Exception as e:
        return {"error": str(e)}
