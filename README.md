# 期权交易AI教练系统 (Options Trading Coach)

> AI驱动的期权交易学习辅助工具。通过截图识别+手动录入交易数据，AI教练帮你发现交易模式、收敛交易规则。

## 架构

```
截图(PaddleOCR) 或 手动录入 → SQLite → 统计分析(Plotly) → AI周报(DeepSeek) → 收敛建议
```

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置API Key
echo "DEEPSEEK_API_KEY=your-key" > .env

# 3. 初始化数据库
python database/schema.py

# 4. 启动
streamlit run app.py --server.port 8501
```

## 功能

| 模块 | 功能 |
|------|------|
| 📸 截图导入 | 上传博易云仿真截图 → PaddleOCR识别 → 确认后入库 |
| ✍️ 手动录入 | 表单式交易录入 + 自动复盘三问 |
| 📊 仪表盘 | 胜率/盈亏比/按品种/情绪交叉分析 |
| 🎯 训练任务 | 四阶段渐进式训练（品种固定→自由行权→双品种→止盈止损） |
| 🤖 AI周报 | DeepSeek分析本周交易，给出3条改进建议 |
| 🔍 收敛建议 | 自动发现高胜率模式，标记为"潜力规则" |

## 训练阶段

1. **阶段1 (1-2周)**：固定玉米+虚值一档，权利金≤300元
2. **阶段2 (3-4周)**：固定玉米，自由选择行权价
3. **阶段3 (5-6周)**：玉米/豆粕双品种切换
4. **阶段4 (7-8周)**：止盈止损纪律训练（权利金翻倍止盈/亏50%止损）

## 依赖

- Streamlit (UI)
- PaddleOCR (截图文字识别)
- Plotly (交互图表)
- DeepSeek API (AI教练分析)
- SQLite + Pandas (数据存储与分析)
