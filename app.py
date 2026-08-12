"""
期权交易AI教练系统 — Streamlit主入口

运行: streamlit run app.py
"""
import streamlit as st
import sys
import os
from datetime import datetime, timedelta

# 确保项目路径在 sys.path 中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database.schema import init_db, get_connection
from database.crud import add_trade, get_all_trades, get_trade_by_id, close_trade, delete_trade
from config import (
    VARIETIES, STRIKE_TYPES, DIRECTIONS,
    REFLECTION_QUESTIONS, TRAINING_PHASES,
    DEEPSEEK_API_KEY
)
from engine.task_engine import (
    get_current_phase, get_phase_info, get_active_task,
    create_week_task, get_task_progress, get_current_week
)
from analyzer.stats import (
    get_trades_df, get_basic_stats, get_cross_analysis,
    get_emotion_analysis, get_pnl_curve, get_weekly_summary
)
from coach.weekly_report import generate_weekly_report
from coach.convergence import auto_converge, get_convergence_timeline
from onboarding.knowledge import (
    get_cards, get_onboarding_complete, mark_onboarding_complete,
)
from coach.system_builder import (
    extract_personal_system, compare_with_specimen,
    generate_dimension_suggestions,
)
from specimens.loader import (
    load_specimens, get_specimen_names, get_dimension_ids,
    STANDARD_DIMENSIONS, import_from_text,
)

