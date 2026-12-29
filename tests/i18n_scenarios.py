"""隨機產生各種天氣情境,跑過所有會產生文字的程式,收集網頁上會出現的每一段中文。

翻譯測試用它檢查:程式產生的每一句話,切換成英文或日文後都要整句翻好,不能留下中文、也不能半中半英。
情境用固定的亂數種子產生,每次跑的內容都一樣。
"""
from __future__ import annotations

import random
import re
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser

from weekcast import analysis, briefing, history, periods, plain, precip, report, site, upper, verify
from weekcast.analysis import DayForecast, DayPattern, Scenario, Spread
from weekcast.upper import UpperDay, WindShift

MODELS = ["ECMWF", "GEFS", "AIFS"]
HAN = re.compile(r"[㐀-鿿]")


class _Scenario:
    def __init__(self, rng: random.Random):
        self.r = rng

    def spread(self, mid, width, lo=None):
        r = self.r
        a, b = mid - width * r.random(), mid + width * r.random()
        if lo is not None:
            a, mid, b = max(lo, a), max(lo, mid), max(lo, b)
        return Spread(round(a, 1), round(mid, 1), round(b, 1), round((a + mid) / 2, 1), round((mid + b) / 2, 1))

    def days(self, start: date, n=7):
        r, out = self.r, []
        base = r.choice([-8, 0, 5, 12, 18, 24, 30, 35])
        for i in range(n):
            hi = base + r.uniform(-6, 6)
            lo = hi - r.uniform(2, 13)
            pop = r.choice([0.0, 0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.9, 1.0, r.random()])
            p50 = r.choice([0, 0.4, 2, 4, 8, 12, 20, 35, 60]) * (pop > 0.2)
            precip_mm = Spread(0, p50, p50 * r.uniform(1, 4) + r.choice([0, 5, 25, 45]), p50 / 2, p50 * 1.5)
            mods = MODELS[: r.choice([1, 2, 3, 3, 3])]
            conf = r.randint(15, 95)
            wind = self.spread(r.choice([5, 15, 30, 45]), 10, 0) if r.random() < 0.9 else None
            gust = self.spread(r.choice([20, 40, 60, 80]), 20, 0) if wind and r.random() < 0.9 else None
            cloud = self.spread(r.choice([10, 30, 50, 70, 90]), 20, 0) if r.random() < 0.95 else None
            # 冷的地方下雨、下雪或雨雪都有可能;雪量照資料來源的換算(1 mm = 0.7 cm)
            form = r.choice([precip.SNOW, precip.SNOW, precip.MIXED, precip.RAIN]) if hi <= 5 else precip.RAIN
            snow = Spread(*(round(v * 0.7, 1) for v in (precip_mm.p10, precip_mm.p50, precip_mm.p90, precip_mm.p25, precip_mm.p75)))
            scen = Scenario(round(hi - 3), r.choice([0.3, 0.45, 0.6]), round(hi + 2), r.choice([0.3, 0.4, 0.55])) if r.random() < 0.3 else None
            fc = DayForecast(
                day=(start + timedelta(days=i)).isoformat(), lead=i, tmax=self.spread(hi, 4), tmin=self.spread(lo, 3),
                precip=precip_mm, pop=pop, pop_moderate=pop * 0.5, pop_heavy=r.choice([0, 0, 0, 0.05, 0.12, 0.3]),
                wind=wind, gust=gust, cloud=cloud,
                system_tmax={m: hi + r.uniform(-3, 3) for m in mods},
                system_pop={m: min(1, max(0, pop + r.uniform(-0.6, 0.6))) for m in mods},
                members=r.choice([51, 81, 131]), system_precip={m: p50 * r.uniform(0.5, 1.5) for m in mods},
                confidence=conf, confidence_label=analysis.confidence_label(conf), scenario=scen,
                form=form, snow=snow, pop_heavy_snow=r.choice([0, 0, 0, 0.12, 0.4]) if form == precip.SNOW else 0.0,
            )
            fc.sky = analysis.describe_sky(pop, precip_mm, cloud, form, snow)
            out.append(fc)
        return out

    def upper_days(self, forecast, lat):
        r, rows = self.r, []
        for fc in forecast:
            u = UpperDay(day=fc.day)
            u.regime = r.choice(["槽線過境", "脊線上", "槽前", "槽前", "槽後", "平直", "東風帶", ""])
            u.trough = r.choice([None, -25, -12, -4, 3, 9]) if u.regime in ("槽前", "槽後", "槽線過境") else None
            u.z500 = r.choice([None, 5500, 5760, 5850, 5885, 5920])
            u.subtropical_high = bool(u.z500 and u.z500 >= 5880 and 15 <= abs(lat) < 40)
            u.wind250, u.dir250 = r.uniform(5, 70), r.uniform(0, 360)
            u.jet_core = r.choice([None, 20, 35, 55, 75])
            u.jet_offset = r.choice([0, 5, -5, 10, -15, 20]) if u.jet_core is not None else None
            u.jet_at_edge = u.jet_offset in (20, -20)
            u.div250 = r.choice([None, -0.8, -0.2, 0.1, 0.5, 1.2])
            u.rh700 = r.choice([None, 20, 40, 60, 85])
            if r.random() < 0.25:
                u.rh700_early, u.rh700_late = r.choice([(80, 30), (30, 85), (60, 60)])
            u.t850, u.rh850 = r.uniform(-15, 22), r.choice([None, 40, 65, 82, 95])
            u.wind850, u.dir850 = r.choice([(None, None), (4, 10), (9, 45), (12, 100), (20, 170), (7, 200), (15, 260), (5, 300), (11, 340)])
            u.tadv850 = r.choice([None, -3.4, -1.7, -0.4, 0.8, 1.8, 3.1])
            u.t925 = r.uniform(-10, 28)
            u.wind925, u.dir925 = r.choice([(None, None), (2, 0), (6, 45), (11, 135), (9, 180), (12, 225), (3, 315)])
            if r.random() < 0.2:
                s = datetime.fromisoformat(fc.day + "T00:00") + timedelta(hours=r.choice([-6, 0, 6, 12]))
                e = s + timedelta(hours=r.choice([6, 12]))
                u.shift = WindShift(s.strftime("%Y-%m-%dT%H:%M"), e.strftime("%Y-%m-%dT%H:%M"), r.uniform(180, 300),
                                    r.choice([0, 20, 45, 340]), r.choice([None, 0.6, 2.2, 4.8]))
            u.k = r.choice([None, 12, 25, 33, 38])
            u.cape = r.choice([None, 0, 300, 1500])
            u.pwat = r.choice([None, 15, 35, 55])
            upper._assess(u)
            rows.append(u)
        return rows

    def periods(self, forecast):
        r, out = self.r, []
        for fc in forecast:
            for name, start, _ in periods.PERIODS:
                pop = r.choice([None, 0.0, 0.1, 0.35, 0.55, 0.8]) if r.random() < 0.97 else None
                rain = self.spread(r.choice([0, 1, 4, 9]), 3, 0) if pop is not None else None
                cloud = self.spread(r.choice([10, 50, 90]), 10, 0)
                temp = self.spread(fc.tmax.p50 - r.uniform(0, 8), 2) if r.random() < 0.97 else None
                form = r.choice([fc.form, fc.form, precip.MIXED]) if fc.form != precip.RAIN else precip.RAIN
                snow = Spread(rain.p10 * 0.7, rain.p50 * 0.7, rain.p90 * 0.7) if rain else None
                p = periods.PeriodForecast(fc.day, name, start, temp, rain, pop, cloud, form=form, snow=snow,
                                           pop_5mm=None if pop is None else r.choice([0, 0.1, 0.4]),
                                           pop_15mm=None if pop is None else r.choice([0, 0.06, 0.3]))
                p.sky = analysis.describe_sky(pop or 0, rain or Spread(0, 0, 0), cloud, form, snow)
                out.append(p)
        return out

    def patterns(self, forecast):
        r, out = self.r, []
        mslp, t850, z500 = r.uniform(995, 1030), r.uniform(-10, 20), r.uniform(5400, 5900)
        for fc in forecast:
            mslp += r.choice([-9, -4, -1, 0, 2, 5, 9])
            t850 += r.choice([-7, -3, 0, 2, 6])
            z500 += r.choice([-150, -60, 0, 40, 120])
            out.append(DayPattern(fc.day, mslp, t850, z500, r.choice([0, 0, 0, 0.15, 0.4])))
        return out

    def comparison(self, forecast):
        r = self.r
        if r.random() < 0.2:
            return None
        changes = [history.Change(fc.day, r.choice([0, -2.4, 1.2, 3.6]), r.choice([0, 0.1, -0.2, 0.35])) for fc in forecast]
        trends = []
        for fc in forecast:
            if r.random() < 0.3:
                what, kind, n = r.choice(["pop", "tmax"]), r.choice(["rising", "falling", "swinging"]), r.choice([3, 4])
                values = [r.random() for _ in range(n)] if what == "pop" else [r.uniform(10, 30) for _ in range(n)]
                trends.append(history.Trend(fc.day, what, kind, values))
        return history.Comparison(datetime.now(timezone.utc) - timedelta(hours=6), r.choice([5.5, 6, 12, 18]), changes, trends)

    def verification(self, forecast):
        r = self.r
        if r.random() < 0.3:
            return None
        observed, checks, scores = {}, [], []
        for i in range(1, 5):
            day = (date.fromisoformat(forecast[0].day) - timedelta(days=i)).isoformat()
            observed[day] = {"tmax": 20 + i, "tmin": 12, "rain": r.choice([0, 0.4, 3.2])}
            for lead in verify.LEADS:
                checks.append(verify.Check(day, lead, 21, 12, r.random(), r.uniform(-3, 3), r.uniform(-3, 3), r.choice(["有對", "漏報", "空報"])))
        for lead in range(1, 4):
            scores.append(verify.LeadScore(lead, 3, 0.4, 1.2, -0.3, 0.9, 2, 1, 0))
        return verify.Verification(observed, checks, scores)


