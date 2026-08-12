"""期权入门知识卡片 — L1基础概念"""
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class KnowledgeCard:
    id: str
    title: str
    icon: str
    phase: int  # 0 = 入门（首次必学）, 1-4 = 阶段解锁
    content: str
    tip: str = ""  # 一句话口诀
    related_phase: Optional[int] = None

# ── L1: 入门必学（phase=0，首次启动展示）──
CARDS_L1 = [
    KnowledgeCard(
        id="what-is-option",
        title="什么是期权？",
        icon="🎫",
        phase=0,
        content="""**期权是一张"未来的门票"。**

你花钱买一张门票，约定在未来某个时间，以某个价格买入（或卖出）一个东西。

**例子：** 玉米现在2400元/吨。你花180元买一张"一个月后以2500元买入玉米"的门票。
- 如果玉米涨到2700，你用2500买进来，赚了200，减去门票180，净赚20
- 如果玉米跌到2300，你就不要这张门票了，损失180元门票钱

**核心：期权买方最大亏损 = 门票钱（权利金），最大收益 = 理论上无限。**""",
        tip="期权 = 花钱买个选择权，不行使就不行，最多亏门票钱",
    ),
    KnowledgeCard(
        id="call-vs-put",
        title="看涨 vs 看跌",
        icon="📈",
        phase=0,
        content="""两种期权，方向相反：

**看涨期权（Call / 买call）**
你认为价格会涨 → 你买入一个"未来以低价买进"的权利
→ 涨了赚钱，跌了亏门票

**看跌期权（Put / 买put）**
你认为价格会跌 → 你买入一个"未来以高价卖出"的权利
→ 跌了赚钱，涨了亏门票

**作为买方，你永远只亏门票（权利金），不会倒贴。**""",
        tip="Call = 赌涨，Put = 赌跌，买方亏在门票",
    ),
    KnowledgeCard(
        id="strike-price",
        title="行权价是什么？虚值/平值/实值",
        icon="🎯",
        phase=0,
        content="""行权价是你约定买入/卖出的那个价格。

以玉米现价2400元/吨为例，买Call（赌涨）：

| 类型 | 行权价 | 含义 | 门票价格 |
|------|--------|------|----------|
| 虚值一档 | 2500 | 需要涨100才赚钱 | 便宜（如180元） |
| 虚值二档 | 2600 | 需要涨200才赚钱 | 更便宜（如90元） |
| 平值 | 2400 | 需要涨过现价 | 中等（如280元） |
| 实值一档 | 2300 | 已经在赚钱 | 贵（如450元） |

**新手入门：虚值一档。便宜、亏损有限、适合练习。**""",
        tip="虚值 = 便宜但需要价格动，平值 = 贵但马上有效，新手从虚一开始",
    ),
    KnowledgeCard(
        id="premium",
        title="权利金是什么？",
        icon="💰",
        phase=0,
        content="""**权利金 = 你买期权付出的门票钱。**

权利金受几个因素影响：
- **价格离行权价多远？** 越远越便宜，越近越贵
- **离到期还有多久？** 时间越长越贵（买方有更多时间等机会）
- **市场波动大吗？** 波动越大越贵（涨跌可能性大）
- **标的本身价格**：玉米贵权利金也贵

**新手怎么看？** 博易云界面直接显示权利金。买单时看数字、算总花费（权利金×手数×合约乘数）。""",
        tip="权利金 = 门票钱，虚值+近月 = 门票最便宜",
    ),
    KnowledgeCard(
        id="expiry",
        title="到期日与时间价值",
        icon="📅",
        phase=0,
        content="""每张期权都有一个到期日。到了那天，这张票就过期作废。

**商品期权规则：**
- 玉米/豆粕：到期月前一个月的第5个交易日
- 到期日之前你可以随时卖出这张票（平仓）
- 到期那天如果你不平仓，系统会自动判断是否要行权

**时间价值衰减（Theta）：**
时间越近，期权价值每天都在缩减。就像冰块在融化。
→ 买入期权 = 和时间赛跑，你需要价格在到期前动起来
→ 新手建议选距离到期还有1个月左右的期权

**近月 vs 远月：**
- 近月（1个月内）：便宜但时间紧
- 远月（2-3个月）：贵但从容""",
        tip="期权会过期，买近月便宜但要快，买远月贵但可以等",
    ),
    KnowledgeCard(
        id="trading-cost",
        title="模拟交易中的盈亏计算",
        icon="🧮",
        phase=0,
        content="""**你的盈亏 = 平仓时权利金 - 开仓时权利金**

**例子：**
- 买入看涨：权利金180元/吨
- 玉米涨了，权利金涨到250元/吨
- 平仓盈亏 = 250 - 180 = +70元/吨
- 合约乘数10吨，实际盈亏 = 70 × 10 = 700元（1手）

**关键理解：**
不需要等到期！大多数期权交易者会在到期前平仓，赚权利金差价。

**阶段4会训练你：**
- 止盈：权利金翻倍（180 → 360）就卖出
- 止损：权利金亏一半（180 → 90）就卖出""",
        tip="盈亏 = 卖出权利金 - 买入权利金，不需要等到期",
    ),
]