# ── 页面配置 ──
st.set_page_config(
    page_title="期权交易AI教练",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── 初始化数据库 ──
init_db()

# ── 新手引导检测 ──
show_onboarding = not get_onboarding_complete()

if show_onboarding:
    st.title("👋 欢迎来到期权交易AI教练")
    st.subheader("先花3分钟了解期权基础概念，然后开始第一笔交易。")

    st.markdown("---")
    cards = get_cards(0)
    for i, card in enumerate(cards):
        with st.container(border=True):
            st.markdown(f"### {card.icon} {i+1}. {card.title}")
            st.markdown(card.content)
            if card.tip:
                st.info(f"💡 {card.tip}")

    st.markdown("---")
    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        if st.button("✅ 我明白了，开始交易", type="primary", use_container_width=True):
            mark_onboarding_complete()
            # 自动创建第一周任务
            from engine.task_engine import create_week_task
            create_week_task(1)
            st.rerun()
    with col_btn2:
        st.button("📖 稍后再看", use_container_width=True, on_click=mark_onboarding_complete)

    st.stop()

# ── 侧边栏导航 ──
st.sidebar.title("📈 期权交易AI教练")

# 检查API配置
if not DEEPSEEK_API_KEY:
    st.sidebar.warning("⚠️ DeepSeek API Key 未配置，AI功能不可用")

page = st.sidebar.radio(
    "导航",
    ["📝 交易录入", "📊 仪表盘", "📖 知识卡片", "🎯 训练任务", "📋 交易记录", "🤖 AI周报", "🔍 收敛建议", "🔧 系统构建"],
)

# ── 当前任务状态条 ──
task = get_active_task()
if task:
    progress = get_task_progress(task["id"])
    st.sidebar.metric(
        f"🎯 当前任务: 第{task['week_number']}周",
        f"已完成 {progress['completed']}/{progress['total']} 笔",
        delta=f"还差 {max(0, progress['total'] - progress['completed'])} 笔"
    )
else:
    if st.sidebar.button("🚀 开始训练", type="primary", use_container_width=True):
        week = get_current_week()
        if week == 0:
            week = 1
        create_week_task(week)
        st.rerun()

st.sidebar.divider()
st.sidebar.caption(f"当前阶段: 阶段{get_current_phase()} · {TRAINING_PHASES[get_current_phase()]['name']}")


# ═══════════════════════════════════════════
# 📝 交易录入
# ═══════════════════════════════════════════
if page == "📝 交易录入":
    st.header("📝 交易录入")

    tab1, tab2 = st.tabs(["📸 截图导入", "✍️ 手动录入"])

    # ── Tab 1: 截图导入 ──
    with tab1:
        st.subheader("上传博易云仿真截图")
        uploaded = st.file_uploader(
            "截图（支持PNG/JPG）",
            type=["png", "jpg", "jpeg"],
            key="screenshot_uploader",
        )

        if uploaded:
            # 保存截图
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            screenshot_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "data", "screenshots",
                f"{timestamp}_{uploaded.name}"
            )
            os.makedirs(os.path.dirname(screenshot_path), exist_ok=True)
            with open(screenshot_path, "wb") as f:
                f.write(uploaded.getbuffer())

            # 显示截图
            st.image(uploaded, caption="已上传截图", use_container_width=True)

            # OCR解析
            with st.spinner("🔍 PaddleOCR正在识别..."):
                from parser.field_mapper import parse_screenshot
                parsed = parse_screenshot(screenshot_path)

            if "error" in parsed and not parsed.get("_raw_text"):
                st.error(f"OCR识别失败: {parsed['error']}")
            else:
                st.success("✅ 识别完成，请确认以下字段：")

                # 显示置信度
                if parsed.get("_confidence"):
                    conf = parsed["_confidence"]
                    low_fields = [k for k, v in conf.items() if v < 0.5]
                    if low_fields:
                        st.warning(f"⚠️ 以下字段置信度较低，请人工核对：{', '.join(low_fields)}")

                # 确认/修正表单
                col1, col2, col3 = st.columns(3)
                with col1:
                    variety = st.selectbox(
                        "品种", VARIETIES,
                        index=VARIETIES.index(parsed.get("variety", "玉米")) if parsed.get("variety") in VARIETIES else 0
                    )
                    direction = st.selectbox(
                        "方向", DIRECTIONS,
                        index=0 if parsed.get("direction", "").startswith("看涨") else 1
                    )
                    strike_type = st.selectbox(
                        "行权价类型", STRIKE_TYPES,
                        index=STRIKE_TYPES.index(parsed.get("strike_type", "虚值一档")) if parsed.get("strike_type") in STRIKE_TYPES else 0
                    )
                with col2:
                    contract_code = st.text_input("合约代码", value=parsed.get("contract_code", ""))
                    entry_premium = st.number_input(
                        "入场权利金（元）",
                        value=float(parsed.get("entry_premium", 0)) if parsed.get("entry_premium") else 0.0,
                        min_value=0.0, step=10.0
                    )
                    quantity = st.number_input("手数", value=1, min_value=1, max_value=100)
                with col3:
                    trade_time = st.text_input(
                        "交易时间",
                        value=parsed.get("trade_time", datetime.now().strftime("%Y-%m-%d %H:%M"))
                    )
                    emotion_score = st.slider("情绪评分", 1, 5, 3)

                entry_reason = st.text_area("入场理由（必填，至少10字）", value="")

                col_btn, col_skip = st.columns([1, 3])
                with col_btn:
                    if st.button("💾 确认录入", type="primary", use_container_width=True):
                        if not entry_reason or len(entry_reason) < 10:
                            st.error("入场理由至少需要10个字")
                        else:
                            trade_id = add_trade({
                                "trade_time": trade_time,
                                "variety": variety,
                                "contract_code": contract_code,
                                "strike_type": strike_type,
                                "direction": direction,
                                "entry_premium": entry_premium,
                                "exit_premium": None,
                                "quantity": quantity,
                                "pnl": None,
                                "entry_reason": entry_reason,
                                "emotion_score": emotion_score,
                                "followed_task": 1 if task else 0,
                                "screenshot_path": screenshot_path,
                                "source": "screenshot",
                                "notes": "",
                            })
                            st.session_state["new_trade_id"] = trade_id
                            st.session_state["reflection_step"] = 1
                            st.success(f"交易已录入 (ID: {trade_id})")
                            st.rerun()

        # 复盘三问（交易录入后自动弹出）
        if "new_trade_id" in st.session_state and "reflection_step" in st.session_state:
            trade_id = st.session_state["new_trade_id"]
            step = st.session_state["reflection_step"]

            st.divider()
            st.subheader(f"📋 复盘三问 (交易 #{trade_id})")

            if step <= 3:
                q = REFLECTION_QUESTIONS[step - 1]
                st.markdown(f"**问题 {step}：{q}**")
                answer = st.text_area("你的回答", key=f"reflection_{step}")

                col_next, col_skip_all = st.columns([1, 2])
                with col_next:
                    if st.button("保存并继续 →" if step < 3 else "完成复盘 ✅", key=f"btn_ref_{step}"):
                        if answer.strip():
                            conn = get_connection()
                            conn.execute(
                                "INSERT INTO reflections (trade_id, question_number, question, answer) VALUES (?, ?, ?, ?)",
                                (trade_id, step, q, answer)
                            )
                            conn.commit()
                            conn.close()
                            if step < 3:
                                st.session_state["reflection_step"] = step + 1
                            else:
                                del st.session_state["new_trade_id"]
                                del st.session_state["reflection_step"]
                                st.balloons()
                            st.rerun()
                        else:
                            st.warning("请填写回答")

    # ── Tab 2: 手动录入 ──
    with tab2:
        st.subheader("手动录入交易")

        col1, col2, col3 = st.columns(3)
        with col1:
            variety = st.selectbox("品种", VARIETIES, key="man_variety")
            direction = st.selectbox("方向", DIRECTIONS, key="man_direction")
            strike_type = st.selectbox("行权价类型", STRIKE_TYPES, key="man_strike")
        with col2:
            contract_code = st.text_input("合约代码", key="man_contract")
            entry_premium = st.number_input("入场权利金（元）", min_value=0.0, step=10.0, key="man_premium")
            quantity = st.number_input("手数", value=1, min_value=1, key="man_qty")
        with col3:
            trade_time = st.text_input("交易时间", value=datetime.now().strftime("%Y-%m-%d %H:%M"), key="man_time")
            emotion_score = st.slider("情绪评分", 1, 5, 3, key="man_emotion")

        entry_reason = st.text_area("入场理由（必填，至少10字）", key="man_reason")

        if st.button("💾 手动录入", type="primary"):
            if not entry_reason or len(entry_reason) < 10:
                st.error("入场理由至少需要10个字")
            else:
                trade_id = add_trade({
                    "trade_time": trade_time,
                    "variety": variety,
                    "contract_code": contract_code,
                    "strike_type": strike_type,
                    "direction": direction,
                    "entry_premium": entry_premium,
                    "exit_premium": None,
                    "quantity": quantity,
                    "pnl": None,
                    "entry_reason": entry_reason,
                    "emotion_score": emotion_score,
                    "followed_task": 1 if task else 0,
                    "screenshot_path": None,
                    "source": "manual",
                    "notes": "",
                })
                st.session_state["new_trade_id"] = trade_id
                st.session_state["reflection_step"] = 1
                st.success(f"交易已录入 (ID: {trade_id})")
                st.rerun()


