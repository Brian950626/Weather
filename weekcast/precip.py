"""降水形態:降下來的是雨、是雪,還是兩種都有;以及各種形態在句子裡怎麼說。

模式的「降水量」(mm)把雪也換算成水算在裡面,只看它分不出雨和雪。三套系集都另外提供降雪量
(cm),所以形態由每個成員自己的「降水裡有多少是雪」決定,不用氣溫猜:同樣是 1 度,空氣乾的
時候下的是雪,潮濕的時候下的是雨。只有模式的地形和當地差很多、降雪量不能用的地方,才改用
氣溫推估(見 correct)。

其他模組的句子一律先用「雨」和「涼」寫好,下雪或很冷的日子再用 say() 換成對應的說法。英文、日文的
對照表也用同一個函式展開(見 i18n.bundle),所以三種語言的雨雪說法一定對得起來。
"""

from __future__ import annotations

import re

RAIN, MIXED, SNOW = "rain", "mixed", "snow"
CM_PER_MM = 0.7  # 資料來源的換算:1 mm 的水等於 0.7 cm 的雪
MOSTLY_SNOW, MOSTLY_RAIN = 0.7, 0.3  # 雪佔降水的比例:七成以上算下雪,不到三成算下雨,中間是「雨或雪」
ENOUGH = 0.1  # 有降水的成員不到一成時,不看那幾個成員下什麼,改用氣溫推估
COLD_TMAX = 14.0  # 高溫低於這個溫度時,「變涼」改說「變冷」
ALL_RAIN = 2.5  # 只看氣溫推估時,這個溫度以上全是雨,0 度以下全是雪
ICY = -5.0  # 這個溫度以下不可能是一般的雨
TRACE_MM = 0.3  # 3 小時降水量低於這個值時,雪佔幾成沒有參考價值
HILLS = 500.0  # 公尺;海拔比這高的地方,模式的地面才可能比實際低很多


def snow_fraction(temperature: float) -> float:
    """只看氣溫推估降水裡有幾成是雪:0 度以下全是雪,2.5 度以上全是雨,中間按比例。

    和平地城市的模式資料很接近(2026-12-29 的莫斯科、赫爾辛基、紐約、倫敦,三套系集平均):
    0.5 度時 75%、1 度 57%、1.5 度 40%、2 度 21%。
    """
    return min(1.0, max(0.0, 1 - temperature / ALL_RAIN))


def correct(systems: dict[str, dict[str, list[list]]], elevation: float | None) -> None:
    """修正每 3 小時的降雪量(直接改 systems 裡的 snowfall)。

    氣溫已經由資料來源換算到當地的海拔,降雪量卻沒有,模式的地形和實際差很多時兩者會對不起來。
    每套系集分開檢查,有三種情形(2026-12-29 以實際資料查到):

    - 高山(玉山、合歡山):模式一格有 25 公里寬,山頭被抹平,格子裡還是十幾度,所以當地零下
      4 度了模式還說在下雨。零度以下的降水有一半以上不是雪時,一律改用氣溫推估。平地不這樣做:
      平地零度以下不是雪,通常是真的凍雨。
    - 山邊的低處(札幌、奧斯陸、雷克雅維克):資料來源把高於 0 度時的雪一律歸零,1 度時就變成
      全是雨。同一時間平地的模式資料在 1 度時還有將近六成是雪。0–1.5 度的降水裡完全沒有雪時,
      0 度以上改用氣溫推估,0 度以下照用模式的。
    - 很冷時的毛毛雪:GEFS 在零下 8 度還會把 0.5 mm 以下的降水當成凍毛雨。零下 5 度以下一律當成雪。
    """
    for variables in systems.values():
        rows = list(zip(variables.get("precipitation", []), variables.get("snowfall", []), variables.get("temperature_2m", [])))
        steps = [(cm / CM_PER_MM / mm, t) for row in rows for mm, cm, t in zip(*row) if None not in (mm, cm, t) and mm >= TRACE_MM]
        cold = [s for s, t in steps if t <= 0]
        near = [s for s, t in steps if 0 < t <= 1.5]
        too_low = (elevation or 0) >= HILLS and bool(cold) and sum(cold) / len(cold) < 0.5
        cut_off = bool(near) and max(near) == 0

        def fix(mm, cm, t):
            if None in (mm, cm, t):
                return cm
            if t <= ICY:
                return max(cm, mm * CM_PER_MM)
            return mm * CM_PER_MM * snow_fraction(t) if too_low or (cut_off and t > 0) else cm

        if rows:
            variables["snowfall"] = [[fix(*step) for step in zip(*row)] for row in rows]


def share(water: dict[str, list[float]], snow: dict[str, list[float]], wet: float) -> float | None:
    """有降水的成員裡,雪平均佔降水的幾成(0–1)。

    water、snow 是 {系集: [每個成員的降水量 mm、降雪量 cm]},成員的順序相同。只看降水量達到 wet 的
    成員;每套系集的總權重相同,和其他統計一致。沒有降雪資料,或有降水的成員太少時回傳 None。
    """
    total = weight = 0.0
    known = [system for system in water if len(snow.get(system, [])) == len(water[system])]  # 有(完整)降雪資料的系集
    for system in known:
        amounts = water[system]
        for mm, cm in zip(amounts, snow[system]):
            if mm >= wet:
                total += min(1.0, cm / CM_PER_MM / mm) / len(amounts)
                weight += 1 / len(amounts)
    return total / weight if known and weight / len(known) >= ENOUGH else None