class _Ens:
    """analysis.signals 需要的最少欄位。"""

    def __init__(self, lat, lon, forecast, elevation):
        self.meta = {"latitude": lat, "longitude": lon, "elevation": elevation, "timezone": "Asia/Taipei"}
        self.systems = list(forecast[0].system_pop) or ["ECMWF"]

    def member_count(self, name):
        return {"ECMWF": 51, "GEFS": 31, "AIFS": 51}.get(name, 10)


class Collector(HTMLParser):
    """收集網頁上含中文的文字與屬性(滑鼠移上去的說明一行算一句)。"""

    ATTRS = ("data-tip", "aria-label", "title", "placeholder", "alt")

    def __init__(self):
        super().__init__()
        self.found: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "title", "textarea"):
            self.skip += 1
        for key, value in attrs:
            if key in self.ATTRS and value:
                self.found += [line for line in value.split("\n") if HAN.search(line)]

    def handle_endtag(self, tag):
        if tag in ("script", "style", "title", "textarea"):
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip and HAN.search(data):
            self.found.append(data.strip())


def page_strings(html: str) -> list[str]:
    c = Collector()
    c.feed(html)
    return c.found


@dataclass
class Case:
    """一個隨機情境,以及程式由它產生的分析。"""

    make: _Scenario  # 還要別的隨機資料(前次預報、校驗)時用
    latitude: float
    longitude: float
    forecast: list[DayForecast]
    upper_days: list[UpperDay] | None
    period_list: list | None
    ens: _Ens
    signals: list
    brief: briefing.Briefing


