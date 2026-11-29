import datetime as dt
import json
import threading
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="冰岛群公告生成器", page_icon="🇮🇸")

# ============ 常用活动名单：直接在这里增删改 ============
ACTIVITIES = [
    "蓝冰洞探险加超级吉普车体验",
    "飞机残骸往返接驳车",
    "蓝湖温泉舒适性（含接驳）",
    "雷市出海观鲸（含接驳）",
    "雷市出海观鲸（不含接驳）",
    "雷市出发小巴极光",
    "机场大巴接机",
    "机场大巴送机",
    "专车接机",
    "专车送机",
    "天空温泉（含雷市往返接驳）",
    "英文斯奈山一日游",
    "中文斯奈山一日游",
]
TIP_PER_DAY = 8  # 司导小费：每人每天 8 欧
TOP_N = 5  # 默认展开显示的常用活动个数
DEFAULT_TOP = ACTIVITIES[:5]  # 还没有点击统计时，优先显示这几个
# ======================================================

CHOICES = ["忽略不用加入群公告", "包含", "不包含"]
COUNT_FILE = Path(__file__).with_name("usage_counts.json")


@st.cache_resource
def _count_lock():
    return threading.Lock()


def load_counts() -> dict:
    try:
        return json.loads(COUNT_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def record_click(name: str):
    """活动被选成“包含”或“不包含”时，点击次数 +1。"""
    if st.session_state.get(f"choice_{name}") == CHOICES[0]:
        return
    with _count_lock():
        counts = load_counts()
        counts[name] = counts.get(name, 0) + 1
        try:
            COUNT_FILE.write_text(json.dumps(counts, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass


def fmt_date(d: dt.date) -> str:
    return f"{d.month}月{d.day}日"


st.title("🇮🇸 冰岛群公告生成器")

# ---------- 1. 上下团日期 ----------
st.header("1. 上下团日期")
today = dt.date.today()
picked = st.date_input("请选择上团日期和下团日期（在日历上先点上团日，再点下团日）",
                       value=(today, today))
if isinstance(picked, (tuple, list)):
    start = picked[0] if len(picked) > 0 else today
    end = picked[1] if len(picked) > 1 else start
else:
    start = end = picked

# ---------- 2. 人数、天数 ----------
st.header("2. 人数和天数")
c1, c2 = st.columns(2)
people = c1.number_input("几人", min_value=1, value=2, step=1)
days = c2.number_input("几日游", min_value=1, value=(end - start).days + 1, step=1)

# ---------- 3. 上下团地址 ----------
st.header("3. 上下团地址")
pickup = st.text_input("上团地址", placeholder="例如：雷克雅未克 XX 酒店门口")
dropoff = st.text_input("下团地址", placeholder="例如：凯夫拉维克机场")

# ---------- 4. 活动 ----------
st.header("4. 活动参与情况")
if "custom" not in st.session_state:
    st.session_state.custom = []

with st.form("add_activity", clear_on_submit=True, border=False):
    f1, f2 = st.columns([4, 1], vertical_alignment="bottom")
    new_item = f1.text_input("名单里没有的活动，自己填（可以一直加）",
                             placeholder="输入活动名称后点“添加”或按回车")
    if f2.form_submit_button("➕ 添加", use_container_width=True):
        new_item = new_item.strip()
        if new_item and new_item not in ACTIVITIES and new_item not in st.session_state.custom:
            st.session_state.custom.append(new_item)

if st.session_state.custom:
    keep = st.multiselect("已添加的自填活动（点 × 可删除）",
                          st.session_state.custom, default=st.session_state.custom)
    if keep != st.session_state.custom:
        st.session_state.custom = keep
        st.rerun()

# 每次打开页面时排一次序：点击最多的 TOP_N 个直接显示，其余折叠
if "top" not in st.session_state:
    counts = load_counts()
    ranked = sorted(ACTIVITIES, key=lambda a: (-counts.get(a, 0),
                                               a not in DEFAULT_TOP,
                                               ACTIVITIES.index(a)))
    st.session_state.top = ranked[:TOP_N]
top = st.session_state.top
rest = [a for a in ACTIVITIES if a not in top]

included, excluded = [], []


def activity_box(name: str):
    with st.container(border=True):
        choice = st.radio(f"**{name}**", CHOICES, horizontal=True, key=f"choice_{name}",
                          on_change=record_click, args=(name,))
        if choice == "包含":
            a, b = st.columns(2)
            everyone = a.checkbox("全员参加", value=True, key=f"all_{name}")
            if everyone:
                included.append(f"{name}*{int(people)}")
            else:
                n = b.number_input("几人参加", min_value=1, max_value=int(people),
                                   value=1, step=1, key=f"n_{name}")
                included.append(f"{name}*{n}")
        elif choice == "不包含":
            excluded.append(name)


st.caption(f"⭐ 最常用的 {len(top)} 个活动")
for name in top + st.session_state.custom:
    activity_box(name)

if rest:
    with st.expander(f"更多活动（{len(rest)} 个，点击展开）"):
        for name in rest:
            activity_box(name)

# ---------- 5. 生成公告 ----------
tip = int(days) * TIP_PER_DAY
included_lines = [f"{k}.{item}" for k, item in enumerate(included, start=1)]
excluded_lines = [f"1.司导小费共计{int(days)}天*{TIP_PER_DAY}欧={tip}欧/人"] + [
    f"{k}.{item}" for k, item in enumerate(excluded, start=2)
]

text = f"""{fmt_date(start)}-{fmt_date(end)}冰岛{int(days)}日游
上团地址🏨：{pickup}
下团地址🏨：{dropoff}
费用包含✅：
{chr(10).join(included_lines)}
费用不含❌：
{chr(10).join(excluded_lines)}
❗️【注意】❗️：
为确保旅程顺利开展，现就以下事项进行重要提醒，请务必仔细阅读并配合执行：
1️⃣、每日行程以司导通知的集合时间为准，为了确保后续行程正常进行，请准时在司导指定地点集合。司导每日工作时间10h，个人原因迟到且导致司机工作超时者，需支付超时服务费100欧/小时。
2️⃣、每日退房时，请务必确认已归还房卡。若房卡未退还或遗失，将依据酒店相关规定进行相应赔偿。每日出发前检查随身物品、行李，避免遗漏，请自觉维护景点环境。下车请带好贵重物品和身份证件，酒店离店时带好所有物品，游览过程中注意好个人财务和人身安全。
3️⃣、冰岛酒店体量小，房源比较紧张，订房的时候只能尽量满足您的房型需求，实际房型酒店将视具体情况安排，无法百分百匹配。
4️⃣、蓝冰洞探险活动需要穿高帮护脚踝的鞋子，如不符合规定需要现场另外付钱租鞋（大概10欧）
5️⃣⚠️如酒店入住涉及到冰岛政府统一收取的city tax(城市税)，请大家把付款小票拍照发到群内，出行后全一起给大家报销。
——————————————
📍温馨提示
🕖群内管家在线时间：冰岛时间09:00–19:00。
💬非在线时间如需帮助，请直接在群内留言，看到后会尽快回复。
📞如遇紧急情况，请直接致电+354 788 3690，会有冰岛当地同事及时协助。

祝您旅途愉快，玩得开心！🇮🇸✨"""

st.header("5. 群公告")
if not pickup.strip():
    st.warning("还没填上团地址")
if not dropoff.strip():
    st.warning("还没填下团地址")
if not included:
    st.warning("还没有勾选任何“包含”的活动")
st.caption("点右上角的复制按钮，直接粘贴到微信群")
st.code(text, language=None, wrap_lines=True)