# ═══════════════════════════════════════════
# 📊 仪表盘
# ═══════════════════════════════════════════
elif page == "📊 仪表盘":
    st.header("📊 统计分析仪表盘")

    # 时间筛选
    col_filter1, col_filter2, col_filter3 = st.columns(3)
    with col_filter1:
        time_range = st.selectbox("时间范围", ["本周", "本月", "全部"])
    with col_filter2:
        df_all = get_trades_df()
        if not df_all.empty:
            all_varieties = ["全部"] + sorted(df_all["variety"].unique().tolist())
        else:
            all_varieties = ["全部"]
        variety_filter = st.selectbox("品种筛选", all_varieties)
    with col_filter3:
        status_filter = st.selectbox("状态", ["全部", "持仓中", "已平仓"])

    # 数据过滤
    today = datetime.now()
    start = None
    if time_range == "本周":
        start = (today - timedelta(days=today.weekday())).strftime("%Y-%m-%d")
    elif time_range == "本月":
        start = today.strftime("%Y-%m-01")

    end = today.strftime("%Y-%m-%d")
    df = get_trades_df(start_date=start, end_date=end)

    if variety_filter != "全部":
        df = df[df["variety"] == variety_filter]
    if status_filter == "持仓中":
        df = df[df["status"] == "open"]
    elif status_filter == "已平仓":
        df = df[df["status"] == "closed"]

    if df.empty:
        st.info("暂无符合条件的交易记录。先去录入几笔吧！")
        st.stop()

    # ── 基础指标卡片 ──
    stats = get_basic_stats(df)
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    with col1:
        st.metric("总交易", stats["total"])
    with col2:
        st.metric("胜率", f"{stats['win_rate']}%")
    with col3:
        st.metric("盈亏比", stats["profit_factor"] or "N/A")
    with col4:
        st.metric("总盈亏", f"¥{stats['total_pnl']}")
    with col5:
        st.metric("均笔盈亏", f"¥{stats['avg_pnl']}")
    with col6:
        st.metric("最大连亏", stats["max_consecutive_losses"], delta=f"-{stats['max_consecutive_losses']}" if stats["max_consecutive_losses"] else None, delta_color="inverse")

    st.divider()

    # ── 图表区 ──
    import plotly.express as px

    col_chart1, col_chart2 = st.columns(2)

    with col_chart1:
        # 按品种胜率
        st.subheader("按品种：胜率对比")
        variety_stats = get_cross_analysis(df[df["status"] == "closed"] if status_filter != "持仓中" else df, "variety")
        if not variety_stats.empty:
            fig = px.bar(
                variety_stats, x="variety", y="win_rate", color="variety",
                title="各品种胜率 (%)", text="win_rate",
            )
            fig.update_traces(texttemplate="%{text}%", textposition="outside")
            fig.update_layout(showlegend=False, height=350)
            st.plotly_chart(fig, use_container_width=True)

    with col_chart2:
        # 按入场理由胜率
        st.subheader("按入场理由：胜率对比")
        if "entry_reason" in df.columns and df["entry_reason"].notna().any():
            reason_stats = get_cross_analysis(df[df["status"] == "closed"] if status_filter != "持仓中" else df, "entry_reason")
            if not reason_stats.empty:
                fig = px.bar(
                    reason_stats.head(8), x="entry_reason", y="win_rate", color="entry_reason",
                    title="各入场理由胜率 (%)", text="win_rate",
                )
                fig.update_traces(texttemplate="%{text}%", textposition="outside")
                fig.update_layout(showlegend=False, height=350)
                st.plotly_chart(fig, use_container_width=True)

    col_chart3, col_chart4 = st.columns(2)

    with col_chart3:
        # 情绪分段
        if "emotion_score" in df.columns and df["emotion_score"].notna().any():
            st.subheader("按情绪：胜率对比")
            emotion_stats = get_emotion_analysis(df)
            if not emotion_stats.empty:
                fig = px.bar(
                    emotion_stats, x="emotion_segment", y="win_rate", color="emotion_segment",
                    title="情绪分段胜率 (%)", text="win_rate",
                    color_discrete_map={"冷静 (1-2)": "green", "中性 (3)": "orange", "冲动 (4-5)": "red"}
                )
                fig.update_traces(texttemplate="%{text}%", textposition="outside")
                fig.update_layout(showlegend=False, height=350)
                st.plotly_chart(fig, use_container_width=True)

    with col_chart4:
        # 盈亏曲线
        closed_df = df[df["status"] == "closed"] if status_filter != "持仓中" else df
        if not closed_df.empty:
            st.subheader("累计盈亏曲线")
            pnl_curve = get_pnl_curve(closed_df)
            if not pnl_curve.empty:
                fig = px.line(
                    pnl_curve, x="trade_date", y="cumulative_pnl",
                    title="每日累计盈亏 (¥)", markers=True,
                )
                fig.add_hline(y=0, line_dash="dash", line_color="gray")
                fig.update_layout(height=350)
                st.plotly_chart(fig, use_container_width=True)


