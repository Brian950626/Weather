"""白話總結:把各層的分析翻成一般人看得懂的話,並說明對生活的影響。

前面的表格是給想看細節的人;這裡回答三個問題——天氣怎樣、為什麼、
我該怎麼準備——而且不使用「槽」、「輻散」、「平流」這類術語(術語只在
名詞對照裡出現,方便想往回查表格的人)。

幾個原則:

- 門檻和表格上的天氣用語一致(見 analysis.describe_sky):降雨機率 70% 以上
  是「有雨」、40–70% 是「可能有雨」、20–40% 是「偶有陣雨」,讀者不會在同一頁
  看到兩種說法。
- 「為什麼」先講和結果一致的原因,再講相反的因素,並說明為什麼後者沒有
  占上風。高空的訊號常常互相拉扯,只把它們並列,讀起來就是自相矛盾。
- 每一天都要有「怎麼準備」,不下雨也要說一聲不用帶傘。
- 固定的說法不能和降雨機率打架:三成(SETTLED)以上不寫「穩定」,偏多時雨勢不小的日子
  不寫「雨不會太大」。
- 句子先用「雨」「涼」寫,下雪或很冷的日子用 precip.say 換成雪的說法;雪量用公分。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from . import precip as pt
from .analysis import MODERATE_MM, SETTLED, SNOW_MODERATE_CM, DayForecast
from .fmt import num, span
from .periods import PeriodForecast, by_day
from .upper import UpperDay

WET, MAYBE, SHOWERY = 0.7, 0.4, 0.2  # 與 analysis.describe_sky 的門檻相同

GLOSSARY = (
    ("高空槽(槽線)", "高空的低壓帶。它靠近時,前方的空氣被迫上升,容易成雲下雨;通過之後轉為下沉,天氣好轉。"),
    ("高空脊、副熱帶高壓", "高空的高壓帶。空氣下沉、雲長不起來,天氣穩定,夏天常伴隨悶熱。"),
    ("鋒面", "冷空氣和暖空氣的交界。它通過時常有一陣雨,之後風向改變、氣溫下降。"),
    ("東北季風", "秋冬從北方吹來的涼空氣。迎風的北部和東部多雲有雨,背風的中南部通常晴朗。"),
    ("噴流", "約一萬公尺高空的強風帶,時速可超過 200 公里。天氣系統沿著它移動,它靠近時天氣變化快。"),
    ("高層輻散", "高空的空氣向外流出,像抽風機一樣把下面的空氣往上抽,幫助雲雨發展。相反的「輻合」則會壓抑雲雨。"),
    ("暖平流、冷平流", "風把較暖或較冷的空氣吹過來。暖空氣來會升溫、也容易被抬升成雲;冷空氣來會降溫、天氣轉乾。"),
    ("中層濕度", "約三千公尺高的空氣有多潮濕。夠濕,雲才能長高、雨才下得久;太乾,就只有低雲和毛毛雨。"),
    ("K 指數", "衡量大氣容不容易產生雷雨的數字,30 以上表示容易有雷陣雨。"),
    ("系集、成員", "同一個模式用稍微不同的起始條件算幾十次,每一次叫一個成員。大家算出來差不多,預報就可信;差很多,就沒把握。"),
)

# 表格與時間軸上的專業用語 → 一般人看得懂的說法
SYSTEMS = {
    "副熱帶高壓籠罩": "高壓籠罩,天氣穩定、偏暖",
    "高壓脊籠罩": "高壓籠罩,天氣穩定",
    "副熱帶高壓籠罩、水氣偏多": "高壓籠罩,但空氣潮濕,有機會下雨",
    "高壓脊籠罩、水氣偏多": "高壓籠罩,但空氣潮濕,有機會下雨",
    "高空槽接近": "高空有低壓帶靠近,天氣轉不穩定",
    "低壓或鋒面接近": "有低壓或冷暖空氣的交界靠近,天氣轉壞",
    "低壓或熱帶系統接近": "有低壓或颱風類的系統靠近",
    "低壓接近": "有低壓靠近,天氣轉壞",
    "鋒面通過": "冷暖空氣的交界通過,有雨、之後轉涼",
    "東北季風影響": "東北風帶來涼空氣,迎風面多雲有雨",
    "東北季風增強": "東北風增強,變涼、迎風面有雨",
    "鋒後冷空氣影響": "冷空氣影響,偏涼",
    "冷空氣南下": "冷空氣南下,變涼",
    "冷空氣北上": "冷空氣北上,變涼",
    "偏南風回暖": "吹南風,氣溫回升",
    "偏北風回暖": "吹北風,氣溫回升",
    "回暖": "氣溫回升",
    "東北季風減弱、回暖": "東北風減弱,氣溫回升",
    "冷空氣減弱、回暖": "冷空氣減弱,氣溫回升",
    "鋒面接近": "冷暖空氣的交界靠近,有雨,隔天轉涼",
    "水氣偏多、有雨": "空氣潮濕,容易下雨",
    "高壓脊建立": "高壓逐漸增強,天氣轉穩定",
    "高壓脊建立、水氣偏多": "高壓逐漸增強,但空氣潮濕,有機會下雨",
    "天氣穩定": "沒有明顯的天氣系統,天氣穩定",
    "沒有明顯天氣系統,局部短暫雨": "沒有明顯的天氣系統,局部有短暫陣雨",
}
# 鋒面或低壓來了不一定會下雨。降雨機率低於左邊的值時,改用右邊的說明
LESS_RAIN = (
    (SETTLED, {"鋒面通過": "冷暖空氣的交界通過,但不太會下雨,之後轉涼", "低壓接近": "有低壓靠近,但不太會下雨"}),
    (WET, {"鋒面通過": "冷暖空氣的交界通過,可能有雨、之後轉涼", "鋒面接近": "冷暖空氣的交界靠近,可能有雨,隔天轉涼"}),
)
# 名稱本身寫到雨的,另外有下雪、雨或雪的版本(例如「水氣偏多、有雪」)
SYSTEMS |= {pt.say(name, form): pt.say(words, form) for name, words in SYSTEMS.items() if "雨" in name for form in (pt.SNOW, pt.MIXED)}

# 給「這些數字怎麼看」用的說明,和程式的門檻一致
HOW_TO_READ = (
    ("降雨機率", "70% 以上寫「有雨」,40–70% 是「可能有雨」,20–40% 是「偶有陣雨」,20% 以下不太會下。機率高不代表雨大,要一起看雨量。"),
    ("雨量(毫米)", "一整天不到 1 毫米幾乎沒感覺;1–5 毫米是地面會濕的小雨;5–15 毫米需要撐傘;15–40 毫米雨勢明顯;40 毫米以上是大雨。"),
    ("時段降雨", "每天分成凌晨 0–6 點、上午 6–12 點、下午 12–18 點、晚上 18–24 點四段,各段的數字是這 6 小時內下雨(0.5 毫米以上)的機率。柱子或橫條的深色部分是下到 5 毫米以上、需要撐傘的機率;雨可能更大時會再列出 15 毫米以上的機率。三天以後的時段只當參考。"),
    ("括號裡的範圍", "例如「28(27–29)」:最可能是 28 度,十次裡約有八次會落在 27 到 29 度之間。範圍越寬,越沒把握。"),
    ("信心度", "看各個模式的意見是否一致。格子越多越一致;它不是命中率,信心高也可能報錯。"),
    ("風速(公里/小時)", "12 以下是微風;12–28 樹葉會搖、感覺得到風;29–49 風偏大,撐傘吃力;50 以上是強風,騎車要小心。"),
    ("顏色", "綠色代表降雨,紅色是高溫,藍色是低溫。"),
)
# 這一週可能下雪的地點,在「雨量」後面多這兩條
HOW_TO_READ_SNOW = (
    ("雨和雪怎麼分", "看模式給的降雪量;模式在高山和山邊常把雪當成雨,這時改用當地每 3 小時的氣溫修正。降水裡七成以上是雪就寫「雪」、畫雪花,不到三成寫「雨」,中間寫「雨或雪」。機率的算法和門檻都和下雨相同。"),
    ("降雪量(公分)", "降水 1 毫米約等於 0.7 公分的雪。一整天 1–3 公分是薄薄一層,3–8 公分會積起來,8–15 公分雪勢明顯,15 公分以上是大雪。雪會融化、壓實,實際的積雪通常比較薄。"),
)


def _label(day: str) -> str:
    d = date.fromisoformat(day)
    return f"{d.month}/{d.day}({'一二三四五六日'[d.weekday()]})"


def system_words(headline: str, form: str = pt.RAIN, cold: bool = False, pops: dict[str, float] | None = None) -> str:
    """把「高空槽接近 → 鋒面通過、東北季風增強」這類標題逐段翻成白話。

    form、cold 是那段日子下雨還是下雪、冷不冷;pops 是 {系統名稱: 那個系統的日子裡最高的降雨機率}。
    """
    # 名稱裡已經寫明雨或雪的(例如「水氣偏多、有雪」)照名稱,不跟著 form
    def say(name: str, pop: float) -> str:
        text = next((table[name] for limit, table in LESS_RAIN if pop < limit and name in table), SYSTEMS.get(name, name))
        return pt.say(text, pt.RAIN if "雨" in name or "雪" in name else form, cold)

    steps = []
    for step in headline.split("→"):
        pop = (pops or {}).get(step.strip(), 1.0)
        parts, words = [p.strip() for p in step.split("、")], []
        i = 0
        while i < len(parts):
            # 「東北季風減弱、回暖」這類名稱本身含頓號,先試兩段合起來
            pair = "、".join(parts[i:i + 2])
            if i + 1 < len(parts) and pair in SYSTEMS:
                words.append(say(pair, pop))
                i += 2
            else:
                words.append(say(parts[i], pop))
                i += 1
        steps.append(";".join(words))
    return ",接著".join(steps)


def rain_words(mm: float) -> str:
    if mm < 1:
        return "幾乎沒有雨"
    if mm < 5:
        return "地面會濕的小雨"
    if mm < 15:
        return "需要撐傘的雨"
    if mm < 40:
        return "雨勢明顯"
    return "大雨"


def snow_words(cm: float) -> str:
    if cm < 3:
        return "薄薄一層的小雪"
    if cm < 8:
        return "會積起來的雪"
    if cm < 15:
        return "雪勢明顯"
    return "大雪"


def sleet_words(mm: float) -> str:
    """雨或雪都有可能的日子,用換算成水的量來說。"""
    if mm < 5:
        return "不大的雨雪"
    if mm < 15:
        return "需要撐傘的雨雪"
    if mm < 40:
        return "雨雪明顯"
    return "很大的雨雪"


def wind_words(kmh: float) -> str:
    if kmh < 12:
        return "微風"
    if kmh < 29:
        return "有風"
    if kmh < 50:
        return "風偏大"
    return "強風"


# --------------------------------------------------------------------------- #
# 每一天
# --------------------------------------------------------------------------- #


@dataclass
class PlainDay:
    day: str
    weather: str  # 這天天氣怎樣
    why: str  # 為什麼(高空在做什麼)
    advice: list[str] = field(default_factory=list)  # 該怎麼準備
    caution: str = ""  # 預報有多可靠

    def text(self) -> str:
        parts = [f"{_label(self.day)}:{self.weather}"]
        if self.why:
            parts.append(f"原因:{self.why}")
        if self.advice:
            parts.append("建議:" + "、".join(self.advice) + "。")
        if self.caution:
            parts.append(self.caution)
        return "".join(parts)


def _kind(fc: DayForecast) -> str:
    return "wet" if fc.pop >= WET else "maybe" if fc.pop >= MAYBE else "dry"


def _when(cells: dict[str, PeriodForecast] | None) -> str:
    """雨主要落在一天的哪個時段。"""
    if not cells:
        return ""
    rated = [(c.pop, name) for name, c in cells.items() if c.pop is not None]
    if not rated:
        return ""
    wet = [name for pop, name in rated if pop >= 0.5]
    if len(wet) >= 3:
        return "幾乎整天都可能下"
    if wet:
        return "主要在" + "和".join(wet)
    top = max(rated)
    return f"比較可能在{top[1]}" if top[0] >= 0.3 else ""


def _cold(fc: DayForecast) -> bool:
    return fc.tmax.p50 < pt.COLD_TMAX


def _in_cm(fc: DayForecast) -> bool:
    """這一天的量用降雪公分數來說;雨、雨或雪用換算成水的毫米數。"""
    return fc.form == pt.SNOW and fc.snow is not None


def _heavy(fc: DayForecast) -> bool:
    """偏多的情況下會不會下得很大:雨 30 毫米以上,雪 10 公分以上。"""
    return fc.snow.p90 >= 10 if _in_cm(fc) else fc.precip.p90 >= 30


def sizable(fc: DayForecast) -> bool:
    """雨勢明顯的日子:天氣用語已經是「明顯降雨」以上,或偏多時會下得很大。這時不能寫「雨不會太大」。"""
    return (fc.snow.p50 >= SNOW_MODERATE_CM if _in_cm(fc) else fc.precip.p50 >= MODERATE_MM) or _heavy(fc)


def _amount(fc: DayForecast) -> str:
    """有下的話會下多少,接在「多半」後面。"""
    middle = fc.snow.p50 if _in_cm(fc) else fc.precip.p50
    if middle < 1:
        return pt.say("雨量很少", fc.form)
    words = (snow_words if _in_cm(fc) else rain_words if fc.form == pt.RAIN else sleet_words)(middle)
    return f"{'' if words.endswith('明顯') else '是'}{words}(約 {num(middle)} {'公分' if _in_cm(fc) else '毫米'})"


def _weather(fc: DayForecast, previous: DayForecast | None, cells) -> str:
    say = lambda text: pt.say(text, fc.form, _cold(fc))
    temps = f"白天約 {num(fc.tmax.p50)} 度、清晨約 {num(fc.tmin.p50)} 度"
    if fc.pop >= WET:
        rain = f"{say('會下雨')}(機率 {fc.pop:.0%}),多半{_amount(fc)}"
        if _heavy(fc):
            most = f"{num(fc.snow.p90)} 公分" if _in_cm(fc) else f"{num(fc.precip.p90)} 毫米"
            rain += f",{say('雨多的話可能到')} {most}"
    elif fc.pop >= MAYBE:
        rain = f"{say('可能下雨')}(機率 {fc.pop:.0%}),有下的話多半{_amount(fc)}"
    elif fc.pop >= SHOWERY:
        rain = f"{say('大致不會下雨,但可能有短暫陣雨')}(機率 {fc.pop:.0%})"
    else:
        cover = fc.cloud.p50 if fc.cloud else 50
        rain = say("天氣晴朗" if cover < 40 else "多雲,不太會下雨" if cover < 85 else "陰天,但不太會下雨")
    when = _when(cells) if fc.pop >= SHOWERY else ""
    change = ""
    if previous is not None:
        delta = fc.tmax.p50 - previous.tmax.p50
        if delta <= -3:
            change = f",{say('比前一天涼')} {num(-delta)} 度"
        elif delta >= 3:
            change = f",比前一天暖 {num(delta)} 度"
    return f"{rain}{',' + when if when else ''};{temps}{change}。"


def _factors(up: UpperDay) -> tuple[list[str], list[str]]:
    """高空的因素分成兩邊:幫助下雨的、壓抑下雨的。"""
    helps, blocks = [], []
    if up.regime == "槽線過境":
        helps.append("高空的低壓帶正好通過上空")
    elif up.regime == "槽前" and up.trough is not None and up.trough >= -15:
        helps.append("高空有一道低壓帶從西邊靠近,它前方的空氣會上升")
    elif up.regime == "槽後":
        blocks.append("高空的低壓帶已經通過,後方的空氣下沉")
    elif up.regime == "脊線上":
        blocks.append("高空是高壓,空氣下沉")
    if up.subtropical_high and up.regime != "脊線上":
        blocks.append("上空有副熱帶高壓,空氣下沉")
    if up.div250 is not None and up.div250 >= 0.3:
        helps.append("更高處的強風正把空氣往外抽,帶動下方空氣上升")
    elif up.div250 is not None and up.div250 <= -0.3:
        blocks.append("更高處的空氣在堆積,往下壓")
    if up.tadv850 is not None and up.tadv850 >= 1.5:
        helps.append("低空有較暖的空氣移入")
    if up.moisture == "深厚":
        helps.append("從低空到高空都很潮濕")
    elif up.moisture == "乾燥":
        blocks.append("空氣偏乾")
    if up.wind925 is not None and up.rh850 is not None and up.wind925 >= 8 and up.rh850 >= 80:
        helps.append("低空風強又潮濕,迎風的山坡和海岸容易有雨")
    return helps, blocks


def _why(up: UpperDay | None, fc: DayForecast, previous_up: UpperDay | None = None) -> str:
    if up is None:
        return ""
    helps, blocks = _factors(up)
    shallow = up.moisture == "淺層"
    kind, showery, stormy = _kind(fc), fc.pop >= SHOWERY, up.k is not None and up.k >= 30
    join = lambda items: ";".join(items)
    if kind == "wet" or (kind == "maybe" and not helps and sizable(fc)):
        text = f"會下雨,是因為{join(helps)}。" if helps else "低空有足夠的水氣成雲下雨。"
        limits = list(blocks)
        if shallow:
            limits.append("只有低空潮濕、高處乾燥,雲長不高")
        if limits and sizable(fc):
            text += f"不過{join(limits)},多少會抑制雨勢。"
        elif limits:
            text += f"不過{join(limits)},所以雨不會太大" + (",也不容易有雷雨。" if fc.form == pt.RAIN and not stormy else "。")
    elif kind == "maybe":
        if helps and (blocks or shallow):
            limits = blocks + (["只有低空潮濕、高處乾燥,雲長不高"] if shallow else [])
            text = f"有機會下雨,因為{join(helps)};但{join(limits)},所以不一定下得起來。"
        elif helps:
            text = f"有機會下雨,因為{join(helps)}。"
        else:
            text = "低空有一些水氣,可能飄點雨" + (f";但{join(blocks)},雨下不大。" if blocks else "。")
    else:
        result = "頂多有短暫陣雨" if showery else "不太會下雨"
        if blocks:
            text = f"{'雨下不太起來' if showery else '不太會下雨'},因為{join(blocks)},雲不容易發展。"
            if helps:
                text += f"雖然{join(helps)},但{result if showery else '還不足以下雨'}。"
        elif helps:
            reason = "水氣只在低空、雲長不高" if shallow else "上升的力量不夠強"
            text = f"雖然{join(helps)},但{reason},所以{result}。"
        else:
            text = f"高空沒有明顯的天氣系統,{result if showery else '天氣平穩'}。"
    if stormy and fc.pop >= MAYBE:
        text += "大氣不穩定,下雨時可能伴隨打雷。"
    if previous_up is not None and up.t925 is not None and previous_up.t925 is not None and up.t925 - previous_up.t925 <= -3:
        text += "靠近地面有一波冷空氣移入,所以氣溫下降。"
    elif up.tadv850 is not None and up.tadv850 <= -1.5:
        text += "低空有較冷的空氣移入。"
    return pt.say(text, fc.form)


def _advice(fc: DayForecast, previous: DayForecast | None, up: UpperDay | None) -> list[str]:
    out = []
    snow = fc.form == pt.SNOW
    if fc.pop >= WET:
        out.append("出門穿防滑的鞋子" if snow else "出門帶傘")
        if _heavy(fc):
            out.append("留意積雪影響交通" if snow else pt.say("留意較大雨勢,低窪處小心積水", fc.form))
    elif fc.pop >= MAYBE:
        out.append("可能下雪,穿防滑的鞋子" if snow else "帶把傘備用")
    elif fc.pop >= SHOWERY:
        out.append("偶爾飄雪,不太影響外出" if snow else "包包放把摺疊傘就夠了")
    else:
        out.append("不用帶傘")
    if fc.form == pt.MIXED and fc.pop >= MAYBE:
        out.append("路面濕滑要小心")
    if up is not None and up.k is not None and up.k >= 30 and fc.pop >= MAYBE:
        out.append("打雷時避免待在空曠處")
    if previous is not None and fc.tmax.p50 - previous.tmax.p50 <= -3:
        out.append("明顯變冷,多穿一層" if _cold(fc) else "明顯變涼,加件外套")
    if round(fc.tmax.p50) <= 0:  # 和畫面上四捨五入後的度數一致
        out.append("整天在冰點以下,注意保暖和路面結冰")
    elif round(fc.tmin.p50) < 0:
        out.append("早晚在冰點以下,注意保暖和路面結冰")
    elif fc.tmin.p50 < 14:
        out.append("整天偏冷,注意保暖" if _cold(fc) else "早晚偏冷,注意保暖")
    if fc.tmax.p50 >= 33:
        out.append("天氣炎熱,注意防曬和補充水分")
    elif fc.tmax.p50 - fc.tmin.p50 >= 9:
        out.append("日夜溫差大,採洋蔥式穿法")
    if fc.windy:
        out.append("風大,騎車和海邊活動要小心")
    # 太冷、太熱或風大時,沒下雨也稱不上適合戶外活動
    if fc.pop < SHOWERY and (fc.cloud is None or fc.cloud.p50 < 75) and pt.COLD_TMAX <= fc.tmax.p50 < 33 and not fc.windy:
        out.append("適合戶外活動和曬衣服")
    return out


def _unsure(fc: DayForecast) -> bool:
    return fc.confidence_label in ("低", "中低")


def _caution(fc: DayForecast) -> str:
    if _unsure(fc):
        return "(各模式對這天的看法不一致,預報可能再變,請之後再確認。)"
    if fc.lead >= 5:
        return "(距離現在較遠,細節還會調整。)"
    return ""


def plain_days(
    forecast: list[DayForecast],
    upper_days: list[UpperDay] | None = None,
    period_list: list[PeriodForecast] | None = None,
    southern: bool = False,
) -> list[PlainDay]:
    uppers = {u.day: u for u in upper_days or []}
    cells = by_day(period_list) if period_list else {}
    out, previous, previous_up = [], None, None
    for fc in forecast:
        up = uppers.get(fc.day)
        out.append(
            PlainDay(
                day=fc.day,
                weather=_weather(fc, previous, cells.get(fc.day)),
                why=_why(up, fc, previous_up),
                advice=_advice(fc, previous, up),
                caution=_caution(fc),
            )
        )
        previous, previous_up = fc, up
    return out


# --------------------------------------------------------------------------- #
# 整週
# --------------------------------------------------------------------------- #


@dataclass
class WeekSummary:
    """整週的總結:先講結論,再講經過、原因與要注意的事。"""

    headline: str  # 一句話
    story: list[str]  # 依時間順序,一段天氣一句
    cause: str  # 為什麼(白話)
    watch: list[str]  # 最需要注意的事

    def text(self) -> str:
        parts = [self.headline, "".join(self.story)]
        if self.cause:
            parts.append(self.cause)
        if self.watch:
            parts.append("要注意:" + ";".join(self.watch) + "。")
        return "".join(parts)


def _span(days: list[DayForecast]) -> str:
    return _label(days[0].day) if len(days) == 1 else f"{_label(days[0].day)}到{_label(days[-1].day)}"


def _spans(days: list[DayForecast]) -> str:
    """把不一定連續的日子寫成「11/14(六)到11/15(日)、11/18(三)」。"""
    runs: list[list[DayForecast]] = []
    for fc in days:
        if runs and fc.lead == runs[-1][-1].lead + 1:
            runs[-1].append(fc)
        else:
            runs.append([fc])
    return "、".join(_span(run) for run in runs)


def _temps(days: list[DayForecast]) -> str:
    low, high = min(f.tmax.p50 for f in days), max(f.tmax.p50 for f in days)
    return f"白天約 {num(high) if num(high) == num(low) else span(low, high)} 度"


def _form(days: list[DayForecast]) -> str:
    """幾天合起來是下雨、下雪,還是都有。"""
    return pt.combine((f.form, f.pop) for f in days)


def _segment(days: list[DayForecast], previous: list[DayForecast] | None) -> str:
    kind = _kind(days[0])
    if kind == "wet":
        light = all(f.snow.p50 < 3 if _in_cm(f) else f.precip.p50 < 5 for f in days)
        what = "會下雨" + (",雨勢可能不小" if any(map(_heavy, days)) else ",但雨量不大" if light else "")
    elif kind == "maybe":
        what = "雲多、可能下雨"
    else:
        showery = any(f.pop >= SHOWERY for f in days)
        cover = [f.cloud.p50 for f in days if f.cloud]
        sky = "多雲到晴" if cover and sum(cover) / len(cover) < 70 else "雲量偏多"
        settled = "天氣穩定、" if all(f.pop < SETTLED for f in days) else ""
        what = settled + sky + (",偶爾有短暫陣雨" if showery else ",不太會下雨")
    change = ""
    if previous:
        delta = days[0].tmax.p50 - previous[-1].tmax.p50
        if delta <= -3:
            change = ",而且明顯變涼"
        elif delta >= 3:
            change = ",氣溫回升"
    lead = "接著 " if previous else ""
    return f"{lead}{_span(days)}{pt.say(what + change, _form(days), _cold(days[0]))},{_temps(days)}。"


def _headline(forecast: list[DayForecast]) -> str:
    unsettled = [f for f in forecast if _kind(f) != "dry"]
    return pt.say(_rain_headline(forecast, unsettled), _form(unsettled or forecast))


def _rain_headline(forecast: list[DayForecast], unsettled: list[DayForecast]) -> str:
    rainy = [f for f in forecast if _kind(f) == "wet"]
    dry = [f for f in forecast if _kind(f) == "dry"]
    calm = all(f.pop < SETTLED for f in dry)  # 不算會下雨的那幾天,是不是也都稱得上「穩定」
    if not unsettled:
        showery = [f for f in forecast if f.pop >= SHOWERY]
        if not showery:
            return "未來一週天氣穩定,幾乎不會下雨。"
        return f"未來一週大致穩定,只有{_spans(showery)}可能有短暫陣雨。" if len(showery) * 2 <= len(forecast) else "未來一週頂多有短暫陣雨。"
    if len(rainy) == len(forecast):
        return "未來一週幾乎天天都會下雨。"
    # 把一週看成「穩定」和「不穩定」交替的幾段;只有兩段、不穩定的也不只一天時才說前好後壞
    blocks = []
    for fc in forecast:
        steady = _kind(fc) == "dry"
        if not blocks or blocks[-1] != steady:
            blocks.append(steady)
    if len(unsettled) > 1 and blocks == [True, False]:
        return f"未來一週前好後壞:前面幾天{'穩定' if calm else '頂多有短暫陣雨'},{_label(unsettled[0].day)}起{'轉為有雨' if rainy else '可能下雨'}。"
    if len(unsettled) > 1 and blocks == [False, True]:
        return f"未來一週前壞後好:前面幾天{'有雨' if rainy else '可能下雨'},{_label(dry[0].day)}起{'轉為穩定' if calm else '頂多有短暫陣雨'}。"
    if not dry:
        return f"未來一週天氣都不穩定,{_spans(rainy)}最容易下雨。" if rainy else "未來一週天氣都不太穩定,每天都可能下雨。"
    if len(dry) >= len(unsettled):
        falls = f"{_spans(unsettled)}{'會' if rainy else '可能'}下雨"
        return f"未來一週大致穩定,只有{falls}。" if calm else f"未來一週只有{falls},其他日子頂多有短暫陣雨。"
    return f"未來一週多雨,只有{_spans(dry)}{'比較穩定' if calm else '雨比較少'}。"


def week_summary(forecast: list[DayForecast], upper_days: list[UpperDay] | None = None) -> WeekSummary | None:
    if not forecast:
        return None
    rainy = [f for f in forecast if _kind(f) == "wet"]

    # 連續幾天天氣相同(會下、可能下、不太會下)的合成一段;下雨轉下雪時分開說
    same = lambda a, b: _kind(a) == _kind(b) and (_kind(a) == "dry" or a.form == b.form)
    groups: list[list[DayForecast]] = []
    for fc in forecast:
        if groups and same(groups[-1][-1], fc):
            groups[-1].append(fc)
        else:
            groups.append([fc])
    story = [_segment(g, groups[i - 1] if i else None) for i, g in enumerate(groups)]

    cause = ""
    if upper_days:
        chilly = {f.day for f in forecast if _cold(f)}
        gap = lambda f, u: (date.fromisoformat(f.day) - date.fromisoformat(u.day)).days
        # 槽線接近的當天或隔天真的變天,才說它是天氣轉壞的原因
        approaching = [u for u in upper_days if u.lift and u.regime in ("槽前", "槽線過境")
                       and any(_kind(f) != "dry" and 0 <= gap(f, u) <= 1 for f in forecast)]
        stable = [u for u in upper_days if u.outlook == "stable"]
        shallow = {u.day for u in upper_days if u.outlook == "shallow"}
        cold = [b for a, b in zip(upper_days, upper_days[1:]) if a.t925 is not None and b.t925 is not None and b.t925 - a.t925 <= -3]
        notes = []
        if approaching:
            notes.append(f"{_label(approaching[0].day)}前後有一道高空的低壓帶接近,是天氣轉壞的主因")
        if cold:
            notes.append(pt.say(f"{_label(cold[0].day)}有一波冷空氣從近地面移入,所以會變涼", cold=cold[0].day in chilly))
        if rainy and not any(map(sizable, rainy)) and sum(f.day in shallow for f in rainy) * 2 > len(rainy):
            notes.append(pt.say("下雨的日子多半是低雲帶來的小雨,不是大範圍的強降雨", _form(rainy)))
        settled = sum(f.pop < SETTLED for f in forecast)
        if len(stable) * 2 >= len(upper_days) and not approaching and settled * 2 > len(forecast):
            notes.append("高空的空氣多半在下沉,所以" + ("天氣穩定" if settled == len(forecast) else "多數日子天氣穩定"))
        if notes:
            cause = "原因:" + ";".join(notes) + "。"

    watch = []
    heavy = [f for f in forecast if f.pop >= MAYBE and _heavy(f)]
    if heavy:
        watch.append(_spans(heavy) + pt.say("雨勢可能較大", _form(heavy)))
    cooling = [b for a, b in zip(forecast, forecast[1:]) if b.tmax.p50 - a.tmax.p50 <= -3]
    if cooling:
        watch.append(_spans(cooling) + pt.say("明顯變涼,記得加衣服", cold=all(map(_cold, cooling))))
    hot = [f for f in forecast if f.tmax.p50 >= 33]
    if hot:
        watch.append(_spans(hot) + "很熱,注意防曬補水")
    windy = [f for f in forecast if f.windy]
    if windy:
        watch.append(_spans(windy) + "風大")
    unsure = [f for f in forecast if _unsure(f)]
    if unsure:
        watch.append(_spans(unsure) + "的預報還不確定,出門前再看一次")
    return WeekSummary(_headline(forecast), story, cause, watch)


def overview(forecast: list[DayForecast], upper_days: list[UpperDay] | None) -> str:
    """整週的總結,一段文字。"""
    summary = week_summary(forecast, upper_days)
    return summary.text() if summary else ""
