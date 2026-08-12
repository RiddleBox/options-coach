"""OCR结果 → 交易字段映射引擎

策略：
1. 先用规则匹配提取字段（品种、方向、行权价、权利金、时间等）
2. 规则匹配失败的字段，调用 DeepSeek LLM 进行语义理解
3. 返回置信度评分，低于阈值的标记为"需人工确认"
"""
import re
import logging
from typing import Optional
from openai import OpenAI
from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL

logger = logging.getLogger(__name__)

# ── 规则匹配层 ──

# 品种关键词（从博易云截图常见代码映射）
VARIETY_MAP = {
    "玉米": "玉米", "C": "玉米", "c": "玉米",
    "豆粕": "豆粕", "M": "豆粕", "m": "豆粕",
    "螺纹": "螺纹钢", "螺纹钢": "螺纹钢", "RB": "螺纹钢", "rb": "螺纹钢",
    "铁矿": "铁矿石", "铁矿石": "铁矿石", "I": "铁矿石", "i": "铁矿石",
    "白糖": "白糖", "SR": "白糖", "sr": "白糖",
    "棉花": "棉花", "CF": "棉花", "cf": "棉花",
    "PTA": "PTA", "TA": "PTA", "ta": "PTA",
    "甲醇": "甲醇", "MA": "甲醇", "ma": "甲醇",
}

DIRECTION_KEYWORDS = {
    "看涨": ["买入", "买", "多", "开多", "买入开仓", "BUY", "call", "Call"],
    "看跌": ["卖出", "卖", "空", "开空", "卖出开仓", "SELL", "put", "Put"],
}

STRIKE_PATTERNS = [
    (re.compile(r"虚值.档"), None),  # 匹配"虚值一档"等
    (re.compile(r"平值"), None),
    (re.compile(r"实值.档"), None),
]

def _find_variety(text: str) -> Optional[str]:
    for key, name in VARIETY_MAP.items():
        if key in text:
            return name
    return None

def _find_direction(text: str) -> Optional[str]:
    for direction, keywords in DIRECTION_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                return direction
    return None

def _find_strike_type(text: str) -> Optional[str]:
    for pattern, _ in STRIKE_PATTERNS:
        m = pattern.search(text)
        if m:
            return m.group()
    return None

def _find_contract_code(text: str) -> Optional[str]:
    # 合约代码格式: 字母+数字+[-C/P]-行权价，如 c2509-C-3600
    patterns = [
        re.compile(r"([a-zA-Z]+)(\d{3,4})\s*[-_]\s*([CP])\s*[-_]\s*(\d+)", re.IGNORECASE),
        re.compile(r"([a-zA-Z]+)(\d{3,4})\s*([CP])\s*(\d+)", re.IGNORECASE),
    ]
    for p in patterns:
        m = p.search(text)
        if m:
            return m.group()
    return None

def _find_premium(text: str) -> Optional[float]:
    # 权利金通常在 30-1000 之间（商品期权）
    nums = re.findall(r"(\d+\.?\d*)", text)
    for n in nums:
        val = float(n)
        if 10 < val < 5000:
            return val
    return None

def _find_datetime(text: str) -> Optional[str]:
    patterns = [
        re.compile(r"(\d{4}[-/]\d{2}[-/]\d{2})\s*(\d{2}:\d{2}(:\d{2})?)"),
        re.compile(r"(\d{2}[-/]\d{2})\s*(\d{2}:\d{2})"),
    ]
    for p in patterns:
        m = p.search(text)
        if m:
            return f"{m.group(1)} {m.group(2)}" if len(m.groups()) >= 2 else m.group(1)
    return None