# ═══════════════════════════════════════════
# 📖 知识卡片
# ═══════════════════════════════════════════
elif page == "📖 知识卡片":
    st.header("📖 知识卡片")

    current_phase = get_current_phase()

    tab_l1, tab_l3 = st.tabs(["🟢 入门基础 (期权是什么)", "📈 阶段知识 (做任务时学)"])

    with tab_l1:
        for card in get_cards(0):
            with st.expander(f"{card.icon} {card.title}", expanded=False):
                st.markdown(card.content)
                if card.tip:
                    st.info(f"💡 {card.tip}")

    with tab_l3:
        phases_available = [1, 2, 3, 4, 5]
        selected_phase = st.selectbox(
            "查看哪个阶段的知识？",
            phases_available,
            index=min(current_phase - 1, 4) if current_phase > 0 else 0,
            format_func=lambda p: f"阶段{p}" + (f"·{['固定品种','自由行权价','双品种切换','止盈止损训练','进阶系统构建'][p-1]}" if p <= 5 else "") + (" ← 当前" if p == current_phase else "")
        )
        cards = get_cards(selected_phase)
        if cards:
            for card in cards:
                with st.container(border=True):
                    st.markdown(f"### {card.icon} {card.title}")
                    st.markdown(card.content)
                    if card.tip:
                        st.info(f"💡 {card.tip}")
        else:
            st.info("该阶段暂无知识卡片")