def classify(snow_share: float | None, temperature: float) -> str:
    """降水形態。沒有成員有降水(或沒有降雪資料)時,用氣溫推估真的下的話會是雨還是雪。"""
    if snow_share is None:
        return SNOW if temperature <= 0 else MIXED if temperature <= 2 else RAIN
    return SNOW if snow_share >= MOSTLY_SNOW else RAIN if snow_share < MOSTLY_RAIN else MIXED


def combine(days) -> str:
    """好幾天合起來的形態,days 是一串 (形態, 降水機率)。只看可能有降水的日子;有雨也有雪就是「雨或雪」。"""
    days = list(days)
    forms = {form for form, pop in days if pop >= 0.2} or {form for form, _ in days}
    return forms.pop() if len(forms) == 1 else MIXED if forms else RAIN


# --------------------------------------------------------------------------- #
# 用詞
# --------------------------------------------------------------------------- #

# 「雨」的說法 → 下雪、雨或雪的說法。長的詞先換;「雷雨」不變。
_WORDS: dict[tuple[str, str], dict[str, str]] = {
    ("zh", SNOW): {"雷雨": "雷雨", "日雨量": "日降水量", "不到 1 mm": "不到 1 cm", "雨": "雪"},
    ("zh", MIXED): {
        "雷雨": "雷雨", "下不下雨": "下不下雨雪", "下雨": "下雨或下雪", "降雨": "降水", "雨量": "降水量", "沒有雨量": "沒有降水量", "有雨": "有雨或雪",
        "短暫陣雨": "短暫雨雪", "陣雨": "陣雨或陣雪", "小雨": "小雨或小雪", "大雨": "大雨或大雪", "大雨勢": "大雨雪", "雨勢": "雨雪", "雨": "雨雪",
    },
    ("en", SNOW): {
        "rain": "snow", "Rain": "Snow", "rainy": "snowy", "shower": "snow shower", "showers": "snow showers",
        "Showers": "Snow showers", "drops": "flakes", "under 1 mm": "under 1 cm",
    },
    ("en", MIXED): {"rain": "rain or snow", "Rain": "Rain or snow", "rainy": "rainy or snowy"},
    ("ja", SNOW): {"雷雨": "雷雨", "小雨がぱらつく": "小雪がちらつく", "雨量": "雪の量", "1 mm未満)": "1 cm未満)", "雨": "雪"},
    ("ja", MIXED): {
        "雷雨": "雷雨", "小雨がぱらつく": "小雨や小雪がぱらつく", "にわか雨": "にわか雨や雪", "大雨": "大雨や大雪", "小雨": "小雨や小雪",
        "少雨": "少雨・少雪", "雨量": "降水量", "一時雨": "一時雨か雪", "雨": "雨か雪",
    },
}
# 很冷的日子,「涼」改說「冷」
_CHILL = {
    "zh": {"涼": "冷"},
    "en": {"cooler": "colder", "cool": "cold", "chilly": "cold"},
    "ja": {"涼しく": "寒く", "涼しい": "冷たい", "涼しめ": "寒め"},
}


def _swap(text: str, table: dict[str, str], lang: str) -> str:
    words = "|".join(re.escape(w) for w in sorted(table, key=len, reverse=True))
    edge = r"\b" if lang == "en" else ""  # 英文要整個字才換:terrain 裡的 rain 不算
    return re.sub(f"{edge}(?:{words}){edge}", lambda m: table[m[0]], text)


def say(text: str, form: str = RAIN, cold: bool = False, lang: str = "zh") -> str:
    """把用「雨」「涼」寫的句子換成下雪、雨或雪,或是很冷時的說法。下雨而且不冷時原樣回傳。"""
    if form != RAIN:
        text = _swap(text, _WORDS[lang, form], lang)
    return _swap(text, _CHILL[lang], lang) if cold else text


def variants(zh: str, *others: str) -> list[tuple[str, ...]]:
    """一句話(中文、英文、日文)在下雪、雨或雪、很冷時的各種說法;原文沒有「雨」也沒有「涼」時是空的。"""
    out = {}
    for cold in (False, True):
        for form in (RAIN, SNOW, MIXED):
            text = say(zh, form, cold)
            if text != zh and text not in out:
                out[text] = tuple(say(t, form, cold, lang) for t, lang in zip(others, ("en", "ja")))
    return [(text, *rest) for text, rest in out.items()]


def expand(table: dict[str, list[str]]) -> dict[str, list[str]]:
    """對照表 {中文: [英文, 日文]} 補上下雪與很冷時的說法;已經有的不覆蓋。"""
    out = dict(table)
    for zh, others in table.items():
        for text, *rest in variants(zh, *others):
            out.setdefault(text, rest)
    return out