def cases(runs: int, seed: int = 1):
    """逐一產生 runs 個隨機情境。"""
    rng = random.Random(seed)
    sc = _Scenario(rng)
    for _ in range(runs):
        lat = rng.choice([25.0, 22.4, 23.9, 35.6, -33.9, 1.3, 55.7, 64.1, 45.8, 19.1, 22.6, 60.0])
        lon = rng.choice([121.5, 120.6, 139.7, 151.2, 103.8, 37.6, -21.9, 126.6, 72.9, 121.0, 0.0])
        forecast = sc.days(date(2026, 12, 10) + timedelta(days=rng.randint(0, 20)))
        upper_days = sc.upper_days(forecast, lat) if rng.random() < 0.9 else None
        period_list = sc.periods(forecast) if rng.random() < 0.9 else None
        patterns = sc.patterns(forecast)
        ens = _Ens(lat, lon, forecast, rng.choice([5, 120, 800, 2400]))
        original = analysis.patterns
        analysis.patterns = lambda _e, _p=patterns: _p
        try:
            signals = analysis.signals(ens, pops={fc.day: fc.pop for fc in forecast})
        finally:
            analysis.patterns = original
        yield Case(sc, lat, lon, forecast, upper_days, period_list, ens, signals, briefing.build(forecast, signals, patterns, upper_days, lat, lon))