# ═══════════════════════════════════════════
# 🎯 训练任务
# ═══════════════════════════════════════════
elif page == "🎯 训练任务":
    st.header("🎯 训练任务")

    phase = get_current_phase()
    info = get_phase_info(phase)
    if info:
        st.info(f"**当前阶段：阶段{phase} · {info['name']}** — {info['goal']}")

    # ── 阶段知识卡片 ──
    phase_cards = get_cards(phase)
    if phase_cards:
        with st.expander(f"📖 阶段{phase}知识点 (做任务前先看看)", expanded=True):
            for card in phase_cards:
                tabs_k = st.tabs([f"{card.icon} {card.title}"])
                with tabs_k[0]:
                    st.markdown(card.content)
                    if card.tip:
                        st.success(f"💡 {card.tip}")

    # 当前任务
    if task:
        progress = get_task_progress(task["id"])
        st.subheader(f"📋 第{task['week_number']}周任务")
        st.markdown(f"**约束条件：** {task.get('description', '')}")

        col_p1, col_p2 = st.columns([3, 1])
        with col_p1:
            st.progress(min(progress["progress_pct"] / 100, 1.0), text=f"{progress['completed']}/{progress['total']} 笔")
        with col_p2:
            if progress["progress_pct"] >= 100:
                if st.button("✅ 标记完成", type="primary"):
                    from engine.task_engine import complete_task
                    complete_task(task["id"])
                    # 自动创建下周任务
                    create_week_task(task["week_number"] + 1)
                    st.rerun()
    else:
        if st.button("🚀 开始训练", type="primary"):
            week = get_current_week() or 1
            create_week_task(week)
            st.rerun()

    # 阶段概览
    st.divider()
    st.subheader("📈 训练阶段概览")
    for p, info in TRAINING_PHASES.items():
        with st.expander(f"阶段{p}：{info['name']} (第{info['weeks'][0]}-{info['weeks'][-1]}周)", expanded=(p == phase)):
            st.markdown(f"**目标**：{info['goal']}")
            rules = info["rules"]
            for k, v in rules.items():
                key_names = {
                    "variety": "品种", "varieties": "可选品种", "strike_type": "行权价",
                    "max_premium": "单笔权利金上限", "min_trades_per_week": "每周最低交易",
                    "take_profit_pct": "止盈线", "stop_loss_pct": "止损线",
                }
                st.markdown(f"- {key_names.get(k, k)}：{v}")


