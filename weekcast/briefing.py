"""把逐日預報整理成一份「預報報告」的骨架。

骨架來自課堂上的一週天氣預報報告(先講結論):

1. 重點摘要——把一週依「主要影響系統」分成幾個時段,各有信心度與理由
2. 現況分析——由地面到高層,每一層都寫出「對預報的意義」
3. 綜觀演變與預報理由——每個時段依 500 → 850 → 250 hPa → 水氣的順序,最後做垂直結構檢查
4. 模式比較——各模式怎麼說,以及綜合判斷與理由
5. 注意事項與劇烈天氣
6. 不確定性與替代情境、接下來要觀察什麼

這裡只做判讀與文字,不碰資料抓取與排版。所有門檻都是經驗值。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from . import precip as pt
from .analysis import SETTLED, DayForecast, DayPattern, Signal, change_thresholds, confidence_label, confidence_reasons
from .fmt import num, span
from .plain import WET, sizable, system_words
from .upper import LIFT_RANGE, PWAT_RICH, SUBTROPICAL_HIGH, UpperDay, _turn, compass, trough_passage

STABLE = {"ridge", "warm", "quiet"}  # 其餘(trough / front / cold / wet / low)是會帶來降雨的天氣系統
MAX_STAGES = 3


def label(day: str) -> str:
    d = date.fromisoformat(day)
    return f"{d.month}/{d.day}({'一二三四五六日'[d.weekday()]})"


def _span(days: list[str]) -> str:
    return label(days[0]) if len(days) == 1 else f"{label(days[0])}–{label(days[-1])}"


def _range(values, unit: str = "", digits: int = 0) -> str:
    """一串數值的範圍,例如「13–16°C」;全部相同時只寫一個。"""
    kept = [v for v in values if v is not None]
    if not kept:
        return "–"
    low, high = num(min(kept), digits), num(max(kept), digits)
    return f"{low if low == high else span(min(kept), max(kept), digits)}{unit}"


# --------------------------------------------------------------------------- #
# 每天的主要影響系統
# --------------------------------------------------------------------------- #


@dataclass
class DayRole:
    day: str
    kind: str  # ridge / warm / quiet / trough / front / cold / wet / low
    system: str  # 報表上的「主要影響系統」


def _monsoon(latitude: float, longitude: float, direction: float | None) -> bool:
    """東亞冬季季風區,而且低層吹北到東風:這時的冷空氣就叫東北季風。"""
    return 10 <= latitude <= 40 and 100 <= longitude <= 135 and direction is not None and (direction >= 330 or direction <= 110)


def _in_monsoon_region(latitude: float, longitude: float) -> bool:
    return 10 <= latitude <= 40 and 100 <= longitude <= 135


def _from_south(direction: float | None, latitude: float) -> bool:
    """低層風是不是從赤道那一側吹來(北半球是東南到西南風)。"""
    if direction is None:
        return False
    return _turn(direction, 180.0 if latitude >= 0 else 0.0) <= 70


def day_roles(
    forecast: list[DayForecast],
    signals: list[Signal],
    upper_days: list[UpperDay] | None,
    latitude: float,
    longitude: float = 0.0,
    patterns: list[DayPattern] | None = None,
) -> list[DayRole]:
    """判斷每一天由什麼天氣系統主導。

    順序就是優先順序:熱帶系統或深低壓 → 低層鋒面 → 冷空氣到達 → 冷空氣持續 → 冷空氣減弱回暖
    → 高空槽 → 高壓 → 回暖。沒有高空資料時,只靠氣壓、850 hPa 溫度與 500 hPa 高度的逐日變化判斷。

    冷空氣到達不一定看得到風向轉變:迎風面早就吹東北風,背風面的風又弱又亂。所以只要
    「降溫」(850 hPa 一天降 2°C 以上,或高溫降 3°C 以上)加上「冷空氣的跡象」(氣壓上升,
    或低層吹偏北風)同時出現,就算冷空氣到達。
    """
    kinds: dict[str, set[str]] = {}
    for s in signals:
        kinds.setdefault(s.day, set()).add(s.kind)
    rows = {r.day: r for r in upper_days or []}
    table = {p.day: p for p in patterns or []}
    pole = 0.0 if latitude >= 0 else 180.0
    monsoon_area = _in_monsoon_region(latitude, longitude)
    _, d_t850, _ = change_thresholds(latitude)
    out: list[DayRole] = []
    previous: DayForecast | None = None
    event = ""  # 正在進行的冷空氣事件:"monsoon"、"cold" 或空字串
    for fc in forecast:
        seen, row = kinds.get(fc.day, set()), rows.get(fc.day)
        here, before = table.get(fc.day), table.get(previous.day) if previous else None
        d_tmax = fc.tmax.p50 - previous.tmax.p50 if previous else 0.0
        d_mslp = here.mslp - before.mslp if here and before and None not in (here.mslp, before.mslp) else 0.0
        d_t = here.t850 - before.t850 if here and before and None not in (here.t850, before.t850) else None
        dir925 = row.dir925 if row else None
        poleward = dir925 is not None and _turn(dir925, pole) <= 70
        warming = previous is not None and (d_tmax >= 2 or "warm" in seen)
        cooling = "cold" in seen or (d_t is not None and d_t <= -d_t850) or d_tmax <= -3
        onset = cooling and not warming and ("pressure_rise" in seen or d_mslp >= 1.5 or poleward)
        # 東北季風:東亞的冷空氣事件。背風面的風弱又亂,只要不是明顯的南風就算
        monsoon = monsoon_area and latitude >= 0 and not (_from_south(dir925, latitude) and row is not None and (row.wind925 or 0) >= 3)
        cold_name = "冷空氣南下" if latitude >= 0 else "冷空氣北上"
        if "deep_low" in seen:
            role = ("low", "低壓或熱帶系統接近" if abs(latitude) < 35 else "低壓接近")  # 高緯度沒有熱帶系統
        elif row is not None and row.shift is not None:
            strong = row.shift.cooling is not None and row.shift.cooling >= 3
            surge = "東北季風增強" if _monsoon(latitude, longitude, row.shift.to_dir) else cold_name
            role = ("front", f"鋒面通過、{surge}" if strong else "鋒面通過")
        elif onset and not event:
            role = ("cold", "東北季風增強" if monsoon else cold_name)
        elif event and not warming and (d_t is None or d_t < 1.5):  # 冷空氣還在
            role = ("cold", "東北季風影響" if event == "monsoon" else "鋒後冷空氣影響")
        elif event:  # 高溫或 850 hPa 回升:冷空氣減弱
            role = ("warm", "東北季風減弱、回暖" if event == "monsoon" else "冷空氣減弱、回暖")
        elif row is not None and fc.pop >= 0.4 and (row.regime == "槽線過境" or (row.regime == "槽前" and row.trough is not None and -LIFT_RANGE <= row.trough < 0)):
            role = ("trough", "高空槽接近")
        elif row is None and "trough" in seen and fc.pop >= 0.4:
            role = ("trough", "高空槽接近")
        elif "pressure_fall" in seen and fc.pop >= 0.5:
            role = ("trough", "低壓或鋒面接近")
        elif fc.pop >= 0.6:
            role = ("wet", pt.say("水氣偏多、有雨", fc.form))
        elif row is not None and row.subtropical_high:
            role = ("ridge", "副熱帶高壓籠罩" if fc.pop < SETTLED else "副熱帶高壓籠罩、水氣偏多")
        elif row is not None and row.regime == "脊線上":
            role = ("ridge", "高壓脊籠罩" if fc.pop < SETTLED else "高壓脊籠罩、水氣偏多")
        elif "warm" in seen or warming and (row is None or row.tadv850 is None or row.tadv850 >= 1.0):
            south = "偏南風回暖" if latitude >= 0 else "偏北風回暖"
            role = ("warm", south if _from_south(dir925, latitude) else "回暖")
        elif "ridge" in seen:
            role = ("ridge", "高壓脊建立" if fc.pop < SETTLED else "高壓脊建立、水氣偏多")
        else:
            role = ("quiet", "天氣穩定" if fc.pop < SETTLED else pt.say("沒有明顯天氣系統,局部短暫雨", fc.form))
        if role[0] in ("front", "cold"):
            if not event:
                turned = row.shift.to_dir if role[0] == "front" and row is not None and row.shift is not None else None
                event = "monsoon" if "東北季風" in role[1] or (turned is not None and _monsoon(latitude, longitude, turned)) else "cold"
        else:
            event = ""
        out.append(DayRole(fc.day, *role))
        previous = fc
    # 冷空氣到達的前一天如果在下雨、氣壓也開始上升,那是鋒面接近
    for i in range(len(out) - 1):
        nxt = out[i + 1]
        starts = nxt.kind == "cold" and nxt.system in ("東北季風增強", "冷空氣南下", "冷空氣北上")
        here, before = table.get(out[i].day), table.get(out[i - 1].day) if i else None
        rising = here and before and None not in (here.mslp, before.mslp) and here.mslp - before.mslp >= 2
        if starts and out[i].kind in ("wet", "trough", "quiet") and forecast[i].pop >= 0.5 and rising:
            out[i] = DayRole(out[i].day, "front", "鋒面接近")
    return out


# --------------------------------------------------------------------------- #
# 時段
# --------------------------------------------------------------------------- #


@dataclass
class Stage:
    """一個時段:由同一類天氣系統主導的連續幾天。"""

    index: int
    days: list[str]
    headline: str  # 例如「高空槽接近 → 鋒面通過 → 東北季風影響」
    weather: str  # 例如「多雲到晴」「有雨」
    tmax: tuple[float, float]
    tmin: tuple[float, float]
    pop: tuple[float, float]
    confidence: int
    confidence_label: str
    stable: bool = True  # 這個時段沒有會下雨的日子
    tone: str = "fair"  # 時段的性質:cold(冷空氣)、rain(降雨系統)、fair(穩定)
    reasons: list[str] = field(default_factory=list)  # 信心度的理由
    rationale: list[tuple[str, str]] = field(default_factory=list)  # (層次, 說明):預報理由
    coupling: str = ""  # 垂直結構檢查
    form: str = pt.RAIN  # 這段日子下雨、下雪,還是都有
    plain: str = ""  # 標題的白話說明

    @property
    def span(self) -> str:
        return _span(self.days)

    @property
    def summary(self) -> str:
        temps = f"高溫 {_range(self.tmax, '°C')}、低溫 {_range(self.tmin, '°C')}"
        pops = _range([p * 100 for p in self.pop], "%")
        return f"{self.span} {self.headline}:{self.weather},{temps},{pt.say('降雨機率', self.form)} {pops}。信心度{self.confidence_label}。"


def _weather(days: list[DayForecast]) -> str:
    """幾天的天氣合成一句,例如「多雲,後期有雨」。"""
    seen = list(dict.fromkeys(fc.sky for fc in days))
    return seen[0] if len(seen) == 1 else f"{seen[0]}轉{seen[-1]}" if len(seen) == 2 else "、".join(seen[:3])


def _rationale(rows: list[UpperDay], southern: bool, wettest: float = 1.0, form: str = pt.RAIN, heavy: bool = False) -> tuple[list[tuple[str, str]], str]:
    """一個時段的預報理由:500 → 850 → 250 hPa → 水氣,再做垂直結構檢查。

    wettest 是這段日子最高的降雨機率,heavy 是有沒有雨勢明顯的日子。各層的條件不一定和系集的
    降雨預報一致,對不上時要說出結果是哪一邊,不能一句說有利降雨、旁邊的機率卻只有一成。
    """
    if not rows:
        return [], ""
    out = []
    dry = wettest < SETTLED
    regimes = list(dict.fromkeys(r.regime for r in rows if r.regime))
    text = "、".join(regimes) or "型態不明"
    troughs = [r.trough for r in rows if r.regime == "槽前" and r.trough is not None]
    if troughs:
        text += f"(槽線在西方 {_range([abs(t) for t in troughs], '°')})"
    heights = [r.z500 for r in rows if r.z500 is not None]
    if heights:
        text += f",高度 {_range(heights, ' m')}"
        if min(heights) >= SUBTROPICAL_HIGH and any(r.subtropical_high for r in rows):
            text += ",在 588 線(5880 m)以內,下沉、" + ("穩定、" if dry else "") + "偏暖"
        elif max(heights) < SUBTROPICAL_HIGH and any(r.regime in ("槽前", "槽線過境") for r in rows):
            text += ",槽前氣流上升" + (",但不太會下雨" if dry else "、有利降雨")
    out.append(("500 hPa", text + "。"))

    winds = list(dict.fromkeys(compass(r.dir850) for r in rows if r.dir850 is not None))
    advection = [r.tadv850 for r in rows if r.tadv850 is not None]
    text = f"溫度 {_range([r.t850 for r in rows], '°C')},{'轉'.join(winds[:3]) or '風向不明'}風"
    if advection:
        if min(advection) >= 1.5:
            text += f",暖平流({_range(advection, ' °C/日', 1)}),增溫並有利上升"
        elif max(advection) <= -1.5:
            text += f",冷平流({_range(advection, ' °C/日', 1)}),降溫、氣流下沉"
        elif max(advection) >= 1.5 and min(advection) <= -1.0:
            if advection.index(max(advection)) < advection.index(min(advection)):
                text += ",先暖平流、後轉冷平流,是鋒面通過的特徵"
            else:
                text += ",先冷平流、後轉暖平流,冷空氣過後氣溫回升"
        elif max(advection) >= 1.5:
            text += f",偏暖平流(最大 {max(advection):+.1f} °C/日)"
        elif min(advection) <= -1.5:
            text += f",偏冷平流(最強 {min(advection):+.1f} °C/日)"
        else:
            text += ",溫度平流不明顯"
    shifts = [r for r in rows if r.shift is not None]
    for r in shifts:
        text += f";925 hPa 在 {label(r.day)} 由{compass(r.shift.from_dir)}風轉{compass(r.shift.to_dir)}風(低層鋒面通過)"
        if r.shift.cooling is not None and r.shift.cooling >= 1:
            text += f",之後降溫 {r.shift.cooling:.0f}°C"
    out.append(("850 / 925 hPa", text + "。"))

    jets = [r for r in rows if r.has_jet]
    divergence = [r.div250 for r in rows if r.div250 is not None]
    if jets:
        near = min(jets, key=lambda r: abs(r.jet_offset))
        where = "測站上空" if near.jet_offset == 0 else f"{'北' if near.jet_offset > 0 else '南'}方 {abs(near.jet_offset)}°"
        text = f"噴流軸最近時在{where},最大風速 {_range([r.jet_core for r in jets], ' m/s')}"
    else:
        text = "附近沒有噴流(250 hPa 風速不到 30 m/s)"
    if divergence:
        if max(divergence) >= 0.3 and min(divergence) > -0.3:
            text += ",高層輻散,有利下方空氣上升"
        elif min(divergence) <= -0.3 and max(divergence) < 0.3:
            text += ",高層輻合,不利上升"
        elif max(divergence) >= 0.3:
            text += ",高層輻散與輻合交替"
        else:
            text += ",高層輻散不明顯"
    out.append(("250 hPa", text + "。"))

    text = f"850 hPa 濕度 {_range([r.rh850 for r in rows], '%')}、700 hPa {_range([r.rh700 for r in rows], '%')}"
    pwat = [r.pwat for r in rows if r.pwat is not None]
    if pwat:
        text += f",可降水量 {_range(pwat, ' mm')}" + ("(整層水氣充沛)" if max(pwat) >= PWAT_RICH else "")
    k = [r.k for r in rows if r.k is not None]
    if k:
        text += f";K 指數 {_range(k)}"
    cape = [r.cape for r in rows if r.cape is not None]
    if cape:
        text += f"、CAPE 最大 {max(cape):.0f} J/kg"
    if any(r.unstable for r in rows):
        text += ",大氣不穩定,但不太會下雨" if dry else ",大氣不穩定、可能有雷雨"
    elif k:
        text += ",不穩定度不高" + ("" if dry else ",以層狀或地形性降雨為主")
    out.append(("水氣與不穩定", text + "。"))

    low = any(r.shift is not None or (r.tadv850 is not None and r.tadv850 >= 1.5) for r in rows)
    high = any(r.regime == "槽線過境" or (r.regime == "槽前" and r.trough is not None and -LIFT_RANGE <= r.trough < 0) or (r.div250 is not None and r.div250 >= 0.3) for r in rows)
    deep = any(r.moisture == "深厚" for r in rows)
    shallow = all(r.moisture in ("淺層", "乾燥") for r in rows)
    if low and high and dry:
        coupling = "低層舉升與高層條件配合,但" + ("中層偏乾,不太會下雨。" if shallow else "系集的降雨機率低,以系集為準。")
    elif low and high:
        coupling = "低層舉升與高層條件配合" + (",水氣也深厚,有利較大範圍的降雨。" if deep else ",但中層偏乾,雨量受限。" if shallow and not heavy else "。")
    elif low and dry:
        coupling = "只有低層的弱舉升、高層不配合,不足以造成降雨,天氣穩定。"
    elif low:
        coupling = "低層有舉升、高層不配合,降雨以淺層或地形性為主,集中在迎風面。"
    elif high and (wettest >= WET or heavy):
        coupling = "高層有利上升,低層看不出明顯的舉升,雨多半來自高層的上升氣流或地形。"
    elif high:
        coupling = "高層有利上升,但低層缺少舉升機制" + (",降雨零星。" if not dry else ",水氣也不足。" if shallow else ",不太會下雨。")
    else:
        coupling = "高低層都沒有明顯的上升機制," + ("天氣穩定。" if dry else "會下的話多半是低層或地形造成的雨。")
    return [(level, pt.say(text, form)) for level, text in out], pt.say(coupling, form)


def affected(kind: str, pop: float) -> bool:
    """這一天有沒有天氣系統帶來降雨。

    只看系統的種類不夠:東北季風影響下的南部是背風面,常常整天不下雨;反過來,沒有
    明顯系統但降雨機率過半的日子(例如迎風面的地形雨)也該算進來。
    """
    return pop >= 0.5 or (kind not in STABLE and pop >= 0.4)


CLASS = {"front": "cold", "cold": "cold", "trough": "rain", "wet": "rain", "low": "rain", "ridge": "fair", "warm": "fair", "quiet": "fair"}
# 切段用的特徵與尺度:差一個尺度,大約就是「天氣明顯不一樣」
SCALES = (("tmax", 3.0), ("tmin", 3.0), ("pop", 0.3), ("t850", 3.0), ("mslp", 4.0), ("z500", 40.0))
CLASS_WEIGHT = 1.0  # 天氣系統的種類(冷空氣、降雨系統、穩定)換了,也算一個尺度的差別
SPLIT_COST = 3.0  # 多切一段,要讓段內的差異至少減少這麼多才值得


def _cost(rows: list[list[float]]) -> float:
    """一段日子的離散程度:各特徵和段內平均的差的平方和。"""
    n = len(rows)
    means = [sum(column) / n for column in zip(*rows)]
    return sum((value - mean) ** 2 for row in rows for value, mean in zip(row, means))


def split_week(features: list[list[float]], max_stages: int = MAX_STAGES) -> list[list[int]]:
    """把連續的日子分成最多 max_stages 段,讓同一段裡的天氣盡量相近。

    這是把一串數值切成幾段、使段內差異最小的標準做法(動態規劃)。段數越多差異越小,
    所以每多一段要付 SPLIT_COST 的代價,差異減少得不夠多就不切。
    """
    n = len(features)
    if n == 0:
        return []
    cost = [[_cost(features[i:j]) if j > i else 0.0 for j in range(n + 1)] for i in range(n + 1)]
    best: dict[tuple[int, int], tuple[float, list[int]]] = {}  # (段數, 前 j 天) → (代價, 切點)
    for j in range(1, n + 1):
        best[(1, j)] = (cost[0][j], [])
    for k in range(2, max_stages + 1):
        for j in range(k, n + 1):
            best[(k, j)] = min(((best[(k - 1, i)][0] + cost[i][j], best[(k - 1, i)][1] + [i]) for i in range(k - 1, j)), key=lambda x: x[0])
    k = min((k for k in range(1, min(max_stages, n) + 1)), key=lambda k: best[(k, n)][0] + SPLIT_COST * (k - 1))
    cuts = [0, *best[(k, n)][1], n]
    return [list(range(a, b)) for a, b in zip(cuts, cuts[1:])]


def _features(forecast: list[DayForecast], roles: list[DayRole], patterns: list[DayPattern] | None) -> list[list[float]]:
    table = {p.day: p for p in patterns or []}
    raw = []
    for fc, role in zip(forecast, roles):
        p = table.get(fc.day)
        values = {"tmax": fc.tmax.p50, "tmin": fc.tmin.p50, "pop": fc.pop,
                  "t850": p.t850 if p else None, "mslp": p.mslp if p else None, "z500": p.z500 if p else None}
        raw.append([values[name] for name, _ in SCALES] + [CLASS_WEIGHT * (CLASS[role.kind] == c) for c in ("cold", "rain", "fair")])
    columns = list(zip(*raw))
    filled = []
    for i, column in enumerate(columns):  # 缺值用該欄的平均補;整欄都缺就不用這一欄
        known = [v for v in column if v is not None]
        if not known:
            continue
        mean = sum(known) / len(known)
        scale = SCALES[i][1] if i < len(SCALES) else 1.0
        filled.append([(mean if v is None else v) / scale for v in column])
    return [list(row) for row in zip(*filled)]


_QUIET = ("天氣穩定", "沒有明顯天氣系統")
_DRY_HIGHS = ("副熱帶高壓籠罩", "高壓脊籠罩", "高壓脊建立")
# 同一段裡同時出現時,只留後者(它已經涵蓋前者)
_COVERED = (
    ("東北季風影響", ("東北季風增強", "鋒面通過、東北季風增強")),
    ("鋒後冷空氣影響", ("冷空氣南下", "冷空氣北上", "鋒面通過、冷空氣南下", "鋒面通過、冷空氣北上")),
    ("高壓脊建立", ("副熱帶高壓籠罩", "高壓脊籠罩", "副熱帶高壓籠罩、水氣偏多", "高壓脊籠罩、水氣偏多")),
    ("回暖", ("東北季風減弱、回暖", "冷空氣減弱、回暖", "偏南風回暖", "偏北風回暖")),
)


def stage_headline(systems: list[str]) -> str:
    """一段日子的標題:依時間順序列出主要的天氣系統,拿掉被涵蓋或不重要的。"""
    names = list(dict.fromkeys(systems))
    quiet, moist = lambda n: n.startswith(_QUIET), lambda n: n.startswith("水氣偏多")  # 下雪時是「水氣偏多、有雪」
    # 其他日子都是「天氣穩定」的高壓時,「局部短暫雨」不能拿掉,不然整段看起來都不會下雨
    showers = [n for n in names if n.startswith("沒有明顯天氣系統")] if all(quiet(n) or n in _DRY_HIGHS for n in names) else []
    if any(not quiet(n) for n in names):
        names = [n for n in names if not quiet(n) or n in showers]
    if any(not moist(n) and not quiet(n) and not n.endswith("回暖") and "高壓" not in n for n in names):
        names = [n for n in names if not moist(n)]
    for minor, majors in _COVERED:
        if minor in names and any(m in names for m in majors):
            names.remove(minor)
    if len(names) > 3:  # 留頭尾,中間只留最重要的一個
        rank = lambda n: 3 if "鋒面" in n or "增強" in n or "南下" in n or "北上" in n else 2 if "槽" in n or "低壓" in n else 1
        names = [names[0], max(names[1:-1], key=rank), names[-1]]
    return " → ".join(names)


def stage_tone(kinds: list[str], pops: list[float]) -> str:
    """時段的顏色:rain(綠,會下雨)、cold(藍,冷空氣)、fair(黃褐,穩定)。

    一半以上的日子降雨機率過半就是 rain;否則冷空氣的日子佔一半以上就是 cold,
    例如東北季風下的背風面:變涼但不太下雨。
    """
    n = len(kinds)
    if sum(p >= 0.5 for p in pops) * 2 > n:
        return "rain"
    if sum(CLASS[k] == "cold" for k in kinds) * 2 >= n:
        return "cold"
    return "rain" if any(affected(k, p) for k, p in zip(kinds, pops)) else "fair"


def region(latitude: float, longitude: float) -> str | None:
    """臺灣的分區(北部、中部、南部、東部、離島);不在臺灣附近就回傳 None。

    分法照預報報告:新竹以北與宜蘭是北部,苗栗到雲林是中部,嘉義以南是南部,花蓮、臺東是東部。
    """
    if not (21.5 <= latitude <= 26.5 and 118.0 <= longitude <= 122.3):
        return None
    if longitude < 119.9 or latitude > 25.6:
        return "離島"
    if longitude >= 121.0 and latitude < 24.5:
        return "東部"
    return "北部" if latitude >= 24.65 else "中部" if latitude >= 23.6 else "南部"


def _areas(names: list[str], regions: dict[str, str | None]) -> str:
    """把一組地點寫成分區;同一區的代表地點沒有全部在裡面時,就直接寫地名。"""
    order = ("北部", "中部", "南部", "東部", "離島")
    rank = lambda name: order.index(regions[name]) if regions.get(name) in order else len(order)
    chosen, out = set(names), []
    for name in sorted(names, key=rank):
        area = regions.get(name)
        whole = area is not None and all(n in chosen for n, r in regions.items() if r == area)
        text = area if whole else name
        if text not in out:
            out.append(text)
    return "、".join(out)


def island_summary(places: list[dict]) -> str:
    """多個地點合起來的結論:哪幾天各地都有雨、哪幾天只有部分地區、哪幾天各地穩定。

    places 的每一項是 {"name", "latitude", "longitude", "roles": [{"day","kind","system"}], "pops": {日期: 降雨機率},
    "forms": {日期: 降水形態}};沒有 forms 時當作下雨。
    不取多數決:五個地點有三個在中南部,取多數會把北部的鋒面蓋掉。
    """
    if not places:
        return ""
    regions = {p["name"]: region(p["latitude"], p["longitude"]) for p in places}
    chance = {p["name"]: p["pops"] for p in places}
    settled = lambda names, when: all(chance[n].get(d, 0.0) < SETTLED for n in names for d in when)
    days = sorted({role["day"] for p in places for role in p["roles"]})
    rainy: dict[str, list[str]] = {}  # 日期 → 有雨的地點
    systems: dict[str, list[str]] = {}  # 日期 → 有雨地點的影響系統
    forms: dict[str, list[tuple[str, float]]] = {}  # 日期 → 那些地點下雨還是下雪
    for p in places:
        for role in p["roles"]:
            if affected(role["kind"], p["pops"].get(role["day"], 0.0)):
                rainy.setdefault(role["day"], []).append(p["name"])
                systems.setdefault(role["day"], []).append(role["system"])
                forms.setdefault(role["day"], []).append((p.get("forms", {}).get(role["day"], pt.RAIN), 1.0))
    say = lambda text, when: pt.say(text, pt.combine(form for d in when for form in forms[d]))
    everywhere = [d for d in days if len(rainy.get(d, [])) == len(places)]
    nowhere = [d for d in days if not rainy.get(d)]
    partial = [d for d in days if d not in everywhere and d not in nowhere]
    parts = []
    if everywhere:
        chain = " → ".join(dict.fromkeys(max(dict.fromkeys(systems[d]), key=systems[d].count) for d in everywhere))
        parts.append(f"{_dates(everywhere)} {say('各地都有雨', everywhere)}({chain})")
    if partial:
        by_area: dict[str, list[str]] = {}
        for d in partial:
            for area in _areas(rainy[d], regions).split("、"):
                by_area.setdefault(area, []).append(d)
        dry = [n for n in regions if not any(n in rainy[d] for d in partial)]
        calm = [n for n in dry if settled([n], partial)]
        rest = [f"{_areas(calm, regions)}大致穩定"] if calm else []
        if len(calm) < len(dry):
            rest.append(f"{_areas([n for n in dry if n not in calm], regions)}{say('雨比較少', partial)}")
        text = ",".join(f"{area} {_dates(when)}" for area, when in sorted(by_area.items(), key=lambda item: (item[1][0], -len(item[1]))))
        parts.append(("其餘幾天" if everywhere else "") + f"{say('只有部分地區有雨', partial)}:{text}" + (";" + ",".join(rest) if rest else ""))
    every = pt.combine((form, 1.0) for p in places for form in p.get("forms", {}).values())
    if not everywhere and not partial:
        return pt.say("這一週各地都沒有明顯的降雨系統," + ("天氣穩定。" if settled(regions, days) else "降雨機率都不到五成。"), every)
    calm = [d for d in nowhere if settled(regions, [d])]
    if calm:
        parts.append(f"{_dates(calm)} 各地穩定")
    if len(calm) < len(nowhere):
        parts.append(f"{_dates([d for d in nowhere if d not in calm])} 各地{pt.say('降雨機率都不到五成', every)}")
    return "。".join(parts) + "。"


def stages(
    forecast: list[DayForecast],
    roles: list[DayRole],
    upper_days: list[UpperDay] | None = None,
    southern: bool = False,
    patterns: list[DayPattern] | None = None,
) -> list[Stage]:
    """把預報期間分成最多三個時段。

    天氣最相近的連續日子分在同一段:比較高低溫、降雨機率、850 hPa 溫度、海平面氣壓、
    500 hPa 高度,以及當天的天氣系統是冷空氣、降雨系統還是穩定。所以冷空氣到達的那天
    一定會是新時段的開始,即使背風面沒有下雨。標題依時間順序寫主要的天氣系統。
    """
    groups = split_week(_features(forecast, roles, patterns))
    rows = {r.day: r for r in upper_days or []}
    out = []
    for index, members in enumerate(groups, 1):
        days = [forecast[i] for i in members]
        score = round(sum(fc.confidence for fc in days) / len(days))
        weakest = min(days, key=lambda fc: fc.confidence)
        form = pt.combine((fc.form, fc.pop) for fc in days)
        rationale, coupling = _rationale([rows[fc.day] for fc in days if fc.day in rows], southern, max(fc.pop for fc in days), form, any(map(sizable, days)))
        headline = stage_headline([roles[i].system for i in members])
        pops: dict[str, float] = {}  # 每個系統的日子裡最高的降雨機率
        for i in members:
            pops[roles[i].system] = max(forecast[i].pop, pops.get(roles[i].system, 0.0))
        out.append(
            Stage(
                index=index,
                days=[fc.day for fc in days],
                headline=headline,
                weather=_weather(days),
                tmax=(min(fc.tmax.p50 for fc in days), max(fc.tmax.p50 for fc in days)),
                tmin=(min(fc.tmin.p50 for fc in days), max(fc.tmin.p50 for fc in days)),
                pop=(min(fc.pop for fc in days), max(fc.pop for fc in days)),
                confidence=score,
                confidence_label=confidence_label(score),
                stable=not any(affected(roles[i].kind, forecast[i].pop) for i in members),
                tone=stage_tone([roles[i].kind for i in members], [forecast[i].pop for i in members]),
                reasons=[f"{label(weakest.day)}:" + "、".join(confidence_reasons(weakest))] if len(days) > 1 else confidence_reasons(weakest),
                rationale=rationale,
                coupling=coupling,
                form=form,
                plain=system_words(headline, form, max(fc.tmax.p50 for fc in days) < pt.COLD_TMAX, pops),
            )
        )
    return out


# --------------------------------------------------------------------------- #
# 現況分析
# --------------------------------------------------------------------------- #


def current_analysis(row: UpperDay | None, patterns: list[DayPattern], southern: bool = False, form: str = pt.RAIN, pop: float = 0.0) -> list[tuple[str, str, str]]:
    """預報第一天的各層狀況:(層次, 觀察重點, 對預報的意義),由地面往上。pop 是這一天的降雨機率。"""
    return [(level, seen, pt.say(meaning, form)) for level, seen, meaning in _levels(row, patterns, southern, pop < SETTLED)]


def _levels(row: UpperDay | None, patterns: list[DayPattern], southern: bool, dry: bool) -> list[tuple[str, str, str]]:
    out = []
    below = ",雨多半來自低層或地形"  # 高空在下沉,當天卻可能下雨
    table = [p for p in patterns if p.mslp is not None]
    if table:
        now = table[0]
        meaning = "氣壓變化不大,天氣型態暫時不變"
        if len(table) > 1:
            change = table[1].mslp - now.mslp
            if change >= 2:
                meaning = f"隔天上升 {change:.0f} hPa,高壓增強"
            elif change <= -2:
                meaning = f"隔天下降 {abs(change):.0f} hPa,低壓或鋒面接近"
        out.append(("地面", f"海平面氣壓 {now.mslp:.0f} hPa", meaning))
    if row is None:
        return out
    if row.wind925 is not None and row.dir925 is not None:
        seen = f"{compass(row.dir925)}風 {row.wind925:.0f} m/s" + (f",{num(row.t925)}°C" if row.t925 is not None else "")
        if row.shift is not None:
            meaning = "風向在當天轉變,低層鋒面通過"
        elif row.wind925 >= 8 and row.rh850 is not None and row.rh850 >= 80:
            meaning = "低層風強且潮濕,迎風面容易有地形雨"
        else:
            meaning = "低層風不強,沒有明顯的水氣輸送"
        out.append(("925 hPa", seen, meaning))
    if row.t850 is not None and row.rh850 is not None:
        seen = f"{num(row.t850)}°C、濕度 {row.rh850:.0f}%"
        if row.dir850 is not None and row.wind850 is not None:
            seen += f"、{compass(row.dir850)}風 {row.wind850:.0f} m/s"
        if row.tadv850 is None or abs(row.tadv850) < 1.5:
            meaning = "溫度平流不明顯"
        elif row.tadv850 > 0:
            meaning = f"暖平流 {row.tadv850:+.1f} °C/日,增溫並有利上升"
        else:
            meaning = f"冷平流 {row.tadv850:+.1f} °C/日,降溫、氣流下沉"
        out.append(("850 hPa", seen, meaning))
    if row.rh700 is not None:
        if row.rh700 >= 70:
            meaning = "中層潮濕,雲可以發展得高"
        elif row.rh700 < 55:
            meaning = "中層乾燥," + ("雲長不高" if dry else "只有低雲與淺層降雨")
        else:
            meaning = "中層水氣中等"
        out.append(("700 hPa", f"濕度 {row.rh700:.0f}%", meaning))
    if row.z500 is not None:
        seen = f"{row.regime or '型態不明'},高度 {row.z500:.0f} m"
        if row.subtropical_high:
            meaning = "在 588 線(5880 m)以內,副熱帶高壓控制," + ("下沉、穩定" if dry else "氣流下沉" + below)
        elif row.regime == "槽前":
            meaning = "槽前吹" + ("偏北風" if southern else "偏南風") + "、氣流上升,槽線越近越容易下雨"
        elif row.regime == "槽後":
            meaning = "槽後氣流下沉" + (",天氣轉穩定" if dry else below)
        elif row.regime == "槽線過境":
            meaning = "槽線在上空," + ("但不太會下雨" if dry else "天氣最不穩定的時候")
        elif row.regime == "脊線上":
            meaning = "脊線上氣流下沉" + (",天氣穩定" if dry else below)
        else:
            meaning = "氣流平直,沒有明顯的槽脊"
        out.append(("500 hPa", seen, meaning))
    if row.jet_core is not None:
        if row.has_jet:
            where = "測站上空" if row.jet_offset == 0 else f"{'北' if row.jet_offset > 0 else '南'}方 {abs(row.jet_offset)}°"
            seen = f"噴流軸在{where},{row.jet_core:.0f} m/s"
        else:
            seen = f"沒有噴流(最大 {row.jet_core:.0f} m/s)"
        if row.div250 is None or abs(row.div250) < 0.3:
            meaning = "高層輻散不明顯,對降雨沒有額外幫助"
        elif row.div250 > 0:
            meaning = "高層輻散,有利下方空氣上升"
        else:
            meaning = "高層輻合,不利上升"
        out.append(("250 hPa", seen, meaning))
    parts = [f"可降水量 {row.pwat:.0f} mm" if row.pwat is not None else "", f"K 指數 {num(row.k)}" if row.k is not None else "", f"CAPE {row.cape:.0f} J/kg" if row.cape is not None else ""]
    if any(parts):
        meaning = "大氣不穩定,有對流時可能發展成雷雨" if row.unstable else "不穩定度不高,不利深對流"
        out.append(("整層", "、".join(p for p in parts if p), meaning))
    return out


# --------------------------------------------------------------------------- #
# 模式比較
# --------------------------------------------------------------------------- #


@dataclass
class ModelRow:
    day: str
    systems: dict[str, tuple[float, float, float]]  # 模式 → (高溫, 降雨機率, 雨量中位數)
    blend: tuple[float, float, float]  # 綜合(所有成員)
    verdict: str  # 判斷與理由
    split: bool = False  # 模式之間看法明顯分歧


def model_comparison(forecast: list[DayForecast]) -> list[ModelRow]:
    """每天各模式怎麼說,以及綜合判斷。對應報告的「模式比較表」。"""
    out = []
    for fc in forecast:
        systems = {name: (fc.system_tmax.get(name, fc.tmax.p50), pop, fc.system_precip.get(name, 0.0)) for name, pop in fc.system_pop.items()}
        notes, split = [], False
        if len(systems) > 1 and fc.pop_gap >= 0.4:
            split = True
            wet = [n for n, (_, pop, _) in systems.items() if pop >= 0.5]
            dry = [n for n in systems if n not in wet]
            if wet and dry:
                minority, side = (dry, "偏乾") if len(dry) < len(wet) else (wet, "偏濕") if len(wet) < len(dry) else ([], "")
                if minority:
                    notes.append(f"{'、'.join(minority)} {side},其餘模式一致;採多數意見,但降低信心")
                else:
                    notes.append(f"分成兩派({'、'.join(wet)} 有雨,{'、'.join(dry)} 少雨),還沒有定論")
            else:
                notes.append("都偏向" + ("有雨" if wet else "少雨") + ",但機率差距大")
        if len(systems) > 1 and fc.tmax_gap >= 2:
            high = max(systems, key=lambda n: systems[n][0])
            low = min(systems, key=lambda n: systems[n][0])
            notes.append(f"高溫 {high} 最高、{low} 最低,相差 {fc.tmax_gap:.0f}°C")
        if not notes:
            notes.append("各模式一致" if len(systems) > 1 else "只有一套模式,無法比較")
        out.append(ModelRow(fc.day, systems, (fc.tmax.p50, fc.pop, fc.precip.p50), pt.say(";".join(notes) + "。", fc.form), split))
    return out


# --------------------------------------------------------------------------- #
# 注意事項、替代情境、觀察點
# --------------------------------------------------------------------------- #


def _dates(days: list[str]) -> str:
    """把日期合併成「11/15(日)–11/16(一)、11/18(三)」。"""
    groups: list[list[str]] = []
    for day in days:
        if groups and (date.fromisoformat(day) - date.fromisoformat(groups[-1][-1])).days == 1:
            groups[-1].append(day)
        else:
            groups.append([day])
    return "、".join(_span(g) for g in groups)


def _rain_hazards(days: list[DayForecast]) -> list[tuple[str, str, str]]:
    """大雨,或沒到大雨但偏多時雨勢不小的日子。"""
    heavy = [fc for fc in days if fc.pop_heavy >= 0.1]
    more = [fc for fc in days if fc.precip.p90 >= 20]
    if heavy:
        detail = "、".join(f"{label(fc.day)} {fc.pop_heavy:.0%}" for fc in heavy)
        name, note = "大雨", f"日雨量達 50 mm 以上的機率:{detail}。山區與迎風面的雨量會比模式格點值大。"
    elif more:
        most = max(more, key=lambda fc: fc.precip.p90)
        name, note = "較大雨勢", f"偏多的情況下日雨量可達 {most.precip.p90:.0f} mm({label(most.day)});模式解析不了地形,山區與迎風面可能更多。"
    else:
        return []
    form = pt.combine((fc.form, fc.pop) for fc in heavy or more)
    return [(pt.say(name, form), _dates([fc.day for fc in heavy or more]), pt.say(note, form))]


def _snow_hazards(days: list[DayForecast]) -> list[tuple[str, str, str]]:
    """大雪(日降雪 15 公分以上),或偏多時會積到 8 公分的日子。"""
    heavy = [fc for fc in days if fc.pop_heavy_snow >= 0.1]
    more = [fc for fc in days if fc.snow.p90 >= 8]
    if heavy:
        detail = "、".join(f"{label(fc.day)} {fc.pop_heavy_snow:.0%}" for fc in heavy)
        return [("大雪", _dates([fc.day for fc in heavy]), f"日降雪量達 15 cm 以上的機率:{detail}。留意積雪與路面結冰,交通可能受影響。")]
    if more:
        most = max(more, key=lambda fc: fc.snow.p90)
        return [("較大雪勢", _dates([fc.day for fc in more]), f"偏多的情況下日降雪量可達 {num(most.snow.p90)} cm({label(most.day)})。留意積雪與路面結冰,交通可能受影響。")]
    return []


def hazards(forecast: list[DayForecast], roles: list[DayRole], upper_days: list[UpperDay] | None = None) -> list[tuple[str, str, str]]:
    """注意事項與劇烈天氣:(危害, 時間, 說明)。沒有訊號時回傳空串列。"""
    out = []
    rows = {r.day: r for r in upper_days or []}
    low = [r for r in roles if r.kind == "low"]
    if low:  # 高緯度沒有熱帶系統,day_roles 給的名稱不同
        tropical = any("熱帶" in r.system for r in low)
        out.append(("低壓或熱帶系統" if tropical else "強低壓", _dates([r.day for r in low]), "部分成員出現很低的氣壓。" + (
            "單點資料看不出路徑,請看颱風路徑預報與中央氣象署的颱風消息。" if tropical else "單點資料看不出低壓的路徑,請對照實際的天氣圖。")))
    out += _rain_hazards([fc for fc in forecast if fc.form != pt.SNOW]) + _snow_hazards([fc for fc in forecast if fc.form == pt.SNOW and fc.snow])
    thunder = [fc.day for fc in forecast if fc.day in rows and rows[fc.day].unstable and rows[fc.day].outlook in ("wet", "showery") and fc.pop >= 0.3]
    if thunder:
        out.append(("雷雨", _dates(thunder), "大氣不穩定(K 指數 30 以上或 CAPE 1000 J/kg 以上)又有舉升條件,降雨時可能伴隨雷擊與短時強降雨。"))
    windy = [fc for fc in forecast if fc.windy]
    if windy:
        peak = max(windy, key=lambda fc: fc.gust.p90 if fc.gust else 0)
        out.append(("強風", _dates([fc.day for fc in windy]), f"陣風偏強時可達 {peak.gust.p90:.0f} km/h({label(peak.day)});沿海與空曠地區風更大。" if peak.gust else "平均風速偏大。"))
    drops = [(a, b) for a, b in zip(forecast, forecast[1:]) if b.tmax.p50 - a.tmax.p50 <= -3]
    surges = [fc.day for fc in forecast if fc.day in rows and rows[fc.day].shift is not None and (rows[fc.day].shift.cooling or 0) >= 3]
    if drops or surges:
        days = sorted(set([b.day for _, b in drops] + surges))
        bits = [f"{label(b.day)} 高溫比前一天降 {a.tmax.p50 - b.tmax.p50:.0f}°C" for a, b in drops]
        bits += [f"{label(d)} 鋒面通過後低層一天內降溫 {rows[d].shift.cooling:.0f}°C" for d in surges]
        out.append(("降溫", _dates(days), ";".join(bits) + "。早晚出門留意保暖。"))
    hot = [fc for fc in forecast if fc.tmax.p50 >= 34]
    if hot:
        out.append(("高溫", _dates([fc.day for fc in hot]), f"高溫可達 {max(fc.tmax.p50 for fc in hot):.0f}°C,中午前後避免長時間曝曬。"))
    swing = [fc for fc in forecast if fc.tmax.p50 - fc.tmin.p50 >= 10]
    if swing:
        out.append(("日夜溫差大", _dates([fc.day for fc in swing]), f"日夜溫差可達 {max(fc.tmax.p50 - fc.tmin.p50 for fc in swing):.0f}°C。"))
    return out


def likelihood(share: float) -> str:
    """把成員比例換成定性的可能性。"""
    return "高" if share >= 0.75 else "中高" if share >= 0.6 else "中" if share >= 0.4 else "中低" if share >= 0.25 else "低"


@dataclass
class Scenario:
    day: str
    name: str  # A / B
    content: str
    condition: str  # 發生條件
    likelihood: str  # 高 / 中高 / 中 / 中低 / 低
    share: float


def scenarios(forecast: list[DayForecast], limit: int = 3) -> list[Scenario]:
    """替代情境:挑出最沒把握的幾天,各列出主要情境(A)與另一種可能(B)。

    可能性是成員比例換成的定性描述,不是官方機率。
    """
    def unsure(fc: DayForecast) -> bool:
        return fc.pop_gap >= 0.4 or 0.35 <= fc.pop <= 0.65 or fc.scenario is not None

    out = []
    for fc in sorted((fc for fc in forecast if unsure(fc)), key=lambda fc: fc.confidence)[:limit]:
        if fc.pop_gap >= 0.4 or 0.35 <= fc.pop <= 0.65:
            wet_side = [n for n, p in fc.system_pop.items() if p >= 0.5]
            dry_side = [n for n in fc.system_pop if n not in wet_side]
            who = lambda names: f"{'、'.join(names)} 的預報正確" if names and len(fc.system_pop) > 1 else "少數成員的情況發生"
            if fc.form == pt.SNOW and fc.snow:
                amount = f"有雪,降雪量約 {span(max(fc.snow.p50, 1), max(fc.snow.p90, 2))} cm"
            else:
                amount = pt.say(f"有雨,雨量約 {span(max(fc.precip.p50, 1), max(fc.precip.p90, 2))} mm", fc.form)
            rainy = (amount, who(wet_side), fc.pop)
            dry = (pt.say("沒有明顯降雨(不到 1 mm)", fc.form), who(dry_side), 1 - fc.pop)
            first, second = (rainy, dry) if fc.pop >= 0.5 else (dry, rainy)
        else:
            s = fc.scenario
            cool = (f"高溫只有約 {num(s.low)}°C", pt.say("雲多、降雨或冷空氣提早到達", fc.form), s.low_share)
            warm = (f"高溫約 {num(s.high)}°C", "雲量少或冷空氣延後", s.high_share)
            first, second = (cool, warm) if s.low_share >= s.high_share else (warm, cool)
        for name, (content, condition, share) in zip("AB", (first, second)):
            out.append(Scenario(fc.day, name, content, condition, likelihood(share), share))
    return sorted(out, key=lambda s: (s.day, s.name))


def watch_points(forecast: list[DayForecast], upper_days: list[UpperDay] | None, comparison: list[ModelRow]) -> list[str]:
    """接下來幾次更新該盯什麼。"""
    out = []
    form = lambda days: pt.combine((fc.form, fc.pop) for fc in forecast if fc.day in days)
    split = [row.day for row in comparison if row.split]
    if split:
        out.append(pt.say(f"{_dates(split)} 各模式的降雨機率差很多:看下一次更新時,它們是否往同一個方向靠攏(見「模式與系集」分頁的預報趨勢)。", form(split)))
    rows = upper_days or []
    passage = trough_passage(rows)
    if passage:
        first, second = passage
        when = f"{label(first)} 當天" if first == second else f"{label(first)} 到 {label(second)} 之間"
        around = [i for i, fc in enumerate(forecast) if fc.day in passage]
        wet = any(fc.pop >= SETTLED for fc in forecast[max(0, around[0] - 1) : around[-1] + 2]) if around else True
        out.append(pt.say(f"500 hPa 槽線目前估計在 {when}通過;提早或延後,{'降雨的時段' if wet else '天氣轉變的時間'}會跟著移動。", form(passage)))
    for r in rows:
        if r.shift is not None:
            start, end = ((stamp[:10], int(stamp[11:13])) for stamp in (r.shift.start, r.shift.end))
            when = f"{label(start[0])} {start[1]}–{end[1]} 時" if start[0] == end[0] else f"{label(start[0])} {start[1]} 時到 {label(end[0])} {end[1]} 時"
            out.append(f"低層鋒面目前估計在 {when}之間通過(誤差 6–12 小時);之後的降溫幅度取決於冷空氣有多厚。")
    highs = [r for r in rows if r.subtropical_high]
    if highs and len(highs) < len(rows):
        out.append(f"500 hPa 高度是否維持在 5880 m 以上({_dates([r.day for r in highs])} 在 588 線以內):這條線退開,天氣才會轉變。")
    late = [fc for fc in forecast if fc.lead >= 5 and fc.confidence < 50]
    if late:
        out.append(f"{_dates([fc.day for fc in late])} 的時效較遠、信心偏低,只看趨勢,不看細節。")
    return out


# --------------------------------------------------------------------------- #
# 整份簡報
# --------------------------------------------------------------------------- #


@dataclass
class Briefing:
    roles: list[DayRole]
    stages: list[Stage]
    headline: str  # 一句話講完這一週的分段
    lede: str  # 先講結論:什麼時候轉變、最要注意什麼、哪一天最沒把握
    current: list[tuple[str, str, str]]
    models: list[ModelRow]
    hazards: list[tuple[str, str, str]]
    scenarios: list[Scenario]
    watch: list[str]


def build(
    forecast: list[DayForecast],
    signals: list[Signal],
    patterns: list[DayPattern],
    upper_days: list[UpperDay] | None,
    latitude: float,
    longitude: float = 0.0,
) -> Briefing:
    southern = latitude < 0
    roles = day_roles(forecast, signals, upper_days, latitude, longitude, patterns)
    stage_list = stages(forecast, roles, upper_days, southern, patterns)
    models = model_comparison(forecast)
    headline = "這一週" + ("分成 " + str(len(stage_list)) + " 段:" if len(stage_list) > 1 else ":") + ";".join(
        f"{s.span} {s.headline}" for s in stage_list
    ) + "。"
    hazard_list = hazards(forecast, roles, upper_days)
    if len(stage_list) > 1:
        lede = f"這一週分成 {len(stage_list)} 段,天氣在 {'、'.join(label(s.days[0]) for s in stage_list[1:])} 轉變。"
    else:
        lede = f"這一週天氣型態變化不大:{stage_list[0].headline}。"
    if hazard_list:
        lede += "要注意 " + "、".join(f"{when} 的{name}" for name, when, _ in hazard_list[:3]) + "。"
    weakest = min(forecast, key=lambda fc: fc.confidence)
    if weakest.confidence < 65:
        lede += f"最沒把握的是 {label(weakest.day)}。"
    return Briefing(
        roles=roles,
        stages=stage_list,
        headline=headline,
        lede=lede,
        current=current_analysis((upper_days or [None])[0], patterns, southern, forecast[0].form, forecast[0].pop),
        models=models,
        hazards=hazard_list,
        scenarios=scenarios(forecast),
        watch=watch_points(forecast, upper_days, models),
    )