# ── L3: 阶段知识（phase=1-4，进入阶段时解锁）──
CARDS_L3 = {
    1: [
        KnowledgeCard(
            id="phase1-strike-depth",
            title="阶段1知识：深入理解虚值一档",
            icon="🎯",
            phase=1,
            content="""**为什么从虚值一档开始？**

1. **便宜**：单笔权利金通常100-300元，风险极小
2. **反馈快**：价格稍有波动权利金就有变化，你能快速看到盈亏
3. **习惯纪律**：固定品种+固定行权价，减少变量

**本周你要练的：**
- 只选玉米虚值一档期权
- 权利金必须≤300元
- 至少交易5笔
- 每笔记录入场理由（哪怕只写"看到均线上升"）

**虚值一档 = 离现价最近的虚值行权价。**
如果玉米现价2400，虚值Call通常是2500行权价，虚值Put是2300行权价。""",
            tip="虚一的核心：便宜、变量少、适合建立第一手感觉",
        ),
    ],
    2: [
        KnowledgeCard(
            id="phase2-strike-impact",
            title="阶段2知识：行权价如何影响盈亏",
            icon="🔀",
            phase=2,
            content="""**不同行权价的权利金和风险完全不同。**

| 行权价 | 权利金 | 风险 | 收益潜力 | 需要涨多少 |
|--------|--------|------|----------|------------|
| 虚值二档 | 90元 | 最低 | 最高倍率 | 需要大涨 |
| 虚值一档 | 180元 | 低 | 高倍率 | 需要涨一些 |
| 平值 | 280元 | 中 | 中等 | 需要涨过 |
| 实值一档 | 450元 | 高 | 低倍率 | 已经在赚 |

**本周任务：**
固定玉米，但自由选择行权价。比较不同行权价的盈亏体验，**记录你选择这个行权价的理由。**

你可能会发现：
- 虚二：便宜但容易"归零"（价格没动到位就到期了）
- 实一：贵但波动小，更像"买保险"
- 虚一：性价比最高""",
            tip="越虚越便宜也越危险，越实越贵也越稳，找到你的舒适区",
        ),
    ],
    3: [
        KnowledgeCard(
            id="phase3-cross-variety",
            title="阶段3知识：品种切换的思考框架",
            icon="🔄",
            phase=3,
            content="""**不同品种的期权行为不同。**

**玉米：**
- 波动相对温和，适合入门
- 受天气/供需/政策影响
- 虚值期权经常"归零"，适合做买方（赌方向）

**豆粕：**
- 波动比玉米大，机会和风险都放大
- 和玉米有一定相关性（同属农产品）
- 权利金比玉米贵一点

**本周任务：**
在玉米和豆粕之间自由切换。问自己：
- 我更喜欢哪个品种的节奏？
- 两个品种的胜率有差异吗？
- 今天为什么选A不选B？

**系统会自动对比：** 在仪表盘里按品种分组看胜率，数据会告诉你答案。""",
            tip="不是所有品种都适合你，数据会帮你发现自己的甜蜜点",
        ),
    ],
    4: [
        KnowledgeCard(
            id="phase4-discipline",
            title="阶段4知识：止盈止损的数学基础",
            icon="🎯",
            phase=4,
            content="""**为什么必须止损？**

假设你的胜率是40%（初学者常见水平）：
- 如果没有止损，一次大亏可能吃掉10次盈利
- 如果每次亏时只亏50%（权利金减半），赚时翻倍，你就能净赚

**算一下：**
10笔交易，每笔100元权利金
- 4笔赚钱，每笔赚100（止盈翻倍）→ +400
- 6笔亏钱，每笔亏50（止损）→ -300
- 净赚 +100

**如果不止损：**
10笔交易，4赚6亏
- 4笔赚100 → +400
- 6笔亏100 → -600
- 净亏 -200

**这是数学，不是感觉。**

**本周纪律：**
- 权利金翻倍（涨到200元）→ 平仓，不贪
- 权利金亏一半（跌到50元）→ 平仓，不扛
- 每笔都执行，不找理由""",
            tip="止损让你从'可能赚'变成'期望赚'，是盈亏比的数学游戏",
        ),
    ],
    5: [  # 完成四阶段后的持续教育
        KnowledgeCard(
            id="beyond-basics",
            title="进阶：构建你的交易系统",
            icon="🏗️",
            phase=5,
            content="""**你已经完成了基础训练。现在进入"系统构建"阶段。**

你的交易记录已经积累了一套模式。前往 🔧 系统构建 页面，你会看到：
- 系统从你的数据中提取了哪些维度（入场信号等）
- 哪些维度还是空白（止损？仓位管理？加仓策略？）
- 标本库中有14个经典系统供你参考

**下一步不是"学更多系统"，而是"把你的系统补完整"。**
逐一填补空白维度，每补一个就在模拟盘验证2周。

一个完整的交易系统包含8个维度——你已经通过4个阶段积累了入场信号和品种偏好，
现在还缺仓位管理、止损规则、出场标准、市场环境判断……""",
            tip="系统构建 = 把你的成功模式写下来，把缺失的维度补上去",
        ),
    ],
}