PLACES = {"台北": (25.04, 121.56), "台中": (24.15, 120.67), "高雄": (22.63, 120.30), "枋寮": (22.37, 120.59), "花蓮": (23.98, 121.60)}


def island(rng: random.Random, roles: list[briefing.DayRole]) -> list[dict]:
    """幾個地點同一段日子的天氣系統與降雨機率,給總覽的結論用。roles 是可以挑的天氣系統。"""
    chances = [0.0, 0.1, 0.25, 0.35, 0.45] + ([0.7, 0.95] if rng.random() < 0.7 else [])
    form = rng.choice([precip.RAIN, precip.RAIN, precip.SNOW, precip.MIXED])
    days = [role.day for role in roles]
    picked = lambda day: {"day": day, "kind": (role := rng.choice(roles)).kind, "system": role.system}
    return [
        {"name": name, "latitude": lat, "longitude": lon, "roles": [picked(d) for d in days],
         "pops": {d: rng.choice(chances) for d in days}, "forms": {d: form for d in days}}
        for name, (lat, lon) in rng.sample(sorted(PLACES.items()), rng.randint(2, len(PLACES)))
    ]


def strings(runs: int, seed: int = 1) -> set[str]:
    """跑 runs 個隨機情境,回傳網頁上所有含中文的文字。"""
    found: set[str] = set()
    for c in cases(runs, seed):
        rng, lat, lon, forecast, upper_days, period_list = c.make.r, c.latitude, c.longitude, c.forecast, c.upper_days, c.period_list
        ens, signals, brief = c.ens, c.signals, c.brief
        comparison = c.make.comparison(forecast)
        week = plain.week_summary(forecast, upper_days)
        form = report.place_form(forecast)
        html = (
            site._week_box(asdict(week) if week else None, "")
            + f'<p class="lede">{site.esc(brief.lede)}</p>'
            + site._summary_view(forecast, brief, comparison)
            + site._daily_view(forecast, brief, period_list)
            + site._synoptic_view(forecast, brief, upper_days, signals, lat < 0)
            + site._models_view(forecast, brief, ens, comparison)
            + site._risk_view(forecast, brief)
            + site._verify_view(c.make.verification(forecast), rng.random() < 0.5, form)
            + site._plain_view(forecast, upper_days, period_list, lat < 0)
            + site._ribbon(forecast, brief, period_list)
            + site._numbers_help(site._ribbon_key(bool(period_list), form), "", form != precip.RAIN)
            + site._hero([asdict(f) for f in forecast], low=False, south=lat < 0, region=briefing.region(lat, lon), tz="Asia/Taipei")
        )
        found.update(page_strings(html))
        found.add(briefing.island_summary(island(rng, brief.roles)))
    return found
