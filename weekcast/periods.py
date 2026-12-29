"""時段預報:把每一天拆成凌晨、上午、下午、晚上四段。

逐日預報看不出雨是早上下還是晚上下。這裡用每 3 小時一筆的系集資料,
以同樣的方法(所有成員合併、各系集等權重)算出每個 6 小時時段的氣溫、
降雨機率、雨量多寡(下到 5 mm、15 mm 以上的機率)、雨或雪與雲量。

時效越遠,時段的可信度下降得比整天快:鋒面晚到半天,整天的預報仍然對,
時段預報卻會整個錯開。

時間標記的意義(2026-11-12 以逐時資料實測核對):

- 雨量是「往前累積」:標示 15:00 的那一筆是 12–15 時下的雨,不是 15–18 時。
  所以 12–18 時的雨量要取標示 15:00 與 18:00 的兩筆,晚上的最後一筆是隔天 00:00。
- 氣溫與雲量是該時刻的瞬間值,12–18 時取標示 12:00 與 15:00 的兩筆。
- 時區與 UTC 的差不是 3 小時的倍數時(台灣是 +8),每一筆實際上再早 1–2 小時,
  這是資料來源對齊 UTC 的結果,無法再修正。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from . import precip as pt
from .analysis import Ensemble, Spread, _section, describe_sky, wfraction
from .systems import PERIOD_VARS

PERIODS = (("凌晨", 0, 6), ("上午", 6, 12), ("下午", 12, 18), ("晚上", 18, 24))
RAIN_MM = 0.5  # 6 小時內達此雨量算有雨(逐日用 1 mm,時段較短所以門檻較低)
# 雨量多寡的兩個門檻(6 小時):5 mm 是出門要撐傘的雨,15 mm 是雨勢明顯、路面積水的雨
UMBRELLA_MM = 5.0
HEAVY_MM = 15.0


@dataclass
class PeriodForecast:
    day: str
    name: str  # 凌晨 / 上午 / 下午 / 晚上
    start: int  # 起始時刻(當地時間)
    temp: Spread | None
    precip: Spread | None  # 資料不足以涵蓋整個時段時是 None
    pop: float | None
    cloud: Spread | None
    sky: str = ""
    pop_5mm: float | None = None  # 6 小時雨量達 UMBRELLA_MM 的成員比例
    pop_15mm: float | None = None  # 6 小時雨量達 HEAVY_MM 的成員比例
    form: str = pt.RAIN  # 降水形態:rain、mixed(雨或雪)、snow
    snow: Spread | None = None  # 6 小時降雪量,cm


def _pool(by_system: dict[str, list[float]]):
    return [(v, 1 / len(values) / len(by_system)) for values in by_system.values() for v in values]


def _systems(raw: dict) -> dict[str, dict[str, list[list]]]:
    """各系集每 3 小時的資料。降雪量已依當地氣溫修正;資料裡偶爾出現的 -0.1 mm 之類的負雨量當成 0。"""
    systems = _section(raw, "hourly", PERIOD_VARS)
    for variables in systems.values():
        for var in ("precipitation", "snowfall"):
            if var in variables:
                variables[var] = [[v if v is None or v > 0 else 0.0 for v in series] for series in variables[var]]
    pt.correct(systems, raw.get("elevation"))
    return systems


def _steps(stamps: list[datetime], begin: datetime, finish: datetime) -> list[int]:
    """累積量(雨、雪)在 begin 到 finish 之間的各筆;資料沒有涵蓋整段時是空的。

    每一筆是它之前一個時間步累積的,所以取 (begin, finish]。
    """
    step = stamps[1] - stamps[0] if len(stamps) > 1 else timedelta(hours=3)
    inside = [i for i, t in enumerate(stamps) if begin < t <= finish]
    return inside if len(inside) * step >= finish - begin else []


def refine_daily(ens: Ensemble, raw: dict) -> None:
    """用每 3 小時的資料重新加總每個成員每天的降水量與降雪量(直接改 ens)。

    資料來源的每日雨量不是當地 0–24 時的量:它把「標示時間落在那一天」的各筆加起來,而每一筆都是
    之前幾小時累積的。結果 ECMWF 與 GEFS 整整早 3 小時,AIFS 每 6 小時才一筆,早 6–9 小時,傍晚下的雨
    會算到隔天(2026-12-29 用 20 個地點核對,往前挪之後誤差都是 0%)。自己加總就沒有這個問題,
    整天的雨雪和四個時段也會一致。沒有涵蓋到的日子保留原本的值。
    """
    stamps = [datetime.fromisoformat(t) for t in raw["hourly"]["time"]]
    midnights = [datetime.fromisoformat(day) for day in ens.days]
    windows = [_steps(stamps, midnight, midnight + timedelta(days=1)) for midnight in midnights]
    for system, variables in _systems(raw).items():
        for var, daily in (("precipitation", "precipitation_sum"), ("snowfall", "snowfall_sum")):
            members, totals = variables.get(var, []), ens.daily.get(system, {}).get(daily, [])
            if len(members) != len(totals):
                continue
            for m, series in enumerate(members):
                got = [[series[i] for i in window if i < len(series)] for window in windows]
                totals[m] = [
                    sum(part) if part and len(part) == len(window) and None not in part else total
                    for part, window, total in zip(got, windows, totals[m])
                ]


def period_forecast(raw: dict, days: int | None = None) -> list[PeriodForecast]:
    """由 client.fetch_periods() 的結果算出各時段的預報。"""
    times = raw["hourly"]["time"]
    systems = _systems(raw)
    stamps = [datetime.fromisoformat(t) for t in times]
    day_list = list(dict.fromkeys(t[:10] for t in times))[: days or None]
    out = []
    for day in day_list:
        midnight = datetime.fromisoformat(day)
        for name, start, end in PERIODS:
            begin, finish = midnight + timedelta(hours=start), midnight + timedelta(hours=end)
            instant = [i for i, t in enumerate(stamps) if begin <= t < finish]
            if not instant:
                continue
            accumulated = _steps(stamps, begin, finish)

            def by_member(var, reducer, steps):
                by_system = {}
                for system, variables in systems.items():
                    values = []
                    for member in variables.get(var, []):
                        got = [member[i] for i in steps if i < len(member) and member[i] is not None]
                        if len(got) == len(steps):
                            values.append(reducer(got))
                    if values:
                        by_system[system] = values
                return by_system

            mean = lambda xs: sum(xs) / len(xs)
            water = by_member("precipitation", sum, accumulated) if accumulated else {}
            flakes = by_member("snowfall", sum, accumulated) if accumulated else {}
            rain, temp = _pool(water), _pool(by_member("temperature_2m", mean, instant))
            if not rain and not temp:
                continue
            row = PeriodForecast(
                day=day,
                name=name,
                start=start,
                temp=Spread.of(temp),
                precip=Spread.of(rain),
                pop=wfraction(rain, lambda v: v >= RAIN_MM) if rain else None,
                cloud=Spread.of(_pool(by_member("cloud_cover", mean, instant))),
                pop_5mm=wfraction(rain, lambda v: v >= UMBRELLA_MM) if rain else None,
                pop_15mm=wfraction(rain, lambda v: v >= HEAVY_MM) if rain else None,
            )
            if row.pop is not None and row.precip is not None:
                row.snow = Spread.of(_pool(flakes))
                row.form = pt.classify(pt.share(water, flakes, RAIN_MM), row.temp.p50 if row.temp else 10.0)
                # describe_sky 的雨量門檻是整天的量,時段只有四分之一天,換算後再判斷
                whole_day = lambda s: s and Spread(s.p10 * 4, s.p50 * 4, s.p90 * 4)
                row.sky = describe_sky(row.pop, whole_day(row.precip), row.cloud, row.form, whole_day(row.snow))
            out.append(row)
    return out


def by_day(rows: list[PeriodForecast]) -> dict[str, dict[str, PeriodForecast]]:
    table: dict[str, dict[str, PeriodForecast]] = {}
    for row in rows:
        table.setdefault(row.day, {})[row.name] = row
    return table
