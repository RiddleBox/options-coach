"""
热键截图录入工具 — 博易云仿真交易快速记录

用法:
    python hotkey_capture.py

快捷键:
    Ctrl+Shift+O  → 截取当前活动窗口 → OCR识别 → 确认入库

依赖:
    pip install keyboard pillow pystray
"""
import os
import sys
import json
import time
import base64
import io
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from pathlib import Path

# 确保项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import VARIETIES, STRIKE_TYPES, DIRECTIONS, REFLECTION_QUESTIONS, SCREENSHOT_DIR
from database.schema import init_db, get_connection
from database.crud import add_trade

# ── 全局状态 ──
captured_image = None
captured_path = None


# ═══════════════════════════════════════════
# 截图捕获
# ═══════════════════════════════════════════
def capture_screenshot():
    """截取当前活动窗口"""
    global captured_image, captured_path
    try:
        from PIL import ImageGrab
        import win32gui
        import win32ui
        import win32con

        # 获取当前活动窗口
        hwnd = win32gui.GetForegroundWindow()
        window_title = win32gui.GetWindowText(hwnd)

        # 跳过自己
        if "HotkeyCapture" in window_title or "Tk" in window_title:
            return None, None

        # 获取窗口位置
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)

        # 截图
        img = ImageGrab.grab(bbox=(left, top, right, bottom))

        # 保存
        os.makedirs(SCREENSHOT_DIR, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(SCREENSHOT_DIR, f"boyi_{timestamp}.png")
        img.save(path)

        captured_image = img
        captured_path = path
        return img, path

    except ImportError:
        # Fallback: 全屏截图
        from PIL import ImageGrab
        img = ImageGrab.grab()
        os.makedirs(SCREENSHOT_DIR, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(SCREENSHOT_DIR, f"fullscreen_{timestamp}.png")
        img.save(path)
        captured_image = img
        captured_path = path
        return img, path


# ═══════════════════════════════════════════
# OCR 解析
# ═══════════════════════════════════════════
def ocr_analyze(image_path: str) -> dict:
    """运行 OCR 解析管线"""
    try:
        from parser.field_mapper import parse_screenshot
        return parse_screenshot(image_path)
    except Exception as e:
        return {"error": str(e), "_raw_text": ""}


# ═══════════════════════════════════════════
# 确认弹窗
# ═══════════════════════════════════════════
class ConfirmWindow:
    """截图确认 + 交易字段编辑 + 入库"""

    def __init__(self, image_path: str, ocr_result: dict):
        self.image_path = image_path
        self.ocr_result = ocr_result
        self.trade_id = None
        self.confirmed = False

        self.win = tk.Toplevel()
        self.win.title("📈 确认交易录入")
        self.win.geometry("700x650")
        self.win.attributes("-topmost", True)

        self._build_ui()

    def _build_ui(self):
        main = ttk.Frame(self.win, padding=10)
        main.pack(fill="both", expand=True)

        # 顶部：OCR结果概览
        ttk.Label(main, text="🔍 OCR识别结果", font=("", 12, "bold")).pack(anchor="w")

        raw = self.ocr_result.get("_raw_text", "无识别文本")
        confidence = self.ocr_result.get("_overall_confidence", 0)
        conf_pct = int(confidence * 100)

        info_frame = ttk.Frame(main)
        info_frame.pack(fill="x", pady=5)
        ttk.Label(info_frame, text=f"置信度: {conf_pct}%", foreground="green" if conf_pct > 60 else "orange").pack(side="left")
        ttk.Label(info_frame, text=f"窗口: {os.path.basename(self.image_path)}").pack(side="right")

        # 编辑字段
        fields = ttk.LabelFrame(main, text="交易信息（可修改）", padding=10)
        fields.pack(fill="x", pady=5)

        row1 = ttk.Frame(fields)
        row1.pack(fill="x", pady=2)
        ttk.Label(row1, text="品种", width=10).pack(side="left")
        self.var_variety = tk.StringVar(value=self.ocr_result.get("variety", "玉米"))
        cb = ttk.Combobox(row1, textvariable=self.var_variety, values=VARIETIES, width=18)
        cb.pack(side="left", padx=5)

        ttk.Label(row1, text="方向", width=8).pack(side="left", padx=(15, 0))
        self.var_direction = tk.StringVar(value=self.ocr_result.get("direction", "看涨（买call）"))
        cb2 = ttk.Combobox(row1, textvariable=self.var_direction, values=DIRECTIONS, width=18)
        cb2.pack(side="left", padx=5)

        row2 = ttk.Frame(fields)
        row2.pack(fill="x", pady=2)
        ttk.Label(row2, text="合约代码", width=10).pack(side="left")
        self.var_contract = tk.StringVar(value=self.ocr_result.get("contract_code", ""))
        ttk.Entry(row2, textvariable=self.var_contract, width=22).pack(side="left", padx=5)

        ttk.Label(row2, text="行权价", width=8).pack(side="left", padx=(15, 0))
        self.var_strike = tk.StringVar(value=self.ocr_result.get("strike_type", "虚值一档"))
        cb3 = ttk.Combobox(row2, textvariable=self.var_strike, values=STRIKE_TYPES, width=18)
        cb3.pack(side="left", padx=5)

        row3 = ttk.Frame(fields)
        row3.pack(fill="x", pady=2)
        ttk.Label(row3, text="入场权利金", width=10).pack(side="left")
        self.var_premium = tk.StringVar(value=str(self.ocr_result.get("entry_premium", "")))
        ttk.Entry(row3, textvariable=self.var_premium, width=22).pack(side="left", padx=5)

        ttk.Label(row3, text="手数", width=8).pack(side="left", padx=(15, 0))
        self.var_qty = tk.StringVar(value="1")
        ttk.Spinbox(row3, textvariable=self.var_qty, from_=1, to=100, width=18).pack(side="left", padx=5)

        row4 = ttk.Frame(fields)
        row4.pack(fill="x", pady=2)
        ttk.Label(row4, text="交易时间", width=10).pack(side="left")
        self.var_time = tk.StringVar(value=self.ocr_result.get("trade_time", datetime.now().strftime("%Y-%m-%d %H:%M")))
        ttk.Entry(row4, textvariable=self.var_time, width=22).pack(side="left", padx=5)

        ttk.Label(row4, text="情绪(1-5)", width=8).pack(side="left", padx=(15, 0))
        self.var_emotion = tk.StringVar(value="3")
        ttk.Spinbox(row4, textvariable=self.var_emotion, from_=1, to=5, width=18).pack(side="left", padx=5)

        # 入场理由
        reason_frame = ttk.LabelFrame(main, text="入场理由（必填，至少10字）", padding=5)
        reason_frame.pack(fill="x", pady=5)
        self.txt_reason = tk.Text(reason_frame, height=3, width=80)
        self.txt_reason.pack(fill="x")

        # 按钮
        btn_frame = ttk.Frame(main)
        btn_frame.pack(fill="x", pady=10)
        ttk.Button(btn_frame, text="✅ 确认入库", command=self._on_confirm).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="❌ 取消", command=self._on_cancel).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="🖼 查看截图", command=self._view_screenshot).pack(side="right", padx=5)

    def _on_confirm(self):
        reason = self.txt_reason.get("1.0", "end-1c").strip()
        if len(reason) < 10:
            messagebox.showwarning("提示", "入场理由至少需要10个字")
            return

        try:
            premium = float(self.var_premium.get()) if self.var_premium.get() else 0
        except ValueError:
            messagebox.showerror("错误", "入场权利金必须是数字")
            return

        trade_data = {
            "trade_time": self.var_time.get(),
            "variety": self.var_variety.get(),
            "contract_code": self.var_contract.get(),
            "strike_type": self.var_strike.get(),
            "direction": self.var_direction.get(),
            "entry_premium": premium,
            "exit_premium": None,
            "quantity": int(self.var_qty.get()),
            "pnl": None,
            "entry_reason": reason,
            "emotion_score": int(self.var_emotion.get()),
            "followed_task": 1,
            "screenshot_path": self.image_path,
            "source": "screenshot",
            "notes": "",
        }

        self.trade_id = add_trade(trade_data)
        self.confirmed = True
        self.win.destroy()

    def _on_cancel(self):
        self.win.destroy()

    def _view_screenshot(self):
        """用系统默认程序打开截图"""
        os.startfile(self.image_path) if hasattr(os, "startfile") else os.system(f"start {self.image_path}")