# ═══════════════════════════════════════════
# 📋 交易记录
# ═══════════════════════════════════════════
elif page == "📋 交易记录":
    st.header("📋 交易记录")

    trades = get_all_trades()
    if not trades:
        st.info("暂无交易记录")
        st.stop()

    # 统计筛选
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        varieties = sorted(set(t.get("variety", "未知") for t in trades))
        varieties = ["全部"] + varieties
        vf = st.selectbox("品种", varieties, key="rec_variety")
    with col_f2:
        sf = st.selectbox("状态", ["全部", "持仓中", "已平仓"], key="rec_status")

    filtered = trades
    if vf != "全部":
        filtered = [t for t in filtered if t.get("variety") == vf]
    if sf == "持仓中":
        filtered = [t for t in filtered if t.get("status") == "open"]
    elif sf == "已平仓":
        filtered = [t for t in filtered if t.get("status") == "closed"]

    st.caption(f"共 {len(filtered)} 笔交易")

    if filtered:
        import pandas as pd
        df = pd.DataFrame(filtered)
        display_cols = ["id", "trade_time", "variety", "direction", "entry_premium", "exit_premium", "pnl", "emotion_score", "status"]
        available = [c for c in display_cols if c in df.columns]
        st.dataframe(
            df[available].rename(columns={
                "id": "ID", "trade_time": "时间", "variety": "品种",
                "direction": "方向", "entry_premium": "入场权利金",
                "exit_premium": "出场权利金", "pnl": "盈亏",
                "emotion_score": "情绪", "status": "状态"
            }),
            use_container_width=True,
            hide_index=True,
        )

        # 平仓操作
        st.divider()
        st.subheader("📤 平仓操作")
        open_ids = [t["id"] for t in filtered if t.get("status") == "open"]
        if open_ids:
            close_id = st.selectbox("选择要平仓的交易ID", open_ids)
            exit_p = st.number_input("出场权利金（元）", min_value=0.0, step=10.0, key="close_p")
            if st.button("✅ 确认平仓", type="primary"):
                trade = get_trade_by_id(close_id)
                if trade:
                    pnl = (exit_p - trade["entry_premium"]) * trade.get("quantity", 1)
                    close_trade(close_id, exit_p, pnl)
                    st.success(f"已平仓！盈亏：¥{pnl}")
                    st.rerun()
        else:
            st.info("没有需要平仓的交易")


# ═══════════════════════════════════════════
# 🤖 AI周报
# ═══════════════════════════════════════════
elif page == "🤖 AI周报":
    st.header("🤖 AI教练周报")

    if not DEEPSEEK_API_KEY:
        st.error("请先在 .env 文件中配置 DEEPSEEK_API_KEY")
        st.code("DEEPSEEK_API_KEY=your-api-key-here")
        st.stop()

    week = get_current_week() or 1
    col_w1, col_w2 = st.columns([3, 1])
    with col_w1:
        week_num = st.number_input("周数", min_value=1, max_value=52, value=week)
    with col_w2:
        st.write("")
        st.write("")
        generate = st.button("🤖 生成周报", type="primary", use_container_width=True)

    # 显示已有周报
    conn = get_connection()
    existing = conn.execute(
        "SELECT * FROM weekly_reports WHERE week_number = ? ORDER BY created_at DESC LIMIT 1",
        (week_num,)
    ).fetchone()
    conn.close()

    if generate:
        with st.spinner("🤖 AI正在分析你的交易数据..."):
            result = generate_weekly_report(week_num)
        if "error" in result:
            st.error(result["error"])
        else:
            st.success("周报生成完成！")
            st.markdown(result["report"])

    elif existing:
        st.success(f"📅 第{week_num}周周报 (生成于 {existing['created_at']})")
        st.markdown(existing["ai_report"])
    else:
        st.info(f"第{week_num}周还没有生成周报，点击按钮生成")