def rule_based_parse(text_lines: list[str]) -> dict:
    """
    从OCR文本行中按规则提取交易字段
    返回: {field: value, ..., _confidence: {field: 0-1}}
    """
    combined = "\n".join(text_lines) if isinstance(text_lines, list) else text_lines
    result = {}
    confidence = {}

    # 品种
    v = _find_variety(combined)
    result["variety"] = v or ""
    confidence["variety"] = 0.9 if v else 0.0

    # 方向
    d = _find_direction(combined)
    result["direction"] = d or ""
    confidence["direction"] = 0.85 if d else 0.0

    # 合约代码
    cc = _find_contract_code(combined)
    result["contract_code"] = cc or ""
    confidence["contract_code"] = 0.9 if cc else 0.0

    # 行权价类型
    st = _find_strike_type(combined)
    result["strike_type"] = st or "虚值一档"
    confidence["strike_type"] = 0.8 if st else 0.3  # 默认虚值一档

    # 权利金
    prem = _find_premium(combined)
    result["entry_premium"] = prem
    confidence["entry_premium"] = 0.7 if prem else 0.0

    # 时间
    dt = _find_datetime(combined)
    result["trade_time"] = dt or ""
    confidence["trade_time"] = 0.8 if dt else 0.0

    # 整体置信度
    filled = sum(1 for v in result.values() if v)
    result["_confidence"] = {k: v for k, v in confidence.items()}
    result["_overall_confidence"] = filled / max(len(result) - 1, 1)  # 减掉 _confidence 自己
    result["_raw_text"] = combined

    return result


def llm_parse_screenshot(raw_text: str) -> dict:
    """
    将OCR原始文本发送给DeepSeek进行语义理解和字段提取。
    这是规则匹配失败时的兜底方案。
    """
    if not DEEPSEEK_API_KEY:
        return {"error": "DeepSeek API Key 未配置"}

    client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)

    prompt = f"""你是期货期权交易数据提取助手。从以下OCR识别的交易软件截图中提取交易信息。

OCR文本：
{raw_text}

请以JSON格式返回以下字段（无法确定的字段填null）：
{{
  "trade_time": "交易时间 (YYYY-MM-DD HH:MM)",
  "variety": "品种 (玉米/豆粕/螺纹钢/铁矿石/白糖/棉花/PTA/甲醇)",
  "contract_code": "合约代码 (如 c2509-C-3600)",
  "direction": "看涨（买call）或 看跌（买put）",
  "entry_premium": 入场权利金（数字，元/吨）,
  "quantity": 手数（数字，默认1）,
  "strike_type": "行权价类型 (虚值一档/虚值二档/平值/实值一档/实值二档)"
}}

只返回JSON，不要其他内容。"""

    try:
        response = client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=500,
        )
        import json
        content = response.choices[0].message.content.strip()
        # 清理可能的markdown包裹
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        return json.loads(content)
    except Exception as e:
        logger.error(f"LLM解析失败: {e}")
        return {"error": str(e)}


def parse_screenshot(image_path: str) -> dict:
    """
    截图解析主流程：
    1. PaddleOCR 提取文字
    2. 规则匹配
    3. 低置信度字段 → LLM兜底
    返回完整的交易字段 dict
    """
    from parser.ocr_engine import extract_text_from_image

    ocr_items = extract_text_from_image(image_path)
    if not ocr_items:
        return {"error": "OCR未识别到任何文字", "_raw_text": ""}

    lines = []
    # 按行聚合
    ocr_items.sort(key=lambda i: (i["y"], i["x"]))
    current_y = None
    current_line = []
    for item in ocr_items:
        if current_y is None or abs(item["y"] - current_y) < 20:
            current_line.append(item["text"])
            current_y = current_y or item["y"]
        else:
            lines.append(" ".join(current_line))
            current_line = [item["text"]]
            current_y = item["y"]
    if current_line:
        lines.append(" ".join(current_line))

    raw_text = "\n".join(lines)

    # 规则匹配
    result = rule_based_parse(lines)

    # 低置信度兜底（缺少品种或方向等核心字段）
    low_confidence_fields = [
        k for k, v in result.get("_confidence", {}).items()
        if v < 0.5
    ]
    if low_confidence_fields and DEEPSEEK_API_KEY:
        llm_result = llm_parse_screenshot(raw_text)
        if "error" not in llm_result:
            for field in low_confidence_fields:
                if llm_result.get(field):
                    result[field] = llm_result[field]
                    result["_confidence"][field] = 0.7  # LLM结果标记为中等置信度

    return result