# ═══════════════════════════════════════════
# 复盘弹窗
# ═══════════════════════════════════════════
class ReflectionWindow:
    def __init__(self, trade_id: int):
        self.trade_id = trade_id
        self.current_q = 0
        self.answers = []

        self.win = tk.Toplevel()
        self.win.title(f"📋 复盘三问 (交易 #{trade_id})")
        self.win.geometry("500x350")
        self.win.attributes("-topmost", True)

        self._show_question()

    def _show_question(self):
        for w in self.win.winfo_children():
            w.destroy()

        q = REFLECTION_QUESTIONS[self.current_q]
        main = ttk.Frame(self.win, padding=15)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text=f"问题 {self.current_q + 1}/3", font=("", 10)).pack(anchor="w")
        ttk.Label(main, text=q, font=("", 11, "bold"), wraplength=450).pack(anchor="w", pady=10)

        self.txt_answer = tk.Text(main, height=5, width=55)
        self.txt_answer.pack(fill="x", pady=5)
        self.txt_answer.focus_set()

        btn_frame = ttk.Frame(main)
        btn_frame.pack(fill="x", pady=10)

        if self.current_q > 0:
            ttk.Button(btn_frame, text="← 上一题", command=self._prev).pack(side="left")

        next_text = "完成 ✅" if self.current_q == 2 else "下一题 →"
        ttk.Button(btn_frame, text=next_text, command=self._next).pack(side="right")

        ttk.Button(btn_frame, text="跳过全部", command=self._skip_all).pack(side="right", padx=5)

    def _next(self):
        answer = self.txt_answer.get("1.0", "end-1c").strip()
        if not answer:
            answer = "(跳过)"

        conn = get_connection()
        conn.execute(
            "INSERT INTO reflections (trade_id, question_number, question, answer) VALUES (?, ?, ?, ?)",
            (self.trade_id, self.current_q + 1, REFLECTION_QUESTIONS[self.current_q], answer),
        )
        conn.commit()
        conn.close()

        if self.current_q < 2:
            self.current_q += 1
            self._show_question()
        else:
            self.win.destroy()

    def _prev(self):
        if self.current_q > 0:
            self.current_q -= 1
            self._show_question()

    def _skip_all(self):
        self.win.destroy()