# ═══════════════════════════════════════════
# 🔍 收敛建议
# ═══════════════════════════════════════════
elif page == "🔍 收敛建议":
    st.header("🔍 规则收敛追踪")

    if st.button("🔄 重新分析", type="secondary"):
        result = auto_converge()
        st.success(f"发现 {result['total_rules_found']} 个模式，其中 {len(result['potential_rules'])} 个潜力规则")
        st.rerun()

    rules = get_convergence_timeline()
    if not rules:
        # 自动分析
        result = auto_converge()
        rules = get_convergence_timeline()
        if not rules:
            st.info("暂无足够数据进行分析（需要至少5笔已平仓交易）。继续交易吧！")
            st.stop()

    # 分类显示
    potential = [r for r in rules if r["status"] == "潜力规则"]
    observed = [r for r in rules if r["status"] == "观察中"]

    if potential:
        st.subheader("⭐ 潜力规则（胜率>55%）")
        for r in potential:
            with st.container(border=True):
                col1, col2, col3 = st.columns([3, 1, 1])
                with col1:
                    st.markdown(f"**{r['rule_name']}**")
                    st.caption(r["rule_description"])
                with col2:
                    st.metric("胜率", f"{r['win_rate']}%")
                with col3:
                    st.metric("盈亏", f"¥{r.get('pnl_ratio', 0)}")

    if observed:
        st.subheader("🔎 观察中（胜率>50%）")
        for r in observed:
            with st.container(border=True):
                col1, col2, col3 = st.columns([3, 1, 1])
                with col1:
                    st.markdown(f"**{r['rule_name']}**")
                    st.caption(r["rule_description"])
                with col2:
                    st.metric("胜率", f"{r['win_rate']}%")
                with col3:
                    st.metric("交易数", r.get("total_trades", 0))


