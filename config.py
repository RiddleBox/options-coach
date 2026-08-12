"""
期权交易AI教练系统 — 配置文件
DeepSeek API key 通过环境变量 DEEPSEEK_API_KEY 或 .env 文件加载
"""
import os
from dotenv import load_dotenv

load_dotenv()

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# OCR 配置
OCR_BACKEND = os.getenv("OCR_BACKEND", "paddleocr")  # paddleocr | unlimited_ocr
OCR_LANG = "ch"
OCR_USE_GPU = os.getenv("OCR_USE_GPU", "0") == "1"

# Baidu Unlimited-OCR 本地服务地址（GPU机器上运行 local server 后的地址）
UNLIMITED_OCR_URL = os.getenv("UNLIMITED_OCR_URL", "")  # e.g. http://localhost:7860

# 数据库路径
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "options_coach.db")

# 截图存储
SCREENSHOT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "screenshots")

# 训练阶段定义
TRAINING_PHASES = {
    1: {
        "name": "固定品种+固定参数",
        "weeks": [1, 2],
        "rules": {
            "variety": "玉米",
            "strike_type": "虚值一档",
            "max_premium": 300,
            "min_trades_per_week": 5,
        },
        "goal": "熟悉单一品种的期权特性，养成记录习惯"
    },
    2: {
        "name": "固定品种+自由行权价",
        "weeks": [3, 4],
        "rules": {
            "variety": "玉米",
            "min_trades_per_week": 5,
        },
        "goal": "理解不同行权价对权利金和盈亏的影响，培养选择理由记录习惯"
    },
    3: {
        "name": "双品种切换",
        "weeks": [5, 6],
        "rules": {
            "varieties": ["玉米", "豆粕"],
            "min_trades_per_week": 5,
        },
        "goal": "跨品种对比，发现自己的品种偏好和擅长领域"
    },
    4: {
        "name": "止盈止损规则训练",
        "weeks": [7, 8],
        "rules": {
            "take_profit_pct": 100,
            "stop_loss_pct": 50,
            "min_trades_per_week": 5,
        },
        "goal": "建立纪律性出场规则，克服贪婪和恐惧"
    },
}

# 复盘三问
REFLECTION_QUESTIONS = [
    "你当时为什么入场？看到了什么信号？",
    "这笔交易前，你的情绪状态如何？（1=冷静 5=冲动）",
    "如果重来一次，你会在哪个环节做不同的决定？"
]

# 期货品种列表
VARIETIES = ["玉米", "豆粕", "螺纹钢", "铁矿石", "白糖", "棉花", "PTA", "甲醇"]

# 行权价类型
STRIKE_TYPES = ["虚值一档", "虚值二档", "平值", "实值一档", "实值二档"]

# 交易方向
DIRECTIONS = ["看涨（买call）", "看跌（买put）"]