# ═══════════════════════════════════════════
# 主流程
# ═══════════════════════════════════════════
def on_hotkey():
    """热键触发时的处理"""
    print(f"\n{'='*50}")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 热键触发，正在截图...")

    img, path = capture_screenshot()
    if img is None:
        print("未捕获到有效窗口")
        return

    print(f"截图保存: {path}")

    # OCR 分析
    print("正在OCR识别...")
    result = ocr_analyze(path)

    if "error" in result and not result.get("_raw_text"):
        print(f"OCR失败: {result['error']}")
        return

    # 确认弹窗（需要在主线程运行）
    def _show_ui():
        root = tk.Tk()
        root.withdraw()  # 隐藏主窗口

        confirm = ConfirmWindow(path, result)
        root.wait_window(confirm.win)

        if confirm.confirmed and confirm.trade_id:
            print(f"✅ 交易已入库 (ID: {confirm.trade_id})")

            # 弹出复盘三问
            reflection = ReflectionWindow(confirm.trade_id)
            root.wait_window(reflection.win)
            print("复盘完成")
        else:
            print("已取消")

        root.destroy()

    # tkinter 必须在主线程运行
    _show_ui()


def main():
    print("=" * 50)
    print("📈 期权交易AI教练 - 热键截图工具")
    print("=" * 50)
    print(f"快捷键: Ctrl+Shift+O  → 截取当前窗口并自动分析")
    print(f"截图保存: {SCREENSHOT_DIR}")
    print(f"按 Ctrl+C 退出")
    print("=" * 50)

    # 初始化数据库
    init_db()

    # 注册热键
    try:
        import keyboard
        keyboard.add_hotkey("ctrl+shift+o", on_hotkey)
        print("✅ 热键已注册")
        print("等待中... (在博易云界面按 Ctrl+Shift+O)")
        keyboard.wait()
    except ImportError:
        print("⚠️ keyboard 库未安装，请运行: pip install keyboard")
        print("\n切换到手动模式: 每5秒检测一次...")
        print("在博易云窗口按 Ctrl+Shift+O (本模式不支持热键，仅作提示)")
        # 降级模式: 简单的轮询
        while True:
            time.sleep(60)


if __name__ == "__main__":
    main()