def get_cards(phase: int = 0) -> list[KnowledgeCard]:
    """获取指定阶段的知识卡片"""
    if phase == 0:
        return CARDS_L1
    return CARDS_L3.get(phase, [CARDS_L3[5][0]]) if phase >= 5 else CARDS_L3.get(phase, [])

def get_onboarding_complete() -> bool:
    """检查是否已完成入门学习"""
    from database.schema import get_connection
    conn = get_connection()
    row = conn.execute(
        "SELECT value FROM sqlite_master WHERE name='onboarding'"
    ).fetchone()
    if row is None:
        conn.execute("CREATE TABLE IF NOT EXISTS onboarding (key TEXT PRIMARY KEY, value TEXT)")
        conn.execute("INSERT INTO onboarding (key, value) VALUES ('completed', '0')")
        conn.commit()
    result = conn.execute("SELECT value FROM onboarding WHERE key='completed'").fetchone()
    conn.close()
    return result and result["value"] == "1"

def mark_onboarding_complete() -> None:
    from database.schema import get_connection
    conn = get_connection()
    conn.execute("CREATE TABLE IF NOT EXISTS onboarding (key TEXT PRIMARY KEY, value TEXT)")
    conn.execute("INSERT OR REPLACE INTO onboarding (key, value) VALUES ('completed', '1')")
    conn.commit()
    conn.close()
