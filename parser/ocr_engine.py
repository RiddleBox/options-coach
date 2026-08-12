"""OCR引擎 — 多后端可切换

支持后端:
- paddleocr: PaddleOCR（CPU/GPU均可，轻量）
- unlimited_ocr: Baidu Unlimited-OCR（VLM，GPU必需，准确率最高）
"""
import logging
import os
import base64
from typing import Optional
from config import OCR_LANG, OCR_USE_GPU, OCR_BACKEND, UNLIMITED_OCR_URL, DEEPSEEK_API_KEY

logger = logging.getLogger(__name__)

# ── 后端: PaddleOCR ──
_paddle_ocr = None

def _get_paddle_ocr():
    global _paddle_ocr
    if _paddle_ocr is None:
        try:
            from paddleocr import PaddleOCR
            _paddle_ocr = PaddleOCR(
                lang=OCR_LANG,
                use_gpu=OCR_USE_GPU,
                show_log=False,
                use_angle_cls=True,
            )
            logger.info("PaddleOCR 初始化成功")
        except ImportError:
            logger.warning("PaddleOCR 未安装，请运行: pip install paddleocr")
            return None
        except Exception as e:
            logger.error(f"PaddleOCR 初始化失败: {e}")
            return None
    return _paddle_ocr

def _paddleocr_extract(image_path: str) -> list[dict]:
    ocr = _get_paddle_ocr()
    if ocr is None:
        return []
    results = ocr.ocr(image_path, cls=True)
    if not results or not results[0]:
        return []
    extracted = []
    for line in results[0]:
        bbox, (text, confidence) = line
        extracted.append({
            "text": text,
            "confidence": confidence,
            "position": bbox,
            "x": bbox[0][0],
            "y": bbox[0][1],
        })
    return extracted


# ── 后端: Baidu Unlimited-OCR (VLM) ──
def _unlimited_ocr_extract(image_path: str) -> str:
    """
    调用 Baidu Unlimited-OCR API（本地GPU服务 或 HuggingFace Inference API）。
    返回纯文本 Markdown。
    """
    import requests

    # 方式1: 本地GPU服务 (http://localhost:7860/ocr)
    if UNLIMITED_OCR_URL:
        try:
            with open(image_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode()
            resp = requests.post(
                f"{UNLIMITED_OCR_URL}/ocr",
                json={"image": img_b64},
                timeout=30,
            )
            if resp.status_code == 200:
                data = resp.json()
                return data.get("text", "") or data.get("markdown", "")
        except Exception as e:
            logger.warning(f"Unlimited-OCR 本地服务调用失败: {e}")

    # 方式2: HuggingFace Inference API（fallback）
    hf_token = os.getenv("HF_TOKEN", "")
    if hf_token:
        try:
            with open(image_path, "rb") as f:
                img_data = f.read()
            resp = requests.post(
                "https://api-inference.huggingface.co/models/baidu/Unlimited-OCR",
                headers={"Authorization": f"Bearer {hf_token}"},
                data=img_data,
                timeout=60,
            )
            if resp.status_code == 200:
                return resp.json() if isinstance(resp.json(), str) else str(resp.json())
            elif resp.status_code == 503:
                logger.info("HF模型加载中，请等待...")
        except Exception as e:
            logger.warning(f"HuggingFace API 调用失败: {e}")

    return ""


# ── 统一接口 ──
def extract_text_from_image(image_path: str) -> list[dict]:
    """
    从图片提取文字。优先使用配置的 OCR_BACKEND。
    返回: [{"text": "豆粕", "confidence": 0.98, "x": ..., "y": ...}, ...]
    """
    if OCR_BACKEND == "unlimited_ocr":
        # VLM 返回的是一整段 Markdown 文本，没有逐字坐标
        text = _unlimited_ocr_extract(image_path)
        if text:
            return [{
                "text": text,
                "confidence": 0.95,
                "position": [[0, 0], [0, 0], [0, 0], [0, 0]],
                "x": 0,
                "y": 0,
            }]
        logger.warning("Unlimited-OCR 不可用，回退到 PaddleOCR")

    # 默认: PaddleOCR
    return _paddleocr_extract(image_path)


def extract_text_plain(image_path: str) -> str:
    """提取纯文本（用于后续LLM解析）"""
    if OCR_BACKEND == "unlimited_ocr":
        text = _unlimited_ocr_extract(image_path)
        if text:
            return text

    items = extract_text_from_image(image_path)
    if not items:
        return ""

    # Unlimited-OCR 返回单条
    if len(items) == 1 and items[0]["x"] == 0 and items[0]["y"] == 0:
        return items[0]["text"]

    # PaddleOCR: 按行聚合
    items.sort(key=lambda i: (i["y"], i["x"]))
    lines = []
    current_y = None
    current_line = []
    for item in items:
        if current_y is None or abs(item["y"] - current_y) < 20:
            current_line.append(item["text"])
            current_y = current_y or item["y"]
        else:
            lines.append(" ".join(current_line))
            current_line = [item["text"]]
            current_y = item["y"]
    if current_line:
        lines.append(" ".join(current_line))
    return "\n".join(lines)