# ═══════════════════════════════════════════
# 🔧 系统构建
# ═══════════════════════════════════════════
elif page == "🔧 系统构建":
    st.header("🔧 交易系统构建")
    st.caption("你的系统维度从交易记录自动长出来 | 标本库提供参考选项，不提供答案")

    personal = extract_personal_system()

    tab1, tab2, tab3 = st.tabs(["📐 我的系统", "📚 标本库", "📥 导入新标本"])

    # ── Tab 1: 我的系统 ──
    with tab1:
        if personal["status"] == "insufficient_data":
            st.info(personal["message"])
        else:
            # 完成度
            st.progress(
                personal["completion_pct"] / 100,
                text=f"系统完整度: {personal['completion_pct']}% ({personal['covered_count']}/{personal['total_dimensions']} 维度)"
            )

            dims = personal["dimensions"]
            st.divider()

            # 按维度展示
            for d in STANDARD_DIMENSIONS:
                dim_id = d["id"]
                dim_data = dims.get(dim_id, {})
                has_value = dim_data.get("rule") is not None

                with st.container(border=True):
                    col1, col2, col3 = st.columns([3, 5, 1])
                    with col1:
                        status_icon = "✅" if has_value else "⚪"
                        st.markdown(f"{d['icon']} **{d['name']}** {status_icon}")
                        st.caption(d["description"])
                    with col2:
                        if has_value:
                            st.markdown(f"**当前规则：** {dim_data['rule']}")
                            if dim_data.get("win_rate"):
                                st.caption(f"胜率: {dim_data['win_rate']}% | 来源: {dim_data['source']}")
                        else:
                            st.markdown("_尚未发现模式_")
                    with col3:
                        if not has_value and personal["total_trades"] >= 5:
                            if st.button("💡 查看参考", key=f"btn_ref_{dim_id}"):
                                st.session_state[f"suggest_{dim_id}"] = True

                    # 展开建议
                    if st.session_state.get(f"suggest_{dim_id}"):
                        st.divider()
                        st.markdown("### 💡 标本库中的参考做法")
                        from specimens.loader import get_all_dimension_values
                        values = get_all_dimension_values(dim_id)
                        if values:
                            for v in values[:8]:
                                st.markdown(f"- {v}")

                        # AI建议
                        if DEEPSEEK_API_KEY:
                            with st.spinner("🤖 生成个性化建议..."):
                                suggestion = generate_dimension_suggestions(personal, dim_id)
                            st.markdown(suggestion)

                        if st.button("关闭", key=f"btn_close_{dim_id}"):
                            del st.session_state[f"suggest_{dim_id}"]
                            st.rerun()

    # ── Tab 2: 标本库 ──
    with tab2:
        specimens = load_specimens()
        if not specimens:
            st.info("标本库为空，等待AI收集经典交易系统... 你也可以在'导入新标本'页手动添加。")
        else:
            st.markdown(f"共 {len(specimens)} 个参考系统")

            # 选择标本对比
            selected = st.selectbox(
                "选择标本与你的系统对比",
                ["（不对比）"] + [s["name"] for s in specimens],
            )

            if selected != "（不对比）" and personal["status"] != "insufficient_data":
                comparison = compare_with_specimen(personal, selected)
                if "error" not in comparison:
                    st.subheader(f"📊 对比：你的系统 vs {comparison['specimen_name']}")
                    st.caption(f"来源：{comparison['specimen_source']} | {comparison['specimen_summary']}")

                    for c in comparison["comparison"]:
                        with st.container(border=True):
                            col_y, col_r = st.columns([1, 1])
                            with col_y:
                                gap_icon = "✅" if c["gap"] == "filled" else ("🟡" if c["gap"] == "partial" else "❌")
                                st.markdown(f"{gap_icon} **{c['dimension_name']}**")
                                your = c["your_value"] or "—"
                                st.caption(f"你的：{your}")
                            with col_r:
                                ref = c["ref_value"] or "—"
                                st.caption(f"{selected}：{ref}")

            # 浏览所有标本
            st.divider()
            st.subheader("📚 标本详情")
            for s in specimens:
                with st.expander(f"{s['name']} — {s.get('source', '')}"):
                    st.markdown(f"**适用市场**：{s.get('market_type', 'N/A')} | **时代**：{s.get('era', 'N/A')}")
                    st.caption(s.get("summary", ""))
                    if s.get("dimensions"):
                        dim_names = {d["id"]: d for d in STANDARD_DIMENSIONS}
                        for dim_id, dim_data in s["dimensions"].items():
                            info = dim_names.get(dim_id, {})
                            icon = info.get("icon", "•")
                            name = info.get("name", dim_id)
                            rule = dim_data.get("rule", "") if isinstance(dim_data, dict) else dim_data
                            if rule:
                                st.markdown(f"{icon} **{name}**：{rule}")

    # ── Tab 3: 导入新标本 ──
    with tab3:
        st.subheader("📥 导入新交易系统标本")
        st.markdown("从小红书/公众号/书籍中看到的交易系统，粘贴文本让AI自动提取维度。")

        source_text = st.text_area(
            "粘贴交易系统描述文本（至少50字）",
            height=200,
            placeholder="例如：海龟交易法则的核心是趋势跟踪。入场规则是价格突破20日高点做多..."
        )

        if st.button("🤖 AI提取并导入", type="primary", disabled=len(source_text) < 50):
            if not DEEPSEEK_API_KEY:
                st.error("请先配置 DeepSeek API Key")
            else:
                with st.spinner("AI正在分析并提取交易系统维度..."):
                    result = import_from_text(source_text)
                if "error" in result:
                    st.error(result["error"])
                else:
                    st.success(f"已导入：{result.get('name', '未命名系统')}")
                    st.json(result)
                    st.rerun()

        # 已有标本管理
        specimens = load_specimens()
        if specimens:
            st.divider()
            st.caption(f"当前标本库：{len(specimens)} 个系统")
            names = [s["name"] for s in specimens]
            st.markdown("\n".join(f"- {n}" for n in names))
