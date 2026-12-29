import contextlib
import io
import json
import math
import re
import shutil
import statistics
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from weekcast import analysis, briefing, client, history, precip, report, upper, verify
from weekcast.__main__ import main

FIXTURE = str(Path(__file__).parent / "data" / "taipei_20261112.json.gz")


def load_surface():
    return analysis.parse(client.split_bundle(client.load_raw(FIXTURE))[0])


def load_upper():
    return client.split_bundle(client.load_raw(FIXTURE))[1]


def make_raw(days, systems, hourly=None, latitude=25.0):
    """systems: {後綴: {變數: [每個成員的逐日數列]}}"""
    raw = {"latitude": latitude, "longitude": 121.5, "timezone": "Asia/Taipei", "elevation": 5.0, "daily": {"time": days}}
    for suffix, variables in systems.items():
        for var, members in variables.items():
            for i, series in enumerate(members):
                key = var if i == 0 else f"{var}_member{i:02d}"
                raw["daily"][f"{key}_{suffix}" if suffix else key] = series
    if hourly:
        raw["hourly"] = hourly
    return raw


def simple_system(tmax, rain, tmin=None):
    return {
        "temperature_2m_max": tmax,
        "temperature_2m_min": tmin or [[None if v is None else v - 6 for v in m] for m in tmax],
        "precipitation_sum": rain,
    }


class QuantileTest(unittest.TestCase):
    def test_equal_weights_match_plain_median(self):
        pairs = [(v, 1.0) for v in (1, 2, 3, 4, 5)]
        self.assertEqual(analysis.wquantile(pairs, 0.5), 3)
        self.assertEqual(analysis.wquantile(pairs, 0.0), 1)
        self.assertEqual(analysis.wquantile(pairs, 1.0), 5)

    def test_weights_pull_the_median(self):
        pairs = [(10.0, 1.0), (20.0, 9.0)]
        self.assertGreater(analysis.wquantile(pairs, 0.5), 18)

    def test_empty_is_nan(self):
        self.assertTrue(math.isnan(analysis.wquantile([], 0.5)))


class ParseTest(unittest.TestCase):
    def test_multi_model_keys_are_split_by_system(self):
        raw = make_raw(
            ["2026-01-01"],
            {
                "ncep_gefs025": simple_system([[20], [22]], [[0], [5]]),
                "ecmwf_ifs025_ensemble": simple_system([[24], [25], [26]], [[0], [0], [0]]),
            },
        )
        ens = analysis.parse(raw)
        self.assertEqual(sorted(ens.systems), ["ECMWF", "GEFS"])
        self.assertEqual(ens.member_count("GEFS"), 2)
        self.assertEqual(ens.member_count("ECMWF"), 3)

    def test_single_model_response_has_no_suffix(self):
        ens = analysis.parse(make_raw(["2026-01-01"], {"": simple_system([[20], [22]], [[0], [5]])}))
        self.assertEqual(len(ens.systems), 1)
        self.assertEqual(ens.member_count(ens.systems[0]), 2)

    def test_variables_a_model_does_not_provide_are_dropped(self):
        system = simple_system([[20], [22]], [[0], [5]])
        system["wind_gusts_10m_max"] = [[None], [None]]
        ens = analysis.parse(make_raw(["2026-01-01"], {"ecmwf_aifs025_ensemble": system}))
        self.assertNotIn("wind_gusts_10m_max", ens.daily["AIFS"])
        self.assertIsNone(analysis.daily_forecast(ens)[0].gust)

    def test_api_error_is_reported(self):
        with self.assertRaises(ValueError):
            analysis.parse({"error": True, "reason": "limit"})


class DailyForecastTest(unittest.TestCase):
    def test_systems_get_equal_weight_regardless_of_member_count(self):
        # 2 個成員的系統說 20°C,10 個成員的系統說 30°C:中位數應落在兩者之間
        raw = make_raw(
            ["2026-01-01"],
            {
                "ncep_gefs025": simple_system([[20], [20]], [[0], [0]]),
                "ecmwf_ifs025_ensemble": simple_system([[30]] * 10, [[5]] * 10),
            },
        )
        fc = analysis.daily_forecast(analysis.parse(raw))[0]
        self.assertAlmostEqual(fc.pop, 0.5)
        self.assertTrue(20 < fc.tmax.p50 < 30)
        self.assertAlmostEqual(fc.tmax_gap, 10)
        self.assertAlmostEqual(fc.pop_gap, 1.0)

    def test_constant_model_bias_is_removed_but_real_disagreement_is_kept(self):
        days = [f"2026-01-0{d}" for d in range(1, 7)]
        dry = [[0] * 6] * 2
        # GEFS 每天都比 ECMWF 高 4°C(格點偏差),只有第 5 天多差了 5°C(真正的分歧)
        ecmwf = [[20, 20, 20, 20, 20, 20]] * 2
        gefs = [[24, 24, 24, 24, 29, 24]] * 2
        raw = make_raw(days, {"ecmwf_ifs025_ensemble": simple_system(ecmwf, dry), "ncep_gefs025": simple_system(gefs, dry)})
        forecast = analysis.daily_forecast(analysis.parse(raw))
        self.assertAlmostEqual(forecast[0].tmax_gap, 0)
        self.assertAlmostEqual(forecast[0].tmax.p50, 22)
        self.assertAlmostEqual(forecast[4].tmax_gap, 5)
        self.assertGreater(forecast[0].confidence, forecast[4].confidence)

    def test_days_beyond_every_model_are_skipped(self):
        raw = make_raw(["2026-01-01", "2026-01-02"], {"ncep_gefs025": simple_system([[20, None], [21, None]], [[0, None], [0, None]])})
        self.assertEqual([f.day for f in analysis.daily_forecast(analysis.parse(raw))], ["2026-01-01"])

    def test_agreement_scores_higher_than_disagreement(self):
        calm = analysis.score_confidence(1, t_spread=1.5, t_gap=0.5, pop=0.05, pop_gap=0.05)
        messy = analysis.score_confidence(1, t_spread=6.0, t_gap=3.0, pop=0.5, pop_gap=0.8)
        self.assertGreater(calm, 85)
        self.assertLess(messy, 30)
        self.assertEqual(analysis.confidence_label(calm), "高")
        self.assertEqual(analysis.confidence_label(messy), "低")

    def test_confidence_never_negative(self):
        self.assertEqual(analysis.score_confidence(15, 20, 20, 0.5, 1.0), 0)

    def test_two_clusters_are_detected(self):
        two = [(20 + 0.1 * i, 1.0) for i in range(10)] + [(27 + 0.1 * i, 1.0) for i in range(20)]
        scenario = analysis.find_scenario(two)
        self.assertIsNotNone(scenario)
        self.assertAlmostEqual(scenario.low_share, 1 / 3, places=2)
        self.assertAlmostEqual(scenario.high, 27.95, places=1)

    def test_wide_single_cluster_is_not_split(self):
        uniform = [(20 + 0.2 * i, 1.0) for i in range(30)]
        self.assertIsNone(analysis.find_scenario(uniform))
        normal = statistics.NormalDist(24, 2.5)
        bell = [(normal.inv_cdf((i + 0.5) / 60), 1.0) for i in range(60)]
        self.assertIsNone(analysis.find_scenario(bell))

    def test_sky_wording(self):
        dry = analysis.Spread(0, 0, 0)
        self.assertEqual(analysis.describe_sky(0.05, dry, analysis.Spread(5, 10, 20)), "晴")
        self.assertEqual(analysis.describe_sky(0.05, dry, analysis.Spread(80, 90, 100)), "陰")
        self.assertEqual(analysis.describe_sky(0.9, analysis.Spread(5, 20, 60), None), "明顯降雨")


class SignalTest(unittest.TestCase):
    def raw(self, latitude, pressures):
        hours = [f"2026-01-0{d + 1}T{h:02d}:00" for d in range(len(pressures)) for h in (0, 6, 12, 18)]
        series = [p for p in pressures for _ in range(4)]
        hourly = {"time": hours, "pressure_msl_ncep_gefs025": series, "pressure_msl_member01_ncep_gefs025": series}
        days = [f"2026-01-0{d + 1}" for d in range(len(pressures))]
        flat = [[20] * len(days)] * 2
        return make_raw(days, {"ncep_gefs025": simple_system(flat, [[0] * len(days)] * 2)}, hourly, latitude)

    def test_pressure_fall_flagged_in_subtropics_but_not_midlatitudes(self):
        kinds = lambda lat: [s.kind for s in analysis.signals(analysis.parse(self.raw(lat, [1016, 1012, 1012])))]
        self.assertEqual(kinds(25.0), ["pressure_fall"])
        self.assertEqual(kinds(50.0), [])

    def test_deep_low_mentions_tropical_system(self):
        found = analysis.signals(analysis.parse(self.raw(20.0, [1008, 1007, 990])))
        deep = [s for s in found if s.kind == "deep_low"]
        self.assertEqual(len(deep), 1)
        self.assertIn("颱風", deep[0].text)


class RealDataTest(unittest.TestCase):
    """2026-11-12 台北的真實系集資料(逐時資料已抽稀為每 3 小時)。"""

    @classmethod
    def setUpClass(cls):
        cls.ens = load_surface()
        cls.forecast = analysis.daily_forecast(cls.ens, 7)

    def test_three_systems_present_and_removed_models_ignored(self):
        # 樣本檔裡還有 GEPS 與 ICON 的資料,已不採用,解析時應略過
        counts = {s: self.ens.member_count(s) for s in self.ens.systems}
        self.assertEqual(counts, {"ECMWF": 51, "GEFS": 31, "AIFS": 51})

    def test_values_are_ordered_and_plausible(self):
        self.assertEqual(len(self.forecast), 7)
        for fc in self.forecast:
            self.assertLessEqual(fc.tmax.p10, fc.tmax.p50)
            self.assertLessEqual(fc.tmax.p50, fc.tmax.p90)
            self.assertLess(fc.tmin.p50, fc.tmax.p50)
            self.assertTrue(0 <= fc.pop <= 1)
            self.assertTrue(fc.pop_heavy <= fc.pop_moderate <= fc.pop)
            self.assertTrue(0 <= fc.confidence <= 100)

    def test_cold_surge_shows_up_in_both_surface_and_pattern(self):
        by_day = {fc.day: fc for fc in self.forecast}
        self.assertLess(by_day["2026-11-18"].tmax.p50, by_day["2026-11-17"].tmax.p50 - 3)
        kinds = {s.kind for s in analysis.signals(self.ens, 7) if s.day == "2026-11-18"}
        self.assertEqual(kinds, {"pressure_rise", "cold"})

    def test_report_renders(self):
        text = report.render("台北", self.ens, self.forecast, analysis.signals(self.ens, 7))
        self.assertIn("133 個系集成員", text)
        self.assertIn("11/18(三)", text)

    def test_padding_counts_cjk_as_double_width(self):
        self.assertEqual(report._width("11/12(四)"), 9)
        self.assertEqual(report._width(report._pad("台北", 7)), 7)
        self.assertEqual(report._pad("5", 3, right=True), "  5")


class BriefingTest(unittest.TestCase):
    """把預報整理成報告的骨架:時段、主要影響系統、模式比較、情境、注意事項。"""

    @classmethod
    def setUpClass(cls):
        ens = load_surface()
        cls.forecast = analysis.daily_forecast(ens, 7)
        cls.upper = upper.analyse(load_upper(), 25.0, 7)
        cls.brief = briefing.build(cls.forecast, analysis.signals(ens, 7), analysis.patterns(ens), cls.upper, 25.0, 121.5)

    def test_each_day_gets_a_controlling_system(self):
        self.assertEqual(
            [(r.kind, r.system) for r in self.brief.roles],
            [("ridge", "副熱帶高壓籠罩"), ("ridge", "副熱帶高壓籠罩"), ("trough", "高空槽接近"), ("front", "鋒面通過"),
             ("cold", "東北季風影響"), ("warm", "東北季風減弱、回暖"), ("front", "鋒面通過、東北季風增強")],
        )

    def test_advection_is_described_in_the_order_it_happens(self):
        def text(*values):
            rows = [upper.UpperDay(f"2026-01-0{i}", t850=0.0, dir850=0.0, tadv850=v) for i, v in enumerate(values, 1)]
            return dict(briefing._rationale(rows, False)[0])["850 / 925 hPa"]

        self.assertIn("先暖平流、後轉冷平流,是鋒面通過的特徵", text(3.0, -3.0))
        self.assertIn("先冷平流、後轉暖平流,冷空氣過後氣溫回升", text(-3.0, 3.0))

    def test_week_is_split_into_at_most_three_stages(self):
        stages = self.brief.stages
        # 鋒面帶著東北季風到達的 11/18 自成一段,不和前一天的回暖併在一起
        self.assertEqual([len(s.days) for s in stages], [2, 4, 1])
        self.assertEqual([s.stable for s in stages], [True, False, False])
        self.assertEqual([s.tone for s in stages], ["fair", "rain", "rain"])
        self.assertEqual(stages[1].headline, "高空槽接近 → 鋒面通過 → 東北季風減弱、回暖")
        self.assertEqual(stages[2].headline, "鋒面通過、東北季風增強")
        self.assertEqual(stages[0].confidence_label, "高")
        self.assertIn("11/14(六)", stages[1].reasons[0])  # 理由取該時段最沒把握的一天
        self.assertEqual([level for level, _ in stages[1].rationale], ["500 hPa", "850 / 925 hPa", "250 hPa", "水氣與不穩定"])
        self.assertIn("低層鋒面通過", stages[1].rationale[1][1])
        self.assertIn("天氣穩定", stages[0].coupling)
        self.assertIn("配合", stages[2].coupling)

    def test_lede_says_when_it_changes_and_what_to_watch(self):
        self.assertIn("分成 3 段", self.brief.lede)
        self.assertIn("11/14(六)、11/18(三) 轉變", self.brief.lede)
        self.assertIn("11/18(三) 的降溫", self.brief.lede)
        self.assertIn("最沒把握的是 11/14(六)", self.brief.lede)

    def synthetic(self, tmax, mslp, t850, pop=None, z500=None):
        """用存檔的日子當底,換掉高溫、降雨機率與氣壓場,做出想要的一週(沒有高空資料)。"""
        days = []
        for i, fc in enumerate(self.forecast[: len(tmax)]):
            spread = lambda v: analysis.Spread(v - 1, v, v + 1, v - 0.5, v + 0.5)
            days.append(analysis.DayForecast(**{**fc.__dict__, "tmax": spread(tmax[i]), "tmin": spread(tmax[i] - 7),
                                                "pop": (pop or [0.1] * len(tmax))[i]}))
        patterns = [analysis.DayPattern(fc.day, mslp[i], t850[i], (z500 or [5880.0] * len(tmax))[i]) for i, fc in enumerate(days)]
        return days, patterns

    def test_dry_cold_air_in_the_lee_is_still_a_cold_surge(self):
        # 台中這類背風面:東北季風來了,不下雨也沒有明顯的風向轉變,但高溫一天降 5 度、氣壓上升
        days, patterns = self.synthetic(tmax=[28, 28, 23, 20, 23, 25, 25], mslp=[1017, 1019, 1021, 1022.5, 1023, 1022, 1022],
                                        t850=[16, 16, 14.2, 11.9, 12, 13.5, 13.5])
        roles = briefing.day_roles(days, [], None, 24.15, 120.67, patterns)
        self.assertEqual([r.system for r in roles[2:5]], ["東北季風增強", "東北季風影響", "東北季風減弱、回暖"])
        stages = briefing.stages(days, roles, patterns=patterns)
        self.assertEqual(stages[1].days[0], days[2].day)  # 冷空氣到達那天是新時段的開始
        self.assertEqual(stages[1].tone, "cold")
        self.assertTrue(stages[1].stable)  # 沒有會下雨的日子
        # 同樣的變化在東亞以外,叫冷空氣南下,不叫東北季風
        elsewhere = briefing.day_roles(days, [], None, 40.0, -100.0, patterns)
        self.assertEqual([r.system for r in elsewhere[2:4]], ["冷空氣南下", "鋒後冷空氣影響"])

    def test_rain_with_rising_pressure_before_a_surge_is_a_front_approaching(self):
        days, patterns = self.synthetic(tmax=[27, 27, 25, 19, 17, 19, 22], mslp=[1016, 1017.4, 1020.8, 1024.6, 1025.9, 1026, 1024],
                                        t850=[14, 14.6, 13.6, 8.6, 5.4, 7, 10.4], pop=[0.9, 0.3, 0.8, 0.9, 0.5, 0.25, 0.25])
        roles = briefing.day_roles(days, [], None, 25.04, 121.56, patterns)
        self.assertEqual([r.system for r in roles[2:4]], ["鋒面接近", "東北季風增強"])
        dry = [analysis.DayForecast(**{**fc.__dict__, "pop": 0.2}) for fc in days]
        self.assertNotEqual(briefing.day_roles(dry, [], None, 25.04, 121.56, patterns)[2].system, "鋒面接近")  # 沒下雨就不是

    def test_rain_under_a_ridge_is_not_called_settled(self):
        """上空是高壓、但降雨機率有三成以上的日子,不能寫「天氣穩定」,也不能和沒雨的高壓日同名。"""
        from weekcast import plain

        days, patterns = self.synthetic(tmax=[23, 25, 25, 25], mslp=[1020, 1018, 1018, 1018], t850=[14, 15, 15, 15], pop=[0.43, 0.3, 0.29, 0.02])
        for ridge, row in (("副熱帶高壓籠罩", {"regime": "槽後", "subtropical_high": True}), ("高壓脊籠罩", {"regime": "脊線上"})):
            rows = [upper.UpperDay(fc.day, **row) for fc in days]
            roles = briefing.day_roles(days, [], rows, 22.4, 120.6, patterns)
            self.assertEqual([r.system for r in roles], [f"{ridge}、水氣偏多"] * 2 + [ridge] * 2)
            self.assertEqual({r.kind for r in roles}, {"ridge"})  # 主導的還是高壓,時段的切法與顏色不變
            self.assertEqual(plain.system_words(roles[0].system), "高壓籠罩,但空氣潮濕,有機會下雨")
            self.assertEqual(plain.system_words(roles[0].system, precip.SNOW, cold=True), "高壓籠罩,但空氣潮濕,有機會下雪")
            self.assertIn("天氣穩定", plain.system_words(roles[3].system))
            self.assertEqual(briefing.stage_headline(["高壓脊建立", roles[0].system]), roles[0].system)
            self.assertEqual(briefing.stage_headline([r.system for r in roles]), f"{ridge}、水氣偏多 → {ridge}")

    def test_stage_words_agree_with_the_rain_chance(self):
        """鋒面或低壓來了不一定會下雨;說明裡的「有雨」「天氣轉壞」要和同一段的降雨機率一致。"""
        from weekcast import plain

        front = lambda pop, **kw: plain.system_words("鋒面通過、東北季風增強", pops={"鋒面通過、東北季風增強": pop}, **kw).split(";")[0]
        self.assertEqual(front(0.97), "冷暖空氣的交界通過,有雨、之後轉涼")
        self.assertEqual(front(0.45), "冷暖空氣的交界通過,可能有雨、之後轉涼")
        self.assertEqual(front(0.04), "冷暖空氣的交界通過,但不太會下雨,之後轉涼")
        self.assertEqual(front(0.15, form=precip.SNOW, cold=True), "冷暖空氣的交界通過,但不太會下雪,之後轉冷")
        low = lambda pop: plain.system_words("低壓接近", pops={"低壓接近": pop})
        self.assertEqual((low(0.6), low(0.19)), ("有低壓靠近,天氣轉壞", "有低壓靠近,但不太會下雨"))
        # 時段裡有好幾個系統時,各自和自己的日子比:回暖那天下雨,不代表鋒面那天有雨
        days, patterns = self.synthetic(tmax=[23, 19, 23], mslp=[1016, 1020, 1021], t850=[14, 8, 12], pop=[0.1, 0.05, 0.8])
        stage = briefing.stages(days, [briefing.DayRole(days[0].day, "front", "鋒面通過"), briefing.DayRole(days[1].day, "cold", "鋒後冷空氣影響"),
                                       briefing.DayRole(days[2].day, "warm", "冷空氣減弱、回暖")], patterns=patterns)[0]
        self.assertTrue(stage.plain.startswith("冷暖空氣的交界通過,但不太會下雨"), stage.plain)

    def test_reasons_agree_with_the_rain_chance(self):
        """高空的條件有利下雨,但那段日子不太會下(或相反)時,理由要說清楚,不能各說各話。"""
        ahead = upper.UpperDay("2026-01-01", regime="槽前", trough=-8, z500=5800.0, rh850=85.0, rh700=80.0, k=12.0, tadv850=2.0, div250=0.5, moisture="深厚")
        high = upper.UpperDay("2026-01-01", regime="槽後", trough=9, z500=5900.0, subtropical_high=True, rh850=60.0, rh700=20.0, k=12.0)
        say = lambda row, pop, **kw: (dict(briefing._rationale([row], False, pop, **kw)[0]), briefing._rationale([row], False, pop, **kw)[1])
        wet, joined = say(ahead, 0.9)
        self.assertIn("槽前氣流上升、有利降雨", wet["500 hPa"])
        self.assertIn("以層狀或地形性降雨為主", wet["水氣與不穩定"])
        self.assertEqual(joined, "低層舉升與高層條件配合,水氣也深厚,有利較大範圍的降雨。")
        dry, joined = say(ahead, 0.1)
        self.assertIn("槽前氣流上升,但不太會下雨", dry["500 hPa"])
        self.assertTrue(dry["水氣與不穩定"].endswith("不穩定度不高。"), dry["水氣與不穩定"])
        self.assertEqual(joined, "低層舉升與高層條件配合,但系集的降雨機率低,以系集為準。")
        self.assertIn("下沉、穩定、偏暖", say(high, 0.1)[0]["500 hPa"])
        self.assertIn("以內,下沉、偏暖", say(high, 0.43)[0]["500 hPa"])
        # 只有高層有利時:幾乎每天都下的時段不能說「降雨零星」,不下雨的時段也不能
        aloft = upper.UpperDay("2026-01-01", regime="槽線過境", rh850=60.0, rh700=60.0)
        self.assertEqual([say(aloft, pop)[1].split(",", 1)[1] for pop in (0.1, 0.5)], ["但低層缺少舉升機制,不太會下雨。", "但低層缺少舉升機制,降雨零星。"])
        self.assertEqual(say(aloft, 0.95, form=precip.SNOW)[1], "高層有利上升,低層看不出明顯的舉升,雪多半來自高層的上升氣流或地形。")
        # 雨勢明顯的日子,不能因為中層偏乾就說雨量受限
        shallow = upper.UpperDay("2026-01-01", regime="槽線過境", rh850=85.0, rh700=30.0, tadv850=2.0, moisture="淺層")
        self.assertEqual([say(shallow, 0.9, heavy=h)[1] for h in (False, True)], ["低層舉升與高層條件配合,但中層偏乾,雨量受限。", "低層舉升與高層條件配合。"])

    def test_todays_levels_agree_with_todays_rain_chance(self):
        meaning = lambda pop, **row: {level: text for level, _, text in briefing.current_analysis(upper.UpperDay("2026-01-01", z500=5850.0, **row), [], pop=pop)}
        for regime, calm in (("槽後", "槽後氣流下沉,天氣轉穩定"), ("脊線上", "脊線上氣流下沉,天氣穩定")):
            self.assertEqual(meaning(0.1, regime=regime)["500 hPa"], calm)
            self.assertEqual(meaning(1.0, regime=regime)["500 hPa"], calm.split(",")[0] + ",雨多半來自低層或地形")
        self.assertEqual(meaning(0.43, regime="槽後", subtropical_high=True)["500 hPa"], "在 588 線(5880 m)以內,副熱帶高壓控制,氣流下沉,雨多半來自低層或地形")
        self.assertEqual([meaning(p, regime="槽線過境")["500 hPa"] for p in (0.0, 0.5)], ["槽線在上空,但不太會下雨", "槽線在上空,天氣最不穩定的時候"])
        self.assertEqual([meaning(p, rh700=20.0)["700 hPa"] for p in (0.0, 0.5)], ["中層乾燥,雲長不高", "中層乾燥,只有低雲與淺層降雨"])

    def test_signals_only_promise_a_change_that_shows_in_the_rain_chance(self):
        text = lambda kind, pops: next(s.text for s in analysis.signals(self.pattern_ens(kind), pops=pops) if s.kind == kind)
        days = ["2026-01-01", "2026-01-02", "2026-01-03"]
        chance = lambda *values: dict(zip(days, values))
        self.assertTrue(text("ridge", chance(0.9, 0.9, 0.1)).endswith("高空脊建立,天氣趨於穩定"))
        self.assertTrue(text("ridge", chance(0.9, 0.9, 0.8)).endswith("高空脊建立"))
        self.assertTrue(text("trough", chance(0.0, 0.0, 0.5)).endswith("高空槽接近,天氣轉不穩定"))
        self.assertTrue(text("trough", chance(0.0, 0.1, 0.1)).endswith("高空槽接近"))
        self.assertTrue(text("trough", None).endswith("天氣轉不穩定"))  # 沒有降雨機率可以比時照舊

    def pattern_ens(self, kind):
        """第二天 500 hPa 高度大幅上升(ridge)或下降(trough)的三天資料。"""
        change = 200 if kind == "ridge" else -200
        hours = [f"2026-01-0{d}T{h:02d}:00" for d in (1, 2, 3) for h in range(0, 24, 6)]
        z500 = [5600.0 + (change if i >= 4 else 0) for i in range(len(hours))]
        return analysis.Ensemble(meta={"latitude": 50.0}, days=["2026-01-01", "2026-01-02", "2026-01-03"], hours=hours, daily={}, hourly={"ECMWF": {"geopotential_height_500hPa": [z500]}})

    def test_warming_is_named_by_the_wind(self):
        self.assertTrue(briefing._from_south(180, 25))
        self.assertTrue(briefing._from_south(225, 25))
        self.assertFalse(briefing._from_south(90, 25))  # 東風回暖不能叫偏南風回暖
        self.assertFalse(briefing._from_south(None, 25))
        self.assertTrue(briefing._from_south(0, -30))  # 南半球的暖風從北邊來

    def test_split_week_groups_similar_days(self):
        block = lambda value, n: [[value, value] for _ in range(n)]
        self.assertEqual(briefing.split_week(block(0, 2) + block(3, 3) + block(-2, 2)), [[0, 1], [2, 3, 4], [5, 6]])
        self.assertEqual(briefing.split_week(block(0, 7)), [list(range(7))])  # 天氣都一樣就不切
        self.assertEqual(briefing.split_week(block(0, 6) + block(0.5, 1)), [list(range(7))])  # 差一點點不值得切
        self.assertEqual(len(briefing.split_week(block(0, 1) + block(4, 1) + block(-4, 1) + block(4, 1) + block(-4, 1))), 3)
        self.assertEqual(briefing.split_week([]), [])

    def test_stage_titles_keep_the_story_short(self):
        self.assertEqual(briefing.stage_headline(["東北季風增強", "東北季風影響", "東北季風影響"]), "東北季風增強")
        self.assertEqual(briefing.stage_headline(["高壓脊建立", "副熱帶高壓籠罩", "天氣穩定"]), "副熱帶高壓籠罩")
        # 高壓的白話是「天氣穩定」,所以有一天是局部短暫雨時要寫出來;別的系統就不用
        self.assertEqual(briefing.stage_headline(["副熱帶高壓籠罩", "沒有明顯天氣系統,局部短暫雨", "天氣穩定"]), "副熱帶高壓籠罩 → 沒有明顯天氣系統,局部短暫雨")
        self.assertEqual(briefing.stage_headline(["副熱帶高壓籠罩、水氣偏多", "沒有明顯天氣系統,局部短暫雨"]), "副熱帶高壓籠罩、水氣偏多")
        self.assertEqual(briefing.stage_headline(["回暖", "沒有明顯天氣系統,局部短暫雨", "天氣穩定"]), "回暖")
        self.assertEqual(briefing.stage_headline(["天氣穩定"]), "天氣穩定")
        self.assertEqual(briefing.stage_headline(["高空槽接近", "水氣偏多、有雨", "鋒面接近"]), "高空槽接近 → 鋒面接近")
        self.assertEqual(briefing.stage_headline(["高空槽接近", "回暖", "鋒面通過", "東北季風影響", "東北季風減弱、回暖"]),
                         "高空槽接近 → 鋒面通過 → 東北季風減弱、回暖")  # 超過三個:留頭尾與中間最重要的

    def test_stage_colour_is_rain_then_cold_then_fair(self):
        self.assertEqual(briefing.stage_tone(["cold", "cold"], [0.9, 0.5]), "rain")
        self.assertEqual(briefing.stage_tone(["cold", "cold", "warm"], [0.1, 0.4, 0.2]), "cold")
        self.assertEqual(briefing.stage_tone(["ridge", "ridge"], [0.0, 0.1]), "fair")
        self.assertEqual(briefing.stage_tone(["trough", "ridge", "ridge"], [0.45, 0.1, 0.1]), "rain")

    def test_southern_hemisphere_and_other_regions_do_not_get_a_monsoon(self):
        ens = load_surface()
        roles = briefing.day_roles(self.forecast, analysis.signals(ens, 7), self.upper, 25.0, -80.0)
        self.assertEqual(roles[4].system, "鋒後冷空氣影響")
        self.assertEqual(roles[6].system, "鋒面通過、冷空氣南下")

    def test_without_upper_air_data_the_surface_signals_still_give_stages(self):
        ens = load_surface()
        brief = briefing.build(self.forecast, analysis.signals(ens, 7), analysis.patterns(ens), None, 25.0, 121.5)
        self.assertTrue(1 <= len(brief.stages) <= 3)
        self.assertEqual([level for level, _, _ in brief.current], ["地面"])
        self.assertEqual(brief.stages[0].rationale, [])

    def test_current_analysis_goes_from_the_surface_up(self):
        levels = [level for level, _, _ in self.brief.current]
        self.assertEqual(levels, ["地面", "925 hPa", "850 hPa", "700 hPa", "500 hPa", "250 hPa", "整層"])
        meaning = dict((level, text) for level, _, text in self.brief.current)
        self.assertIn("588 線", meaning["500 hPa"])
        self.assertIn("暖平流", meaning["850 hPa"])

    def test_model_comparison_names_the_odd_one_out(self):
        rows = {m.day: m for m in self.brief.models}
        self.assertIn("GEFS 偏乾", rows["2026-11-14"].verdict)
        self.assertIn("ECMWF 偏乾", rows["2026-11-16"].verdict)
        self.assertTrue(rows["2026-11-16"].split)
        self.assertEqual(rows["2026-11-18"].verdict, "各模式一致。")
        tmax, pop, rain = rows["2026-11-15"].systems["ECMWF"]
        self.assertGreater(pop, 0.9)
        self.assertGreater(rain, 5)

    def test_scenarios_cover_the_least_certain_days(self):
        days = {s.day for s in self.brief.scenarios}
        self.assertIn("2026-11-14", days)
        self.assertLessEqual(len(days), 3)
        for day in days:
            pair = [s for s in self.brief.scenarios if s.day == day]
            self.assertEqual([s.name for s in pair], ["A", "B"])
            self.assertAlmostEqual(pair[0].share + pair[1].share, 1, places=6)
            self.assertGreaterEqual(pair[0].share, pair[1].share)  # A 是主要情境
        self.assertEqual([briefing.likelihood(x) for x in (0.9, 0.7, 0.5, 0.3, 0.1)], ["高", "中高", "中", "中低", "低"])

    def test_hazards_and_watch_points(self):
        names = [name for name, _, _ in self.brief.hazards]
        self.assertIn("降溫", names)
        when = dict((name, when) for name, when, _ in self.brief.hazards)["降溫"]
        self.assertEqual(when, "11/18(三)")
        text = "\n".join(self.brief.watch)
        self.assertIn("槽線", text)
        self.assertIn("低層鋒面", text)
        self.assertIn("各模式的降雨機率差很多", text)

    def test_trough_passage_without_rain_does_not_mention_a_rainy_period(self):
        watch = lambda forecast: next(t for t in briefing.watch_points(forecast, self.upper, []) if "槽線目前估計" in t)
        self.assertIn("降雨的時段會跟著移動", watch(self.forecast))
        dry = [analysis.DayForecast(**{**fc.__dict__, "pop": 0.1}) for fc in self.forecast]
        self.assertIn("天氣轉變的時間會跟著移動", watch(dry))

    def test_confidence_has_five_levels_with_reasons(self):
        self.assertEqual([analysis.confidence_label(s) for s in (90, 70, 55, 40, 10)], ["高", "中高", "中", "中低", "低"])
        shaky = self.forecast[2]  # 11/14
        reasons = "、".join(analysis.confidence_reasons(shaky))
        self.assertIn("各模式降雨機率相差", reasons)
        self.assertIn("下不下雨不明確", reasons)
        self.assertEqual(analysis.confidence_reasons(self.forecast[1]), ["成員集中、各模式一致"])

    def test_quartiles_sit_inside_the_ten_ninety_range(self):
        for fc in self.forecast:
            self.assertTrue(fc.tmax.p10 <= fc.tmax.p25 <= fc.tmax.p50 <= fc.tmax.p75 <= fc.tmax.p90)

    def island(self, **pops):
        """四個代表地點、三天:第一天穩定,第二天鋒面,第三天東北季風。pops 是各地三天的降雨機率。"""
        coords = {"台北": (25.04, 121.56), "台中": (24.15, 120.67), "高雄": (22.63, 120.30), "枋寮": (22.37, 120.59), "花蓮": (23.98, 121.60)}
        days = ["2026-01-01", "2026-01-02", "2026-01-03"]
        plan = [("ridge", "高壓脊籠罩"), ("front", "鋒面通過"), ("cold", "東北季風影響")]
        return [
            {"name": name, "latitude": coords[name][0], "longitude": coords[name][1],
             "roles": [{"day": d, "kind": k, "system": text} for d, (k, text) in zip(days, plan)], "pops": dict(zip(days, values))}
            for name, values in pops.items()
        ]

    def test_island_summary_does_not_let_the_south_outvote_the_north(self):
        # 第三天東北季風:迎風的台北、花蓮有雨,背風的中南部三個地點不下——多數決會說「穩定」
        text = briefing.island_summary(self.island(台北=(0.1, 0.9, 0.8), 台中=(0.0, 0.7, 0.2), 高雄=(0.0, 0.6, 0.1), 枋寮=(0.0, 0.6, 0.2), 花蓮=(0.2, 0.9, 0.9)))
        self.assertIn("1/2(五) 各地都有雨(鋒面通過)", text)
        self.assertIn("只有部分地區有雨:北部 1/3(六),東部 1/3(六);中部、南部大致穩定", text)
        self.assertIn("1/1(四) 各地穩定", text)

    def test_island_summary_names_places_when_a_region_is_split(self):
        # 南部的兩個地點看法不同時,不能說「南部有雨」,直接寫地名
        text = briefing.island_summary(self.island(台北=(0.1, 0.2, 0.2), 高雄=(0.0, 0.1, 0.1), 枋寮=(0.0, 0.8, 0.1)))
        self.assertIn("只有部分地區有雨:枋寮 1/2(五)", text)
        self.assertNotIn("南部 1/2", text)
        quiet = briefing.island_summary(self.island(台北=(0.1, 0.2, 0.2), 高雄=(0.0, 0.1, 0.1)))
        self.assertEqual(quiet, "這一週各地都沒有明顯的降雨系統,天氣穩定。")
        self.assertEqual(briefing.island_summary([]), "")

    def test_island_summary_does_not_call_a_place_settled_when_it_may_rain(self):
        # 高壓籠罩的枋寮第一天有 43%:不算「有雨」,但也不能寫「穩定」
        text = briefing.island_summary(self.island(台北=(1.0, 0.8, 0.7), 台中=(0.9, 0.1, 0.2), 枋寮=(0.43, 0.0, 0.0)))
        self.assertTrue(text.endswith(";南部雨比較少。"), text)
        text = briefing.island_summary(self.island(台北=(1.0, 0.8, 0.7), 台中=(0.1, 0.1, 0.2), 枋寮=(0.43, 0.0, 0.0)))
        self.assertTrue(text.endswith(";中部大致穩定,南部雨比較少。"), text)
        text = briefing.island_summary(self.island(台北=(0.43, 0.9, 0.1), 枋寮=(0.1, 0.8, 0.1)))
        self.assertIn("1/1(四) 各地降雨機率都不到五成", text)
        self.assertIn("1/3(六) 各地穩定", text)
        text = briefing.island_summary(self.island(台北=(0.43, 0.2, 0.1), 枋寮=(0.1, 0.1, 0.1)))
        self.assertEqual(text, "這一週各地都沒有明顯的降雨系統,降雨機率都不到五成。")

    def test_regions_follow_the_forecast_report(self):
        where = lambda name: briefing.region(*client.KNOWN_PLACES[name])
        self.assertEqual([where(n) for n in ("基隆", "新竹", "宜蘭")], ["北部"] * 3)
        self.assertEqual([where(n) for n in ("苗栗", "台中", "雲林")], ["中部"] * 3)
        self.assertEqual([where(n) for n in ("嘉義", "高雄", "屏東")], ["南部"] * 3)
        self.assertEqual([where(n) for n in ("花蓮", "台東")], ["東部"] * 2)
        self.assertEqual([where(n) for n in ("澎湖", "金門", "馬祖")], ["離島"] * 3)
        self.assertIsNone(briefing.region(35.68, 139.69))  # 東京不在臺灣的分區裡

    def test_a_dry_monsoon_day_is_not_counted_as_a_rain_system(self):
        self.assertTrue(briefing.affected("cold", 0.7))
        self.assertFalse(briefing.affected("cold", 0.1))  # 背風面:東北季風影響但不下雨
        self.assertTrue(briefing.affected("quiet", 0.6))  # 沒有明顯系統但降雨機率過半
        self.assertFalse(briefing.affected("ridge", 0.45))
        # 整段都是乾的東北季風時,那個時段算穩定
        dry = [analysis.DayForecast(**{**fc.__dict__, "pop": 0.1}) for fc in self.forecast]
        roles = [briefing.DayRole(fc.day, "cold", "東北季風影響") for fc in dry]
        stages = briefing.stages(dry, roles)
        self.assertEqual([(len(s.days), s.stable) for s in stages], [(7, True)])


class VerifyTest(unittest.TestCase):
    def runs(self):
        day = lambda tmax, tmin, pop: {"tmax": tmax, "tmin": tmin, "pop": pop}
        return [
            # 1/1 做的預報:1/2 是 1 天前,1/4 是 3 天前
            {"at": "2026-01-01T01:00:00+00:00", "days": {"2026-01-01": day(20, 12, 0.1), "2026-01-02": day(21, 13, 0.7), "2026-01-04": day(18, 10, 0.2)}},
            # 1/3 做了兩次,同一個時效只取較晚的一次
            {"at": "2026-01-03T01:00:00+00:00", "days": {"2026-01-03": day(19, 11, 0.5), "2026-01-04": day(17, 9, 0.9)}},
            {"at": "2026-01-03T07:00:00+00:00", "days": {"2026-01-03": day(19, 11, 0.5), "2026-01-04": day(16, 9, 0.3)}},
        ]

    def test_errors_are_forecast_minus_observed_and_rain_is_a_contingency(self):
        observed = {"2026-01-02": {"tmax": 20.0, "tmin": 14.0, "rain": 0.0}, "2026-01-04": {"tmax": 15.0, "tmin": 9.0, "rain": 6.0}}
        result = verify.verify(self.runs(), observed)
        day2 = result.at("2026-01-02", 1)
        self.assertAlmostEqual(day2.tmax_error, 1.0)  # 預報 21、實際 20:偏暖 1 度
        self.assertAlmostEqual(day2.tmin_error, -1.0)
        self.assertEqual(day2.rain, "空報")  # 報 70% 卻沒下
        self.assertEqual(result.at("2026-01-04", 3).rain, "漏報")  # 3 天前只報 20%,結果下了 6 mm
        latest = result.at("2026-01-04", 1)
        self.assertEqual((latest.tmax, latest.rain), (16, "漏報"))  # 取 07 時那一次(30%)
        self.assertIsNone(result.at("2026-01-03", 0))  # 當天的預報不算
        one_day = next(s for s in result.scores if s.lead == 1)
        self.assertEqual((one_day.count, one_day.hits, one_day.misses, one_day.false_alarms), (2, 0, 1, 1))
        self.assertAlmostEqual(one_day.tmax_bias, 1.0)
        self.assertAlmostEqual(one_day.tmax_mae, 1.0)

    def test_observed_keeps_only_complete_past_days(self):
        raw = {"daily": {"time": ["2026-01-01", "2026-01-02", "2026-01-03"], "temperature_2m_max": [20, None, 22],
                         "temperature_2m_min": [10, 11, 12], "precipitation_sum": [0, 1, 2]}}
        self.assertEqual(list(verify.parse_observed(raw, "2026-01-03")), ["2026-01-01"])
        self.assertIsNone(verify.verify(self.runs(), {}))
        self.assertIsNone(verify.verify([], {"2026-01-02": {"tmax": 20.0, "tmin": 14.0, "rain": 0.0}}))

    def test_page_shows_verification_when_history_and_observations_exist(self):
        from weekcast import site

        bundle = client.load_raw(FIXTURE)
        now = datetime(2026, 11, 12, 9, tzinfo=timezone.utc)
        value = {"tmax": 27.0, "tmin": 20.0, "pop": 0.6}
        runs = [{"at": "2026-11-10T01:00:00+00:00", "days": {"2026-11-10": value, "2026-11-11": value, "2026-11-12": value}}]
        observed = {"daily": {"time": ["2026-11-10", "2026-11-11", "2026-11-12"], "temperature_2m_max": [26.0, 28.5, 27.0],
                              "temperature_2m_min": [20.0, 21.0, 19.0], "precipitation_sum": [0.0, 3.0, 0.0]}}
        block, data = site.build_place("台北", bundle["surface"], bundle["upper"], 7, bundle["periods"], runs, now, observed)
        self.assertIn("過去幾天報得準不準", block)
        self.assertIn('<span class="verdict-ok">有對</span>', block)
        self.assertIn("高溫 -1.5", block)  # 預報 27、實際 28.5
        self.assertEqual(data["verification"]["checks"][0]["day"], "2026-11-11")
        self.assertEqual(len(data["runs"]), 2)

    def test_observed_request_asks_for_past_days_in_local_time(self):
        from unittest import mock

        with mock.patch.object(client, "_get_json", return_value={}) as get:
            client.fetch_observed(25.0, 121.5, "Asia/Taipei")
        url, params = get.call_args.args[:2]
        self.assertEqual(url, client.FORECAST_URL)
        self.assertEqual((params["timezone"], params["past_days"]), ("Asia/Taipei", 8))


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.forecast = analysis.daily_forecast(load_surface(), 7)
        self.now = datetime(2026, 11, 12, 12, tzinfo=timezone.utc)

    def test_compares_against_an_older_run_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            self.assertIsNone(history.compare(d, 25, 121.5, self.forecast, self.now))
            history.record(d, 25, 121.5, self.forecast, self.now - timedelta(hours=12))
            history.record(d, 25, 121.5, self.forecast, self.now - timedelta(hours=1))  # 太近,同一次起報
            warmer = analysis.daily_forecast(load_surface(), 7)
            warmer[0].tmax.p50 += 2
            result = history.compare(d, 25, 121.5, warmer, self.now)
            self.assertAlmostEqual(result.age_hours, 12)
            self.assertAlmostEqual(result.changes[0].tmax, 2, places=1)
            self.assertAlmostEqual(result.changes[1].tmax, 0, places=1)
            text = report.render("台北", load_surface(), warmer, [], result)
            self.assertIn("高溫上修 2°C", text)

    def test_other_locations_are_not_mixed(self):
        with tempfile.TemporaryDirectory() as tmp:
            history.record(Path(tmp), 25, 121.5, self.forecast, self.now - timedelta(hours=12))
            self.assertIsNone(history.compare(Path(tmp), 35, 139.7, self.forecast, self.now))

    def runs(self, day, pops, tmax=25.0):
        """先前各次起報(每 6 小時一次,由舊到新)對某一天的預報。"""
        ages = range(6 * len(pops), 0, -6)
        return [
            {"at": (self.now - timedelta(hours=age)).isoformat(), "days": {day: {"tmax": tmax, "tmin": 20.0, "pop": pop}}}
            for age, pop in zip(ages, pops)
        ]

    def test_history_covers_half_a_month_however_often_it_updates(self):
        """每 3 小時更新一次時,固定留 40 次只剩 5 天,校驗會缺比較遠的時效。"""
        from dataclasses import replace

        rows, start = [], self.now - timedelta(days=20)
        for step in range(20 * 8 + 1):
            at = start + timedelta(hours=3 * step)
            days = [replace(fc, day=(at.date() + timedelta(days=i)).isoformat()) for i, fc in enumerate(self.forecast)]
            rows = history.extend(rows, days, at)
        self.assertLessEqual(len(rows), 40)
        self.assertEqual(rows, sorted(rows, key=lambda r: r["at"]))
        age = lambda r: self.now - datetime.fromisoformat(r["at"])
        self.assertEqual(sum(age(r) <= timedelta(days=3) for r in rows), 25)  # 最近 3 天每一次都在
        observed = {(self.now.date() - timedelta(days=i)).isoformat(): {"tmax": 20.0, "tmin": 14.0, "rain": 0.0} for i in range(1, 9)}
        self.assertEqual({s.lead: s.count for s in verify.verify(rows, observed).scores}, {lead: 8 for lead in range(1, 7)})

    def test_broken_history_rows_are_dropped(self):
        good = {"at": (self.now - timedelta(hours=6)).isoformat(), "days": {"2026-11-12": {"tmax": 25.0, "tmin": 20.0, "pop": 0.1}}}
        rows = history.extend([{"at": "?"}, {"days": {}}, {"at": self.now.isoformat(), "days": {}}, good], self.forecast, self.now)
        self.assertEqual(rows[0], good)
        self.assertEqual(len(rows), 2)

    def test_repeated_revisions_in_one_direction_are_a_trend(self):
        target = self.forecast[4]  # 11/16,降雨機率 72%
        result = history.compare_runs(self.runs(target.day, [0.30, 0.45, 0.58]), self.forecast, self.now)
        trend = next(t for t in result.trends if t.what == "pop")
        self.assertEqual((trend.day, trend.kind), (target.day, "rising"))
        self.assertEqual(len(trend.values), 4)
        self.assertAlmostEqual(trend.values[-1], target.pop)
        self.assertIn("降雨機率連續 3 次上修(30% → 45% → 58% → 72%)", "\n".join(report.comparison_lines(result)))

    def test_flip_flopping_runs_are_reported_as_swinging(self):
        target = self.forecast[4]
        result = history.compare_runs(self.runs(target.day, [0.75, 0.40]), self.forecast, self.now)
        trend = next(t for t in result.trends if t.what == "pop")
        self.assertEqual(trend.kind, "swinging")
        self.assertIn("來回擺盪", "\n".join(report.comparison_lines(result)))

    def test_small_wobbles_are_not_a_trend(self):
        target = self.forecast[4]
        steady = self.runs(target.day, [target.pop - 0.04, target.pop + 0.03, target.pop - 0.02], target.tmax.p50)
        result = history.compare_runs(steady, self.forecast, self.now)
        self.assertEqual(result.trends, [])
        self.assertEqual(report.comparison_lines(result), ["沒有明顯變化,預報穩定。"])

    def test_runs_from_the_same_model_cycle_count_once(self):
        target = self.forecast[4]
        rows = self.runs(target.day, [0.30, 0.45])
        # 一小時內重跑三次(例如推送程式碼觸發的重建)不能被當成連續三次上修
        rows += [{"at": (self.now - timedelta(hours=h)).isoformat(), "days": {target.day: {"tmax": 25.0, "tmin": 20.0, "pop": pop}}} for h, pop in ((0.9, 0.5), (0.6, 0.55), (0.3, 0.6))]
        result = history.compare_runs(rows, self.forecast, self.now)
        self.assertAlmostEqual(result.age_hours, 6)
        trend = next(t for t in result.trends if t.what == "pop")
        self.assertEqual([round(v, 2) for v in trend.values[:-1]], [0.30, 0.45])


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_text_report_from_file(self):
        code, out, _ = self.run_cli("台北", "--from-file", FIXTURE)
        self.assertEqual(code, 0)
        self.assertIn("台北 未來 7 天天氣預報", out)

    def test_json_output(self):
        code, out, _ = self.run_cli("--from-file", FIXTURE, "--json", "--days", "3")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(len(data["days"]), 3)
        self.assertEqual(data["systems"]["ECMWF"], 51)

    def test_bad_arguments(self):
        self.assertEqual(self.run_cli("--days", "0")[0], 2)
        self.assertEqual(self.run_cli("--lat", "25")[0], 2)

    def test_missing_file_is_a_clean_error(self):
        code, _, err = self.run_cli("--from-file", "/nonexistent.json")
        self.assertEqual(code, 1)
        self.assertIn("無法取得預報", err)

    def test_upper_air_section_is_optional(self):
        self.assertIn("高空分析", self.run_cli("--from-file", FIXTURE)[1])
        self.assertNotIn("高空分析", self.run_cli("--from-file", FIXTURE, "--no-upper")[1])

    def test_surface_only_file_from_older_version_still_works(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "old.json")
            client.save_raw(client.split_bundle(client.load_raw(FIXTURE))[0], path)
            code, out, _ = self.run_cli("--from-file", path)
        self.assertEqual(code, 0)
        self.assertNotIn("高空分析", out)

    def test_json_includes_upper_air(self):
        data = json.loads(self.run_cli("--from-file", FIXTURE, "--json")[1])
        self.assertEqual(len(data["upper"]["days"]), 7)
        self.assertIn("regime", data["upper"]["days"][0])

    def test_known_places_need_no_network(self):
        place = client.geocode("臺北市")
        self.assertAlmostEqual(place.latitude, 25.04)
        self.assertEqual(client.geocode("高雄").longitude, 120.30)
        self.assertEqual(client.geocode("枋寮").latitude, 22.37)

    def test_place_with_explicit_coordinates(self):
        place = client.geocode("恆春@22.00,120.75")
        self.assertEqual((place.name, place.latitude, place.longitude), ("恆春", 22.0, 120.75))
        for bad in ("恆春@abc", "恆春@22", "恆春@99,120"):
            with self.assertRaises(client.FetchError):
                client.geocode(bad)


def make_upper(days=2, z500=None, u250=None, v250=None, t850=None, site=None, latitude=40.0):
    """合成的高空資料。z500/u250/v250/t850 是 (軸, 偏移) → 數值的函式;site 的值可以是逐時刻的串列。"""
    times = [f"2026-01-0{d + 1}T{h:02d}:00" for d in range(days) for h in (0, 12)]
    n = len(times)
    const = lambda value: list(value) if isinstance(value, list) else [value] * n
    profile_values = {
        "wind_speed_250hPa": 40.0, "wind_direction_250hPa": 270.0,
        "geopotential_height_500hPa": 5600.0, "temperature_500hPa": -20.0,
        "wind_speed_500hPa": 20.0, "wind_direction_500hPa": 270.0,
        "temperature_700hPa": 0.0, "relative_humidity_700hPa": 60.0,
        "temperature_850hPa": 8.0, "relative_humidity_850hPa": 65.0,
        "wind_speed_850hPa": 10.0, "wind_direction_850hPa": 270.0,
        "temperature_925hPa": 12.0, "wind_speed_925hPa": 5.0, "wind_direction_925hPa": 270.0,
    } | (site or {})
    hourly = {"time": times}
    for var, value in profile_values.items():
        for key in (var, f"{var}_member01"):
            hourly[f"{key}_ecmwf_ifs025_ensemble"] = const(value)
    points, data = client.cross_points(latitude, 0.0), []
    for point in points:
        where = (point["axis"], point["offset"])
        u = (u250 or (lambda *_: 40.0))(*where)
        v = (v250 or (lambda *_: 0.0))(*where)
        fields = {
            "geopotential_height_500hPa": (z500 or (lambda *_: 5600.0))(*where),
            "wind_speed_250hPa": (u * u + v * v) ** 0.5,
            "wind_direction_250hPa": upper.wind_direction(u, v),
            "temperature_850hPa": (t850 or (lambda *_: 8.0))(*where),
        }
        one = {"time": times}
        for var, value in fields.items():
            one[var] = const(value)
            one[f"{var}_member01"] = const(value)
        data.append({"hourly": one})
    return {"profile": {"hourly": hourly}, "cross": {"points": points, "data": data}}


class UpperToolsTest(unittest.TestCase):
    def test_wind_components_follow_meteorological_convention(self):
        u, v = upper.wind_components(10, 270)  # 西風:由西往東吹
        self.assertAlmostEqual(u, 10)
        self.assertAlmostEqual(v, 0)
        u, v = upper.wind_components(10, 0)  # 北風:由北往南吹
        self.assertAlmostEqual(v, -10)
        for direction in (0, 45, 135, 225, 359):
            self.assertAlmostEqual(upper.wind_direction(*upper.wind_components(7, direction)), direction)
        self.assertEqual(upper.compass(225), "西南")
        self.assertEqual(upper.compass(350), "北")

    def test_dew_point_and_k_index(self):
        self.assertAlmostEqual(upper.dew_point(20, 100), 20, places=3)
        self.assertLess(upper.dew_point(20, 50), 10)
        humid = upper.k_index(t850=20, rh850=90, t700=8, rh700=85, t500=-8)
        dry = upper.k_index(t850=20, rh850=40, t700=8, rh700=20, t500=-8)
        self.assertGreater(humid, 30)
        self.assertLess(dry, 15)

    def test_axes_are_located_between_grid_points(self):
        offsets = list(range(-40, 41, 5))
        wave = [5600 - 60 * math.cos(math.radians((o + 12) * 6)) for o in offsets]  # 槽在 -12°,脊在 +18°
        troughs, ridges = upper.find_axes(offsets, wave, 20)
        self.assertEqual(len(troughs), 1)
        self.assertAlmostEqual(troughs[0], -12, delta=1)
        self.assertAlmostEqual(ridges[0], 18, delta=1)

    def test_small_wiggles_are_not_axes(self):
        offsets = list(range(-40, 41, 5))
        bumpy = [5600 + o + (3 if i % 2 else 0) for i, o in enumerate(offsets)]
        self.assertEqual(upper.find_axes(offsets, bumpy, 20), ([], []))

    def test_flow_regime_from_trough_position(self):
        offsets = list(range(-40, 41, 5))
        wave = lambda axis: [5600 - 60 * math.cos(math.radians((o - axis) * 6)) for o in offsets]
        self.assertEqual(upper.classify_flow(offsets, wave(-12), 40)[0], "槽前")
        self.assertEqual(upper.classify_flow(offsets, wave(12), 40)[0], "槽後")
        self.assertEqual(upper.classify_flow(offsets, wave(0), 40)[0], "槽線過境")
        self.assertEqual(upper.classify_flow(offsets, wave(30), 40)[0], "脊線上")
        self.assertEqual(upper.classify_flow(offsets, [5600] * len(offsets), 40)[0], "平直")
        self.assertEqual(upper.classify_flow(offsets, wave(-12), 10, easterly=True)[0], "東風帶")


class UpperAnalysisTest(unittest.TestCase):
    def test_divergence_sign_and_size(self):
        # 西風往東每 10° 增加 10 m/s:空氣流出比流入多 → 輻散
        day = upper.analyse(make_upper(u250=lambda axis, o: 40 + o if axis == "we" else 40), 0.0)[0]
        self.assertAlmostEqual(day.div250, 10 / (6_371_000 * math.radians(10)) * 1e5, places=2)
        day = upper.analyse(make_upper(u250=lambda axis, o: 40 - o if axis == "we" else 40), 0.0)[0]
        self.assertLess(day.div250, -0.3)
        self.assertIn("250 hPa 高層輻合", day.sink)

    def test_cold_advection_when_wind_blows_from_the_cold_side(self):
        colder_north = lambda axis, o: 8 - 0.8 * o if axis == "ns" else 8
        northerly = {"wind_speed_850hPa": 10.0, "wind_direction_850hPa": 0.0}
        southerly = {"wind_speed_850hPa": 10.0, "wind_direction_850hPa": 180.0}
        cold = upper.analyse(make_upper(t850=colder_north, site=northerly), 40.0)[0]
        warm = upper.analyse(make_upper(t850=colder_north, site=southerly), 40.0)[0]
        self.assertAlmostEqual(cold.tadv850, -10 * 8 / (6_371_000 * math.radians(10)) * 86400, places=2)
        self.assertAlmostEqual(warm.tadv850, -cold.tadv850, places=5)
        self.assertIn("850 hPa 冷平流", cold.sink)
        self.assertIn("850 hPa 暖平流", warm.lift)

    def test_jet_axis_is_found_on_the_north_south_section(self):
        core = lambda axis, o: 70 - 3 * abs(o - 10) if axis == "ns" else 40
        day = upper.analyse(make_upper(u250=core), 30.0)[0]
        self.assertEqual(day.jet_offset, 10)
        self.assertAlmostEqual(day.jet_core, 70)
        self.assertTrue(day.has_jet)
        calm = upper.analyse(make_upper(u250=lambda *_: 15, site={"wind_speed_250hPa": 15.0}), 30.0)[0]
        self.assertFalse(calm.has_jet)

    def test_trough_ahead_with_deep_moisture_means_rain(self):
        trough_west = lambda axis, o: 5600 - 60 * math.cos(math.radians((o + 10) * 6)) if axis == "we" else 5600
        moist = {"relative_humidity_700hPa": 85.0, "relative_humidity_850hPa": 90.0}
        diverging = lambda axis, o: 40 + o if axis == "we" else 40
        day = upper.analyse(make_upper(z500=trough_west, u250=diverging, site=moist), 40.0)[0]
        self.assertEqual(day.regime, "槽前")
        self.assertAlmostEqual(day.trough, -10, delta=1)
        self.assertEqual(day.outlook, "wet")

    def test_moisture_only_at_low_levels_is_shallow_rain(self):
        capped = {"relative_humidity_700hPa": 30.0, "relative_humidity_850hPa": 90.0}
        day = upper.analyse(make_upper(site=capped), 40.0)[0]
        self.assertEqual((day.moisture, day.outlook), ("淺層", "shallow"))

    def test_subtropical_high_only_applies_in_the_subtropics(self):
        high = {"geopotential_height_500hPa": 5900.0}
        flagged = lambda lat: upper.analyse(make_upper(site=high, latitude=lat), lat)[0].subtropical_high
        self.assertTrue(flagged(25.0))
        self.assertTrue(flagged(-30.0))
        self.assertFalse(flagged(50.0))
        self.assertFalse(flagged(2.0))  # 赤道附近高度本來就這麼高

    def test_moist_unstable_tropics_get_showers_without_lift(self):
        tropical = {"relative_humidity_700hPa": 80.0, "relative_humidity_850hPa": 85.0, "temperature_850hPa": 19.0,
                    "temperature_700hPa": 9.0, "temperature_500hPa": -5.0, "geopotential_height_500hPa": 5895.0}
        day = upper.analyse(make_upper(site=tropical, latitude=2.0), 2.0)[0]
        self.assertGreaterEqual(day.k, 30)
        self.assertEqual(day.sink, [])
        self.assertEqual(day.outlook, "showery")

    def test_displayed_trough_matches_the_regime(self):
        # 槽前時要回報西邊(上游)的槽,即使東邊有一條更近的
        offsets = list(range(-40, 41, 5))
        # 主槽在西 20°;東 15° 另有一個較近的短槽,兩者之間是東 10° 的脊
        heights = [5700, 5680, 5650, 5620, 5600, 5615, 5635, 5655, 5675, 5695, 5710, 5690, 5720, 5740, 5755, 5765, 5770]
        regime, trough, ridge = upper.classify_flow(offsets, heights, 40)
        self.assertEqual(regime, "槽前")
        self.assertAlmostEqual(trough, -20, delta=1)
        self.assertAlmostEqual(ridge, 10, delta=1)

    def test_hemisphere_wording(self):
        rows = [upper.UpperDay(day="2026-01-01", regime="槽前", trough=-8.0), upper.UpperDay(day="2026-01-02", regime="槽後", trough=9.0)]
        north = report.upper_impact(rows, [], southern=False)[0]
        south = report.upper_impact(rows, [], southern=True)[0]
        self.assertIn("通過前高空吹偏南風", north)
        self.assertIn("通過前高空吹偏北風", south)

    def test_jet_at_section_edge_is_marked(self):
        edge = lambda axis, o: 40 + 2 * o if axis == "ns" else 40
        day = upper.analyse(make_upper(u250=edge), 30.0)[0]
        self.assertTrue(day.jet_at_edge)
        self.assertEqual(report._jet(day), "北 20°+ 80")

    def test_wind_shift_to_the_cold_side_is_a_front(self):
        times = [f"2026-01-0{d}T{h:02d}:00" for d in (1, 2) for h in (0, 6, 12, 18)]
        winds = [upper.wind_components(s, d) for s, d in ((5, 250), (4, 260), (4, 270), (3, 265), (4, 350), (7, 40), (8, 50), (8, 50))]
        u, v = [w[0] for w in winds], [w[1] for w in winds]
        temperature = [18, 18, 19, 19, 17, 15, 13, 12]
        shifts = upper.find_wind_shifts(times, u, v, temperature, 25.0)
        self.assertEqual(list(shifts), ["2026-01-02"])  # 同一道鋒面只記一次
        shift = shifts["2026-01-02"]
        self.assertEqual((shift.start, shift.end), ("2026-01-01T18:00", "2026-01-02T00:00"))
        self.assertEqual((upper.compass(shift.from_dir), upper.compass(shift.to_dir)), ("西", "北"))
        self.assertAlmostEqual(shift.cooling, 7)
        self.assertIn("之後一天內 925 hPa 降溫 7°C", report.shift_text(shift))
        # 南半球的冷空氣從南邊來;赤道附近沒有鋒面;轉成偏南的暖風不算
        self.assertEqual(upper.find_wind_shifts(times, u, v, temperature, -25.0), {})
        self.assertEqual(upper.find_wind_shifts(times, u, v, temperature, 5.0), {})
        self.assertEqual(list(upper.find_wind_shifts(times, u, [-x for x in v], temperature, -25.0)), ["2026-01-02"])

    def test_wind_speed_survives_a_shift_within_the_day(self):
        # 上半天西風 8、下半天東北風 8:向量平均幾乎抵銷,但風速仍是 8
        turning = {"wind_speed_925hPa": [8.0, 8.0, 8.0, 8.0], "wind_direction_925hPa": [270.0, 45.0, 45.0, 45.0],
                   "relative_humidity_850hPa": 90.0, "relative_humidity_700hPa": 80.0}
        first, second = upper.analyse(make_upper(site=turning, latitude=25.0), 25.0)
        self.assertAlmostEqual(first.wind925, 8)
        self.assertIsNotNone(first.shift)
        self.assertIn("925 hPa 低層鋒面通過", first.lift)
        self.assertIsNone(second.shift)
        self.assertIn("西→東北 8", report.upper_rows([first])[1])

    def test_advection_is_computed_before_averaging(self):
        # 北冷南暖;上半天南風(暖平流)、下半天北風(冷平流)而且更強。
        # 風先平均再乘梯度會算成弱冷平流;逐時刻計算後平均才是對的。
        colder_north = lambda axis, o: 8 - 0.8 * o if axis == "ns" else 8
        swing = {"wind_speed_850hPa": [10.0, 20.0, 10.0, 10.0], "wind_direction_850hPa": [180.0, 0.0, 180.0, 180.0]}
        day = upper.analyse(make_upper(t850=colder_north, site=swing), 40.0)[0]
        gradient = -8 / (6_371_000 * math.radians(10))  # 往北每公尺降幾度
        expected = (-(10 * gradient) - (-20 * gradient)) / 2 * 86400
        self.assertAlmostEqual(day.tadv850, expected, places=3)
        self.assertLess(day.tadv850, 0)

    def test_divergence_includes_the_spherical_term(self):
        # 風場各處都是南風 20 m/s:平面上沒有輻散,但經線往極地收攏,球面上是輻合
        day = upper.analyse(make_upper(u250=lambda *_: 0.0, v250=lambda *_: 20.0, latitude=40.0), 40.0)[0]
        self.assertAlmostEqual(day.div250, -20 * math.tan(math.radians(40)) / 6_371_000 * 1e5, places=3)

    def test_cape_and_pwat_are_optional_and_cape_marks_instability(self):
        plain = upper.analyse(make_upper(), 40.0)[0]
        self.assertIsNone(plain.cape)
        self.assertIsNone(plain.pwat)
        self.assertFalse(plain.unstable)
        juicy = {"cape": [200.0, 1500.0, 0.0, 0.0], "total_column_integrated_water_vapour": [60.0, 62.0, 40.0, 40.0]}
        first, second = upper.analyse(make_upper(site=juicy), 40.0)
        self.assertEqual((first.cape, first.pwat), (1500.0, 61.0))  # CAPE 取當天最大,PWAT 取平均
        self.assertLess(first.k, upper.K_UNSTABLE)
        self.assertTrue(first.unstable)  # K 指數不到 30,但 CAPE 夠大
        self.assertFalse(second.unstable)
        self.assertEqual(report.upper_rows([first])[1][-3:], ["61", f"{first.k:.0f}", "1500"])

    def test_trough_passage(self):
        row = lambda day, regime, trough: upper.UpperDay(day=day, regime=regime, trough=trough)
        self.assertEqual(
            upper.trough_passage([row("d1", "槽前", -20.0), row("d2", "槽前", -8.0), row("d3", "槽後", 9.0)]), ("d2", "d3")
        )
        self.assertEqual(upper.trough_passage([row("d1", "槽前", -8.0), row("d2", "槽線過境", 1.0)]), ("d2", "d2"))
        self.assertIsNone(upper.trough_passage([row("d1", "槽前", -30.0), row("d2", "槽前", -25.0)]))


class RealUpperDataTest(unittest.TestCase):
    """2026-11-12 台北的真實高空資料(成員已抽稀)。"""

    @classmethod
    def setUpClass(cls):
        cls.rows = {r.day: r for r in upper.analyse(load_upper(), 25.0, 7)}

    def test_ridge_and_subtropical_high_on_the_first_day(self):
        first = self.rows["2026-11-12"]
        self.assertEqual(first.regime, "脊線上")
        self.assertTrue(first.subtropical_high)
        self.assertEqual(first.jet_offset, 10)  # 噴流軸在北方 10°
        self.assertGreater(first.jet_core, 50)

    def test_trough_approaches_then_passes(self):
        offsets = [self.rows[f"2026-11-{d}"].trough for d in (13, 14, 16)]
        self.assertTrue(offsets[0] < offsets[1] < offsets[2] < 0)  # 槽線逐日東移靠近
        self.assertEqual(upper.trough_passage(list(self.rows.values())), ("2026-11-16", "2026-11-17"))

    def test_rainy_day_under_dry_mid_levels_is_flagged_as_shallow(self):
        day = self.rows["2026-11-15"]
        self.assertEqual(day.outlook, "shallow")
        forecast = analysis.daily_forecast(load_surface(), 7)
        text = "\n".join(report.upper_impact(list(self.rows.values()), forecast))
        self.assertIn("11/15(日)", text)
        self.assertIn("雨量不大", text)

    def test_low_level_fronts_are_found_on_the_days_the_wind_turns(self):
        self.assertEqual([d for d, r in self.rows.items() if r.shift], ["2026-11-15", "2026-11-18"])
        surge = self.rows["2026-11-18"]
        self.assertEqual((upper.compass(surge.shift.from_dir), upper.compass(surge.shift.to_dir)), ("西", "北"))
        self.assertGreater(surge.shift.cooling, 5)  # 東北季風增強:一天內 925 hPa 降溫超過 5°C
        # 逐日向量平均會把這天的風抵銷到只剩 2 m/s
        self.assertGreater(surge.wind925, 4)
        forecast = analysis.daily_forecast(load_surface(), 7)
        line = next(t for t in report.upper_impact(list(self.rows.values()), forecast) if t.startswith("11/18"))
        self.assertIn("低層鋒面", line)
        self.assertIn("與系集降雨機率 97% 一致", line)

    def test_upper_verdict_is_not_settled_when_rain_is_likely(self):
        """高空不利上升、地面卻有三成以上機率下雨的日子,只說高空的狀況,不寫「天氣穩定」。"""
        fc = analysis.daily_forecast(load_surface(), 7)[0]
        for verdict, seen in (("高空不利上升運動,天氣穩定", "高空不利上升運動"), ("高空不利上升、水氣不足,天氣穩定", "高空不利上升、水氣不足")):
            row = upper.UpperDay(fc.day, outlook="stable", verdict=verdict, sink=["500 hPa 脊線上"])
            line = lambda pop: report.upper_impact([row], [analysis.DayForecast(**{**fc.__dict__, "pop": pop})])[-1]
            self.assertIn(f":{verdict}(500 hPa 脊線上);與系集少雨一致", line(0.1))
            self.assertIn(f":{seen}(500 hPa 脊線上)。", line(0.45))
            self.assertIn(f":{seen}(500 hPa 脊線上);但系集降雨機率 80%", line(0.8))

    def test_shallow_moisture_wording_follows_the_expected_rain(self):
        fc = analysis.daily_forecast(load_surface(), 7)[0]
        row = upper.UpperDay(fc.day, regime="槽線過境", rh850=85.0, rh700=30.0)
        upper._assess(row)
        line = lambda pop, mm: report.upper_impact([row], [analysis.DayForecast(**{
            **fc.__dict__, "pop": pop, "precip": analysis.Spread(0, mm, mm * 2, 0, mm)})])[-1].split(":", 1)[1]
        self.assertTrue(line(0.03, 0).startswith("有舉升,但水氣只在低層、中層乾燥,不太會下雨("), line(0.03, 0))
        self.assertIn("降雨以淺層為主、雨量有限", line(0.9, 3))
        self.assertIn(";降雨機率雖有 90%,雨量不大(中位數 3 mm)", line(0.9, 3))
        self.assertTrue(line(0.9, 13).startswith("有舉升,但水氣只在低層、中層乾燥("), line(0.9, 13))
        self.assertIn(";但系集降雨機率 90%、中位數 13 mm,比高空條件看起來更容易下雨,以系集為準", line(0.9, 13))

    def test_mid_level_drying_within_the_day_is_reported(self):
        day = self.rows["2026-11-15"]
        self.assertGreater(day.rh700_early, 70)
        self.assertLess(day.rh700_late, 30)
        forecast = analysis.daily_forecast(load_surface(), 7)
        line = next(t for t in report.upper_impact(list(self.rows.values()), forecast) if t.startswith("11/15"))
        self.assertIn("中層在當天轉乾", line)

    def test_all_levels_are_filled(self):
        for row in self.rows.values():
            for name in ("wind250", "div250", "z500", "rh700", "t850", "tadv850", "wind925", "k"):
                self.assertIsNotNone(getattr(row, name), f"{row.day} {name}")


class SiteTest(unittest.TestCase):
    def test_page_and_data_are_generated_offline(self):
        from weekcast import site

        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(site.main(["台北", "--out", tmp, "--from-file", FIXTURE]), 0)
            page = (Path(tmp) / "index.html").read_text(encoding="utf-8")
            data = json.loads((Path(tmp) / "data.json").read_text(encoding="utf-8"))
        self.assertIn('<article class="place" data-name="台北"', page)
        self.assertIn("逐日高空分析", page)
        self.assertEqual(page.count('class="d d'), 7)  # 時間軸每天一欄
        self.assertEqual(page.count('<svg viewBox="0 0 760'), 2)  # 兩張圖表(天氣圖示與橫幅另外算)
        self.assertEqual(len(data["places"]["台北"]["days"]), 7)
        # 四個頁面都在同一個檔案裡,用網址切換;地點頁有六個分頁
        for name in ("overview", "place", "radar", "about"):
            self.assertEqual(page.count(f'<section class="page{" on" if name == "overview" else ""}" data-page="{name}"'), 1)
        self.assertEqual(page.count('<section class="view"'), len(site.TABS))
        self.assertIn('<a href="#/place/0/summary">台北</a>', page)  # 總覽的表格連到地點頁
        self.assertIn('<table class="glance"', page)  # 總覽頁的一覽表
        self.assertNotIn("<th>主要影響系統</th><th><a", page)  # 總覽不再用多數決的單一欄位
        # 每個地點寫出自己的影響系統(不取多數決);現在放在一覽表下方「為什麼」的各地分段裡
        self.assertIn('<div class="why-row" data-place="台北"><a href="#/place/0/synoptic">台北</a><ol><li class="fair"><b>', page)
        self.assertIn("</b>副熱帶高壓籠罩<small>", page)
        self.assertEqual(len(data["places"]["台北"]["briefing"]["stages"]), 3)
        self.assertIsNone(data["places"]["台北"]["verification"])
        self.assertIn("還沒有可以校驗的紀錄", page)

    def test_trend_section_uses_the_previously_published_data(self):
        from weekcast import site

        now = datetime.now(timezone.utc)
        days = {d: {"tmax": 25.0, "tmin": 20.0, "pop": pop} for d, pop in (("2026-11-16", 0.30), ("2026-11-17", 0.36))}
        older = {d: v | {"pop": v["pop"] - 0.2 if d == "2026-11-16" else v["pop"]} for d, v in days.items()}
        previous = {
            "generated": (now - timedelta(hours=6)).isoformat(),
            "places": {},
            "runs": {
                "台北": [{"at": (now - timedelta(hours=12)).isoformat(), "days": older}, {"at": (now - timedelta(hours=6)).isoformat(), "days": days}],
                "高雄": [{"at": (now - timedelta(hours=6)).isoformat(), "days": days}],
            },
        }
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            (Path(tmp) / "previous.json").write_text(json.dumps(previous), encoding="utf-8")
            code = site.main(["台北", "--out", tmp, "--from-file", FIXTURE, "--previous", str(Path(tmp) / "previous.json")])
            page = (Path(tmp) / "index.html").read_text(encoding="utf-8")
            data = json.loads((Path(tmp) / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertIn("<h2>預報趨勢:和前幾次比</h2>", page)
        self.assertIn("11/16(一):降雨機率提高 42 個百分點;降雨機率連續 2 次上修(10% → 30% → 72%)", page)
        self.assertEqual(len(data["runs"]["台北"]), 3)  # 先前兩次加上這一次
        self.assertNotIn("runs", data["places"]["台北"])
        self.assertEqual(data["places"]["台北"]["comparison"]["trends"][0]["kind"], "rising")

    def test_first_run_and_old_format_have_no_trend_but_do_not_fail(self):
        from weekcast import site

        self.assertEqual(site.load_previous(None), {})
        self.assertEqual(site.load_previous(Path("/nonexistent.json")), {})
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            old = Path(tmp) / "old.json"
            old.write_text("not json", encoding="utf-8")
            self.assertEqual(site.load_previous(old), {})
            # 舊版 data.json 沒有 runs:用它當時的逐日預報當作一筆紀錄
            old.write_text(json.dumps({"generated": "2026-11-12T02:00:00+00:00", "places": {"台北": {"days": [
                {"day": "2026-11-13", "tmax": {"p50": 28.0}, "tmin": {"p50": 21.0}, "pop": 0.05}]}}}), encoding="utf-8")
            self.assertEqual(site.load_previous(old)["台北"][0]["days"]["2026-11-13"]["pop"], 0.05)
            self.assertEqual(site.main(["台北", "--out", tmp, "--from-file", FIXTURE]), 0)
            self.assertIn("還沒有 5 小時以前的預報可以比較", (Path(tmp) / "index.html").read_text(encoding="utf-8"))

    def test_text_is_escaped(self):
        from weekcast import site

        page = site.build_page([("<b>x</b>", "")], datetime(2026, 1, 1, tzinfo=timezone.utc), ["a&b"])
        self.assertNotIn("<b>x</b>", page)
        self.assertIn('data-generated="2026-01-01T00:00:00+00:00"', page)
        self.assertIn('id="notes"', page)
        self.assertIn("這不是官方預報", page)
        self.assertIn("a&amp;b", page)

    def test_no_page_when_every_place_fails(self):
        from weekcast import site

        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(site.main(["台北", "--out", tmp, "--from-file", "/nonexistent.json"]), 1)
            self.assertFalse((Path(tmp) / "index.html").exists())


class RateLimitTest(unittest.TestCase):
    def fake(self, outcomes):
        import urllib.error
        from unittest import mock

        calls, sleeps = [], []

        def urlopen(request, timeout=None):
            calls.append(request.full_url)
            outcome = outcomes[min(len(calls) - 1, len(outcomes) - 1)]
            if isinstance(outcome, tuple):
                code, reason = outcome
                body = io.BytesIO(json.dumps({"error": True, "reason": reason}).encode())
                raise urllib.error.HTTPError(request.full_url, code, "err", {}, body)
            return contextlib.closing(io.BytesIO(json.dumps(outcome).encode()))

        patches = [mock.patch("urllib.request.urlopen", urlopen), mock.patch("time.sleep", sleeps.append)]
        return calls, sleeps, patches

    def run_get(self, outcomes):
        calls, sleeps, patches = self.fake(outcomes)
        with patches[0], patches[1]:
            try:
                result = client._get_json("https://example.test/x", {})
            except client.FetchError as err:
                result = err
        return result, calls, sleeps

    def test_minutely_limit_waits_and_retries(self):
        limited = (429, "Minutely API request limit exceeded. Please try again in one minute.")
        result, calls, sleeps = self.run_get([limited, limited, {"ok": 1}])
        self.assertEqual(result, {"ok": 1})
        self.assertEqual(len(calls), 3)
        self.assertEqual(sleeps, [client.MINUTE_WAIT, client.MINUTE_WAIT])

    def test_minutely_limit_gives_up_eventually(self):
        limited = (429, "Minutely API request limit exceeded.")
        result, calls, _ = self.run_get([limited])
        self.assertIsInstance(result, client.FetchError)
        self.assertEqual(len(calls), client.MAX_MINUTE_WAITS + 1)

    def test_daily_limit_fails_immediately(self):
        result, calls, sleeps = self.run_get([(429, "Daily API request limit exceeded. Please try again tomorrow.")])
        self.assertIsInstance(result, client.FetchError)
        self.assertEqual((len(calls), sleeps), (1, []))


class PeriodTest(unittest.TestCase):
    def raw(self, rain_by_step, members=2):
        """一整天每 3 小時一筆,外加隔天 00:00(晚上時段的最後一筆雨量標示在那裡)。"""
        times = [f"2026-01-01T{h:02d}:00" for h in range(0, 24, 3)] + ["2026-01-02T00:00"]
        hourly = {"time": times}
        for m in range(members):
            tag = "" if m == 0 else f"_member{m:02d}"
            hourly[f"precipitation{tag}_ncep_gefs025"] = list(rain_by_step)
            hourly[f"temperature_2m{tag}_ncep_gefs025"] = [18, 17, 19, 23, 26, 27, 24, 21, 19]
            hourly[f"cloud_cover{tag}_ncep_gefs025"] = [20] * 9
        return {"hourly": hourly}

    def test_rain_lands_in_the_right_part_of_the_day(self):
        from weekcast import periods

        # 雨量是往前累積的:標示 15:00 的 2 mm 下在 12–15 時,標示 18:00 的 3 mm 下在 15–18 時
        rows = {r.name: r for r in periods.period_forecast(self.raw([0, 0, 0, 0, 0, 2, 3, 0, 0]), 1)}
        self.assertEqual(list(rows), ["凌晨", "上午", "下午", "晚上"])
        self.assertEqual([rows[n].pop for n in rows], [0, 0, 1, 0])
        self.assertAlmostEqual(rows["下午"].precip.p50, 5)
        self.assertAlmostEqual(rows["下午"].temp.p50, 26.5)  # 氣溫是瞬間值,取 12 與 15 時
        self.assertAlmostEqual(rows["凌晨"].temp.p50, 17.5)
        self.assertEqual(rows["上午"].sky, "晴")

    def test_rain_stamped_at_noon_fell_in_the_morning(self):
        from weekcast import periods

        rows = {r.name: r for r in periods.period_forecast(self.raw([9, 0, 0, 0, 4, 0, 0, 0, 6]), 1)}
        # 標示 00:00 的 9 mm 是前一天晚上下的,不屬於今天;標示隔天 00:00 的 6 mm 屬於今天晚上
        self.assertEqual([rows[n].precip.p50 for n in rows], [0, 4, 0, 6])

    def test_chance_of_more_rain_in_each_period(self):
        from weekcast import periods

        # 上午 2+4=6 mm(到撐傘門檻、不到 15 mm),下午 9+8=17 mm(雨勢明顯),晚上只有 1 mm
        rows = {r.name: r for r in periods.period_forecast(self.raw([0, 0, 0, 2, 4, 9, 8, 0, 1]), 1)}
        self.assertEqual([rows[n].pop for n in rows], [0, 1, 1, 1])
        self.assertEqual([rows[n].pop_5mm for n in rows], [0, 1, 1, 0])
        self.assertEqual([rows[n].pop_15mm for n in rows], [0, 0, 1, 0])
        self.assertIn("(≥5mm 100%)", report.period_rows(list(rows.values()))[1][2])
        self.assertNotIn("≥5mm", report.period_rows(list(rows.values()))[1][4])

    def test_period_totals_add_up_to_the_day(self):
        from weekcast import periods

        rows = periods.period_forecast(self.raw([5.0, 0.4, 0.3, 0.1, 0.0, 0.1, 0.1, 0.1, 0.3]), 1)
        self.assertAlmostEqual(sum(r.precip.p50 for r in rows), 1.4)

    def test_daily_totals_are_rebuilt_from_the_three_hourly_steps(self):
        """資料來源的每日雨量早了 3–9 小時,傍晚的雨會算到隔天;要用每 3 小時的資料重算。"""
        from weekcast import periods

        raw = self.raw([4.0, -0.1, 0, 0, 0, 0, 1.0, 2.0, 3.0])  # 標示 00:00 的 4 mm 是前一天晚上下的
        days = ["2026-01-01", "2026-01-02"]
        ens = analysis.parse(make_raw(days, {"ncep_gefs025": simple_system([[20.0, 21.0]] * 2, [[4.9, 5.0]] * 2)}))
        periods.refine_daily(ens, raw)
        self.assertEqual(ens.daily["GEFS"]["precipitation_sum"], [[6.0, 5.0]] * 2)  # 1/2 沒有涵蓋到,保留原本的值
        by_period = sum(r.precip.p50 for r in periods.period_forecast(raw, 1))
        self.assertAlmostEqual(analysis.daily_forecast(ens)[0].precip.p50, by_period)

    def test_place_page_uses_the_rebuilt_daily_totals(self):
        from weekcast import periods, site

        bundle = client.load_raw(FIXTURE)
        _, data = site.build_place("台北", bundle["surface"], None, 7, bundle["periods"])
        rows = periods.by_day(periods.period_forecast(bundle["periods"], 7))
        for day in data["days"][:6]:
            wettest = max(p.pop for p in rows[day["day"]].values())
            self.assertGreaterEqual(day["pop"], wettest - 0.35)  # 整天的門檻是 1 mm、時段是 0.5 mm,不會差太多
        # 高空或時段資料壞掉時仍然給得出逐日預報
        _, plain_data = site.build_place("台北", bundle["surface"], None, 7, {"hourly": {}})
        self.assertEqual(len(plain_data["days"]), 7)

    def test_period_without_its_last_step_has_no_rain_total(self):
        from weekcast import periods

        raw = self.raw([0, 0, 0, 0, 0, 0, 0, 3, 9])
        for series in raw["hourly"].values():
            series.pop()  # 資料只到 21:00,晚上時段缺最後 3 小時
        evening = periods.period_forecast(raw)[-1]
        self.assertEqual(evening.name, "晚上")
        self.assertIsNone(evening.pop)
        self.assertIsNone(evening.precip)
        self.assertAlmostEqual(evening.temp.p50, 22.5)
        self.assertEqual(report.period_rows([evening])[1][-1], "22°")

    def test_real_data_has_four_periods_for_each_of_seven_days(self):
        from weekcast import periods

        rows = periods.period_forecast(client.load_raw(FIXTURE)["periods"], 7)
        self.assertEqual(len(rows), 28)
        # 存檔只到最後一天 21:00,所以最後一個晚上沒有完整的雨量
        self.assertEqual([r.name for r in rows if r.pop is None], ["晚上"])
        for r in rows:
            self.assertTrue(r.pop is None or 0 <= r.pop <= 1)
            self.assertTrue(r.temp.p10 <= r.temp.p50 <= r.temp.p90)
        afternoons = [r.temp.p50 for r in rows if r.name == "下午"]
        dawns = [r.temp.p50 for r in rows if r.name == "凌晨"]
        # 平常下午比凌晨暖;11/18 冷空氣南下,白天升不了溫,所以只檢查前六天
        self.assertTrue(all(a > d for a, d in zip(afternoons[:6], dawns[:6])))
        self.assertLess(afternoons[6] - dawns[6], 2)

    def test_fetch_asks_for_one_extra_day(self):
        from unittest import mock

        with mock.patch.object(client, "_get_json", return_value={}) as get:
            client.fetch_periods(25.0, 121.5, 7, "Asia/Taipei")
        self.assertEqual(get.call_args.args[1]["forecast_days"], 8)

    def test_report_and_page_show_periods(self):
        from weekcast import site

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main(["--from-file", FIXTURE])
        self.assertIn("時段預報", out.getvalue())
        self.assertIn("下午 12–18", out.getvalue())
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            page = (Path(tmp) / "index.html").read_text(encoding="utf-8")
            data = json.loads((Path(tmp) / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(page.count('class="cell"'), 28)
        # 時間軸每天有四根時段降雨的小柱;最後一晚資料不完整,畫成「–」
        self.assertEqual(page.count('class="pcol"'), 7)
        self.assertEqual(page.count('<span class="na">'), 1)
        self.assertIn("下到 5 mm 以上(要撐傘)", page)
        self.assertIn("pop_5mm", data["places"]["台北"]["periods"][0])
        self.assertIn('id="radar"', page)
        self.assertIn('data-lat="25.0"', page)
        self.assertEqual(len(data["places"]["台北"]["periods"]), 28)


class BrowserSearchTest(unittest.TestCase):
    """網頁搜尋欄用的進入點:抓資料的方式不同,分析必須和命令列相同。"""

    def fake_get(self, fail=()):
        bundle = client.load_raw(FIXTURE)
        asked = []

        async def get(params):
            asked.append(params)
            kind = "cross" if "," in params["latitude"] else "profile" if "wind_speed_unit" in params else (
                "periods" if params.get("temporal_resolution") == "hourly_3" else "surface")
            if kind in fail:
                raise RuntimeError("HTTP 429")
            return {"surface": bundle["surface"], "profile": bundle["upper"]["profile"],
                    "cross": bundle["upper"]["cross"]["data"], "periods": bundle["periods"]}[kind]

        return get, asked

    def run_forecast(self, fail=()):
        import asyncio
        from weekcast import browser

        get, asked = self.fake_get(fail)
        return asyncio.run(browser.forecast("枋寮", 25.05, 121.53, 7, get)), asked

    def test_bundle_serves_both_the_place_tab_and_the_comparison(self):
        import asyncio
        from weekcast import browser

        get, asked = self.fake_get()
        out = json.loads(asyncio.run(browser.bundle("東港", 22.46, 120.47, 7, get)))
        self.assertEqual(len(asked), 4)  # 抓一次,地點分頁與總覽的比較共用
        self.assertEqual(out["block"].count('data-view="summary"'), 1)
        self.assertNotIn("runs", out["data"])  # 搜尋的地點沒有歷次紀錄
        self.assertEqual(len(out["data"]["days"]), 7)

    def test_overview_redraws_presets_and_added_places_the_same_way(self):
        import asyncio
        from weekcast import browser, site

        get, _ = self.fake_get()
        added = json.loads(asyncio.run(browser.bundle("東港", 22.46, 120.47, 7, get)))["data"]
        bundle = client.load_raw(FIXTURE)
        raw, upper_raw = client.split_bundle(bundle)
        _, taipei = site.build_place("台北", raw, upper_raw, 7, bundle.get("periods"))
        taipei.pop("runs")  # data.json 裡的預設地點也沒有 runs
        payloads = json.dumps({"台北": taipei, "東港": added}, ensure_ascii=False)
        html = browser.overview(json.dumps(["台北", "東港"]), payloads, json.dumps({"台北": 0, "東港": 5}))
        self.assertIn('<tr data-place="東港" data-tz="Asia/Taipei"><th><a href="#/place/5/summary">東港</a></th>', html)  # 連到它在地點預報裡的分頁
        self.assertIn('<tr data-place="台北" data-tz="Asia/Taipei"><th><a href="#/place/0/summary">台北</a></th>', html)
        self.assertIn('<div class="why-row" data-place="東港">', html)
        self.assertIn('class="hero" data-days=', html)
        self.assertIn('data-name="台北"', html)  # 橫幅是第一個地點
        self.assertIn('id="ovlede"', html)
        # 分頁位置沒給時,照順序
        self.assertIn('href="#/place/0/summary">東港</a>', browser.overview(json.dumps(["東港"]), payloads, "{}"))

    def test_same_sections_as_the_scheduled_page(self):
        block, asked = self.run_forecast()
        self.assertEqual(len(asked), 4)
        for needle in ("凌晨、上午、下午、晚上", "逐日高空分析", "逐日預報", "133 個系集成員", "這一週怎麼分段"):
            self.assertIn(needle, block)
        for view in ("summary", "daily", "synoptic", "models", "risk", "verify"):
            self.assertEqual(block.count(f'data-view="{view}"'), 1)
        self.assertIn("用搜尋欄查的地點沒有保存過去的預報", block)  # 搜尋的地點沒有紀錄,不能校驗
        self.assertEqual(asked[1]["timezone"], "Asia/Taipei")  # 高空資料沿用地面資料的時區
        self.assertTrue(client.url_for(asked[0]).startswith("https://ensemble-api.open-meteo.com/v1/ensemble?latitude=25.05"))

    def test_upper_air_failure_still_gives_surface_forecast(self):
        block, _ = self.run_forecast(fail=("cross", "periods"))
        self.assertIn("逐日預報", block)
        self.assertNotIn("逐日高空分析", block)
        self.assertIn("這次沒有取得高空資料", block)
        self.assertNotIn("凌晨、上午、下午、晚上", block)

    def test_engine_archive_contains_the_package(self):
        import zipfile
        from weekcast import site

        with tempfile.TemporaryDirectory() as tmp:
            site.write_engine(Path(tmp) / "weekcast.zip")
            names = zipfile.ZipFile(Path(tmp) / "weekcast.zip").namelist()
        for module in ("__init__", "analysis", "browser", "client", "periods", "report", "site", "systems", "upper"):
            self.assertIn(f"weekcast/{module}.py", names)


class PlainSummaryTest(unittest.TestCase):
    """給非專業讀者的白話總結。"""

    JARGON = ("槽", "脊線", "輻散", "輻合", "平流", "hPa", "噴流", "K 指數")

    @classmethod
    def setUpClass(cls):
        from weekcast import periods, plain

        cls.plain = plain
        cls.forecast = analysis.daily_forecast(load_surface(), 7)
        cls.upper = upper.analyse(load_upper(), 25.0, 7)
        cls.periods = periods.period_forecast(client.load_raw(FIXTURE)["periods"], 7)
        cls.days = plain.plain_days(cls.forecast, cls.upper, cls.periods)

    def test_every_part_of_the_page_agrees_on_which_days_are_windy(self):
        day = lambda i, gust: analysis.DayForecast(**{
            **self.forecast[0].__dict__, "day": f"2026-01-0{i + 1}", "lead": i, "gust": analysis.Spread(gust, gust, gust), "wind": analysis.Spread(20, 20, 20)})
        week = [day(i, gust) for i, gust in enumerate((62, 58, 61, 30))]  # 1/2 的 58 km/h 還不到門檻
        self.assertEqual([fc.windy for fc in week], [True, False, True, False])
        self.assertIn("1/1(四)、1/3(六)風大", self.plain.week_summary(week).watch)
        self.assertEqual(["風大,騎車和海邊活動要小心" in self.plain._advice(fc, None, None) for fc in week], [True, False, True, False])
        self.assertIn("強風:1/1(四)、1/3(六) 風勢較大。", report.highlights(week))
        roles = [briefing.DayRole(fc.day, "ridge", "") for fc in week]
        self.assertIn(("強風", "1/1(四)、1/3(六)"), [(name, when) for name, when, _ in briefing.hazards(week, roles)])

    def test_one_entry_per_day_without_jargon(self):
        self.assertEqual([d.day for d in self.days], [f.day for f in self.forecast])
        text = self.plain.overview(self.forecast, self.upper) + "".join(d.text() for d in self.days)
        for word in self.JARGON:
            self.assertNotIn(word, text)

    def test_rainy_day_says_when_and_what_to_bring(self):
        saturday = next(d for d in self.days if d.day == "2026-11-14")
        self.assertIn("可能下雨(機率 60%)", saturday.weather)
        self.assertIn("主要在下午和晚上", saturday.weather)
        self.assertIn("帶把傘備用", saturday.advice)
        self.assertTrue(saturday.why.startswith("有機會下雨,因為高空有一道低壓帶從西邊靠近"))
        self.assertIn("看法不一致", saturday.caution)

    def test_shallow_rain_is_explained_as_light(self):
        sunday = next(d for d in self.days if d.day == "2026-11-15")
        self.assertIn("地面會濕的小雨(約 5 毫米)", sunday.weather)
        # 先講會下雨的原因,再講為什麼雨不大
        self.assertTrue(sunday.why.startswith("會下雨,是因為"))
        self.assertIn("雲長不高,所以雨不會太大", sunday.why)
        self.assertEqual(sunday.advice, ["出門帶傘"])

    def test_cooling_day_gets_a_jacket(self):
        last = next(d for d in self.days if d.day == "2026-11-18")
        self.assertIn("比前一天涼", last.weather)
        self.assertIn("明顯變涼,加件外套", last.advice)
        # 高空有高壓卻下雨:要說明兩者的關係,不能只把兩件事並列
        self.assertIn("不過上空有副熱帶高壓,空氣下沉,所以雨不會太大", last.why)

    def test_week_summary_tells_the_story_in_order(self):
        week = self.plain.week_summary(self.forecast, self.upper)
        self.assertEqual(week.headline, "未來一週多雨,只有11/12(四)到11/13(五)、11/17(二)雨比較少。")  # 11/17 還有 36%,不能叫穩定
        self.assertEqual(len(week.story), 5)  # 穩定 → 可能下雨 → 下雨 → 穩定 → 下雨
        self.assertTrue(week.story[0].startswith("11/12(四)到11/13(五)天氣穩定"))
        self.assertIn("會下雨,而且明顯變涼", week.story[-1])
        self.assertIn("低壓帶接近", week.cause)
        self.assertEqual(len(week.watch), 2)
        for word in self.JARGON:
            self.assertNotIn(word, week.text())

    def test_week_summary_headlines(self):
        fc = self.forecast[0]
        day = lambda i, pop: analysis.DayForecast(**{**fc.__dict__, "day": f"2026-01-0{i + 1}", "lead": i, "pop": pop})
        headline = lambda pops: self.plain.week_summary([day(i, p) for i, p in enumerate(pops)]).headline
        self.assertIn("幾乎不會下雨", headline([0.0, 0.1, 0.05]))
        self.assertIn("天天都會下雨", headline([0.9, 0.8, 0.7]))
        self.assertIn("前壞後好", headline([0.9, 0.8, 0.1]))
        self.assertIn("前好後壞", headline([0.1, 0.1, 0.5, 0.9]))
        # 好壞交替時不能說前好後壞:穩定 → 下雨 → 穩定 → 可能下雨(線上枋寮實際出現過)
        mixed = headline([0.01, 0.01, 0.75, 0.79, 0.27, 0.08, 0.45])
        self.assertEqual(mixed, "未來一週大致穩定,只有1/3(六)到1/4(日)、1/7(三)會下雨。")
        self.assertIn("多雨,只有", headline([0.9, 0.1, 0.8, 0.1, 0.9]))
        self.assertIsNone(self.plain.week_summary([]))
        # 降雨機率 30–40% 的日子不能叫「穩定」(線上台北實際出現過:1/3、1/4 是 30%、39%)
        self.assertEqual(headline([1.0, 0.8, 0.7, 0.97, 0.6, 0.3, 0.39]), "未來一週前壞後好:前面幾天有雨,1/6(二)起頂多有短暫陣雨。")
        self.assertEqual(headline([0.35, 0.1, 0.5, 0.6]), "未來一週前好後壞:前面幾天頂多有短暫陣雨,1/3(六)起可能下雨。")
        self.assertEqual(headline([0.02, 0.3, 0.89, 0.91, 0.17, 0.04, 0.32]), "未來一週只有1/3(六)到1/4(日)會下雨,其他日子頂多有短暫陣雨。")
        self.assertEqual(headline([0.0, 0.9, 0.9, 0.8, 0.6, 0.33, 0.28]), "未來一週多雨,只有1/1(四)、1/6(二)到1/7(三)雨比較少。")
        self.assertEqual(headline([0.1, 0.25, 0.05]), "未來一週大致穩定,只有1/2(五)可能有短暫陣雨。")
        self.assertEqual(headline([0.35, 0.25, 0.05]), "未來一週頂多有短暫陣雨。")

    def test_week_story_calls_only_dry_days_settled(self):
        fc = self.forecast[0]
        day = lambda i, pop: analysis.DayForecast(**{**fc.__dict__, "day": f"2026-01-0{i + 1}", "lead": i, "pop": pop})
        story = lambda *pops: self.plain.week_summary([day(i, p) for i, p in enumerate(pops)]).story[0]
        self.assertIn("1/2(五)天氣穩定、", story(0.1, 0.25))
        self.assertRegex(story(0.3, 0.39), r"1/2\(五\)(多雲到晴|雲量偏多),偶爾有短暫陣雨,")

    def test_reasons_do_not_contradict_the_expected_rain(self):
        fc = self.forecast[0]
        day = lambda pop, mm, most=0: analysis.DayForecast(**{**fc.__dict__, "pop": pop, "precip": analysis.Spread(0, mm, max(mm, most), 0, mm)})
        high = upper.UpperDay(fc.day, regime="脊線上")
        why = lambda up, *args: self.plain._why(up, day(*args))
        self.assertIn("所以雨不會太大", why(high, 0.9, 3))
        self.assertTrue(why(high, 0.9, 13).endswith("不過高空是高壓,空氣下沉,多少會抑制雨勢。"), why(high, 0.9, 13))  # 13 毫米是「明顯降雨」
        self.assertTrue(why(high, 0.9, 3, 38).endswith("多少會抑制雨勢。"))  # 偏多時會到 38 毫米
        self.assertIn("雨下不大", why(high, 0.5, 1))
        self.assertTrue(why(high, 0.5, 1, 38).endswith("多少會抑制雨勢。"))
        # 同一段不能又說不容易有雷雨、又說可能打雷
        stormy = why(upper.UpperDay(fc.day, regime="脊線上", k=35.0), 0.9, 3)
        self.assertIn("可能伴隨打雷", stormy)
        self.assertNotIn("不容易有雷雨", stormy)
        # 20–40% 的日子頂多短暫陣雨,不是「不足以下雨」「天氣平穩」
        both = upper.UpperDay(fc.day, regime="脊線上", moisture="深厚")
        self.assertIn("但還不足以下雨。", why(both, 0.1, 0))
        self.assertTrue(why(both, 0.33, 0).endswith("雖然從低空到高空都很潮濕,但頂多有短暫陣雨。"), why(both, 0.33, 0))
        quiet = upper.UpperDay(fc.day, regime="平直")
        self.assertEqual([why(quiet, p, 0) for p in (0.1, 0.3)], ["高空沒有明顯的天氣系統,天氣平穩。", "高空沒有明顯的天氣系統,頂多有短暫陣雨。"])
        self.assertIn("不太會下雨", self.plain._weather(analysis.DayForecast(**{**fc.__dict__, "pop": 0.18, "cloud": analysis.Spread(60, 70, 80)}), None, None))

    def test_week_summary_leads_the_report_and_the_pages(self):
        from weekcast import site

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main(["--from-file", FIXTURE])
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[4], "未來一週天氣總結")  # 緊接在標題與資料來源之後
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            page = (Path(tmp) / "index.html").read_text(encoding="utf-8")
            data = json.loads((Path(tmp) / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(page.count('class="week"'), 1)  # 地點頁一塊;總覽頁改成一覽表,文字說明用連結
        overview_page = page[page.index('data-page="overview"'):]
        self.assertIn('href="#/place/0/plain">台北</a>:未來一週', overview_page)  # 總覽頁連到各地的文字說明
        self.assertIn("多雨", data["places"]["台北"]["plain"]["week"]["headline"])

    def test_wording_matches_the_sky_labels_on_the_same_page(self):
        # 表格寫「晴偶陣雨」的日子(降雨機率 20–40%),白話不能說成「可能下雨」
        for fc, day in zip(self.forecast, self.days):
            if fc.pop >= 0.7:
                self.assertTrue(day.weather.startswith("會下雨"), day.weather)
            elif fc.pop >= 0.4:
                self.assertTrue(day.weather.startswith("可能下雨"), day.weather)
            elif fc.pop >= 0.2:
                self.assertTrue(day.weather.startswith("大致不會下雨,但可能有短暫陣雨"), day.weather)

    def test_every_day_has_advice_and_a_reason_that_fits_the_weather(self):
        for fc, day in zip(self.forecast, self.days):
            self.assertTrue(day.advice, day.day)
            if fc.pop < 0.4:  # 不太會下雨的日子,原因不能以「會下雨」開頭
                self.assertFalse(day.why.startswith(("會下雨", "有機會下雨")), day.why)

    def test_technical_names_get_plain_words(self):
        said = self.plain.system_words("高空槽接近 → 鋒面通過、東北季風增強")
        self.assertEqual(said, "高空有低壓帶靠近,天氣轉不穩定,接著冷暖空氣的交界通過,有雨、之後轉涼;東北風增強,變涼、迎風面有雨")
        self.assertEqual(self.plain.system_words("沒見過的名稱"), "沒見過的名稱")
        self.assertEqual([self.plain.rain_words(mm) for mm in (0.2, 3, 10, 20, 60)], ["幾乎沒有雨", "地面會濕的小雨", "需要撐傘的雨", "雨勢明顯", "大雨"])
        self.assertEqual([self.plain.wind_words(v) for v in (5, 20, 40, 60)], ["微風", "有風", "風偏大", "強風"])

    def test_works_without_upper_air_or_periods(self):
        days = self.plain.plain_days(self.forecast)
        self.assertEqual(len(days), 7)
        self.assertTrue(all(d.why == "" for d in days))
        self.assertTrue(self.plain.overview(self.forecast, None))

    def test_dry_sunny_day_advice(self):
        fc = self.forecast[1]
        clear = analysis.DayForecast(**{**fc.__dict__, "pop": 0.02, "cloud": analysis.Spread(10, 20, 30)})
        self.assertEqual(self.plain._advice(clear, None, None)[0], "不用帶傘")
        self.assertIn("適合戶外活動和曬衣服", self.plain._advice(clear, None, None))
        self.assertIn("天氣晴朗", self.plain._weather(clear, None, None))

    def test_shown_in_report_page_and_json(self):
        from weekcast import site

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main(["--from-file", FIXTURE])
        self.assertIn("白話總結", out.getvalue())
        self.assertIn("名詞對照", out.getvalue())
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            page = (Path(tmp) / "index.html").read_text(encoding="utf-8")
            data = json.loads((Path(tmp) / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(page.count('class="pd"'), 7)
        # 白話總結是每個地點的最後一個分頁
        self.assertEqual(site.TABS[-1], ("plain", "白話總結"))
        self.assertLess(page.index('data-view="verify"'), page.index('data-view="plain"'))
        self.assertIn("怎麼準備:", page)
        self.assertEqual(len(data["places"]["台北"]["plain"]["days"]), 7)


class ReadabilityTest(unittest.TestCase):
    """給一般讀者的版面:白話在前、手機看得到全部、日期有今天明天、資料多舊看得出來。"""

    @classmethod
    def setUpClass(cls):
        from weekcast import site

        cls.site = site
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            cls.page = (Path(tmp) / "index.html").read_text(encoding="utf-8")
        cls.place = cls.page[cls.page.index('<article class="place"'):]

    def test_plain_summary_comes_before_the_professional_one(self):
        self.assertLess(self.place.index('class="ribbon"'), self.place.index('class="tabs"'))
        summary_tab = self.place[self.place.index('data-view="summary"'):self.place.index('data-view="daily"')]
        self.assertIn('class="week"', summary_tab)  # 白話總結收在摘要分頁最上方,不擋住其他分頁
        self.assertIn("這一週分成", summary_tab)
        self.assertLess(summary_tab.index('class="week"'), summary_tab.index("這一週分成"))

    def test_technical_stage_names_carry_a_plain_gloss(self):
        self.assertEqual(self.place.count('<small class="say">'), 3)
        self.assertIn("高壓籠罩,天氣穩定、偏暖", self.place)

    def test_numbers_are_explained(self):
        self.assertIn("這些數字怎麼看", self.place)
        for term, _ in self.site.plain.HOW_TO_READ:
            self.assertIn(f"<dt>{term}</dt>", self.place)

    def test_days_are_tagged_for_today_and_tomorrow_labels(self):
        self.assertEqual(self.place.count('class="d d'), 7)
        self.assertEqual(self.place.count('data-day="2026-11-12"'), 2)  # 時間軸與白話總結
        self.assertIn("markDays()", self.page)
        self.assertIn("'今天'", self.page)

    def test_stale_page_offers_to_recompute_in_the_browser(self):
        self.assertIn("b.id='renew'", self.page)
        self.assertIn("async function renew()", self.page)
        self.assertIn("s.innerHTML=keep", self.page)  # 重算失敗要把原本的內容放回去
        self.assertIn("立即重算", self.page)

    def test_page_reports_how_old_the_data_is(self):
        self.assertIn("沒有更新,內容可能過時", self.page)
        self.assertIn("小時前", self.page)

    def test_phone_layout_rules_exist(self):
        css = self.page[self.page.index("@media (max-width:760px)"):]
        self.assertIn(".tabs{position:static;flex-wrap:wrap", css)  # 七個分頁都看得到
        self.assertIn(".ribbon{grid-template-columns:minmax(0,1fr)", css)  # 時間軸每天一列,而且不會被長字撐到外框外面
        self.assertIn(".d::before{content:\"\";order:1;flex:0 0 100%", css)  # 日期、天氣、氣溫一行,機率與信心度下一行

    def test_radar_pin_is_not_stretched_by_chart_styles(self):
        self.assertIn("#map svg{display:inline;min-width:0;width:auto}", self.page)
        self.assertIn("ResizeObserver", self.page)
        self.assertIn('class="sub legend"', self.page)

    def test_about_page_counts_the_tabs_correctly(self):
        self.assertIn("下面有七個分頁", self.page)
        self.assertEqual(len(self.site.TABS), 7)


class ScheduleGuardTest(unittest.TestCase):
    """排程每小時檢查一次,資料還新就不重算。"""

    def run_site(self, age_hours, *extra):
        from weekcast import site

        with tempfile.TemporaryDirectory() as tmp:
            previous = Path(tmp) / "previous.json"
            at = datetime.now(timezone.utc) - timedelta(hours=age_hours)
            previous.write_text(json.dumps({"generated": at.isoformat(), "places": {}}), encoding="utf-8")
            out = Path(tmp) / "site"
            with contextlib.redirect_stdout(io.StringIO()) as said:
                code = site.main(["台北", "--out", str(out), "--from-file", FIXTURE, "--previous", str(previous), *extra])
            return code, (out / "index.html").exists(), said.getvalue()

    def test_fresh_data_is_left_alone(self):
        code, built, said = self.run_site(2, "--only-if-older-than", "5")
        self.assertEqual((code, built), (0, False))
        self.assertIn("這次不重算", said)

    def test_old_data_is_rebuilt(self):
        self.assertEqual(self.run_site(6, "--only-if-older-than", "5")[:2], (0, True))

    def test_without_the_option_it_always_builds(self):
        self.assertEqual(self.run_site(0.1)[:2], (0, True))

    def test_unreadable_previous_file_means_build(self):
        from weekcast import site

        self.assertIsNone(site.previous_age_hours(Path("/nonexistent.json"), datetime.now(timezone.utc)))
        self.assertIsNone(site.previous_age_hours(None, datetime.now(timezone.utc)))

    def test_workflow_checks_hourly_and_skips_deploy_when_nothing_was_built(self):
        text = (Path(__file__).parent.parent / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
        self.assertIn('cron: "23 * * * *"', text)
        self.assertIn("--only-if-older-than 3", text)
        self.assertIn("if: needs.build.outputs.built == 'true'", text)


class TownSearchTest(unittest.TestCase):
    """內建的臺灣鄉鎮市區清單:搜尋不依賴外部服務,結果一定是中文。"""

    def test_all_townships_are_listed_once_within_taiwan(self):
        from weekcast.towns import TOWNS

        self.assertEqual(len(TOWNS), 368)
        self.assertEqual(len({(county, town) for county, town, _, _ in TOWNS}), 368)
        for county, town, lat, lon in TOWNS:
            self.assertTrue(21.8 < lat < 26.5 and 118.1 < lon < 122.1, (county, town))
            self.assertNotIn("臺", county + town)
            self.assertIn(town[-1], "鄉鎮市區")

    def test_names_can_be_typed_several_ways(self):
        first = lambda q: client.find_towns(q)[0][0]
        for q in ("東港", "東港鎮", "屏東縣東港鎮", "屏東東港", " 東港 "):
            self.assertEqual(first(q), "屏東縣東港鎮", q)
        self.assertEqual(first("臺東市"), "台東縣台東市")  # 臺與台視為相同
        self.assertEqual(client.find_towns("沒有這個地方"), [])
        self.assertEqual(client.find_towns(""), [])

    def test_same_named_townships_are_all_offered(self):
        names = [t[0] for t in client.find_towns("信義")]
        self.assertEqual(sorted(names), ["南投縣信義鄉", "台北市信義區", "基隆市信義區"])

    def test_coordinates_are_near_the_real_town(self):
        _, lat, lon = client.find_towns("恆春")[0]
        self.assertAlmostEqual(lat, 22.0, delta=0.1)
        self.assertAlmostEqual(lon, 120.75, delta=0.1)

    def test_command_line_lookup_uses_the_list_without_network(self):
        place = client.geocode("恆春")
        self.assertEqual((place.name, place.country), ("屏東縣恆春鎮", "台灣"))
        with self.assertRaises(client.FetchError) as caught:
            client.geocode("信義區")
        self.assertIn("請連縣市一起輸入", str(caught.exception))
        self.assertEqual(client.geocode("台北市信義區").name, "台北市信義區")
        self.assertEqual(client.geocode("枋寮").latitude, 22.37)  # 原本內建的地點不受影響

    def test_page_carries_the_list_and_chinese_error_messages(self):
        from weekcast import site

        page = site.build_page([("台北", "", 25.0, 121.5)], datetime(2026, 1, 1, tzinfo=timezone.utc), [])
        self.assertIn('["屏東縣","東港鎮",22.461,120.474]', page)
        self.assertNotIn("__TOWNS__", page)
        self.assertIn("function localHits", page)
        self.assertIn("氣象資料來源暫時忙線", page)
        self.assertIn("isComposing", page)  # 注音選字中不觸發搜尋

    def test_engine_archive_includes_the_town_list(self):
        import zipfile
        from weekcast import site

        with tempfile.TemporaryDirectory() as tmp:
            site.write_engine(Path(tmp) / "w.zip")
            self.assertIn("weekcast/towns.py", zipfile.ZipFile(Path(tmp) / "w.zip").namelist())


class WeatherIconTest(unittest.TestCase):
    """像電視氣象的天氣圖示:太陽、雲、雨滴。"""

    @classmethod
    def setUpClass(cls):
        from weekcast import site

        cls.site = site
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            cls.page = (Path(tmp) / "index.html").read_text(encoding="utf-8")

    def test_every_sky_wording_has_an_icon(self):
        # analysis.describe_sky 會產生的所有用語
        cloudy, clear = analysis.Spread(90, 90, 90), analysis.Spread(10, 10, 10)
        rain = lambda mm: analysis.Spread(mm, mm, mm)
        produced = {
            analysis.describe_sky(pop, rain(mm), cloud, form, rain(mm * 0.7))
            for pop in (0.05, 0.25, 0.5, 0.9)
            for mm in (0, 12, 60)
            for cloud in (clear, analysis.Spread(40, 40, 40), analysis.Spread(70, 70, 70), cloudy, None)
            for form in (precip.RAIN, precip.MIXED, precip.SNOW)
        }
        self.assertEqual(produced, set(self.site.ICON_FOR))  # 沒有漏畫的用語,也沒有用不到的圖示
        for sky in produced:
            self.assertIn(sky, self.site.ICON_FOR, sky)
            self.assertIn(self.site.ICON_FOR[sky], self.site.ICON_SHAPES)

    def test_sun_only_on_days_without_overcast_and_drops_only_with_rain(self):
        shape = lambda sky: self.site.ICON_SHAPES[self.site.ICON_FOR[sky]]
        for sky in ("晴", "晴時多雲", "晴偶陣雨"):
            self.assertIn("var(--sun)", shape(sky), sky)
        for sky in ("多雲", "陰", "有雨", "大雨"):
            self.assertNotIn("var(--sun)", shape(sky), sky)
        for sky in ("晴", "晴時多雲", "多雲", "陰"):
            self.assertNotIn("var(--rain)", shape(sky), sky)
        drops = lambda sky: shape(sky).count("<line") - (8 if "var(--sun)" in shape(sky) else 0)
        self.assertLess(drops("可能有雨"), drops("有雨"))
        self.assertLess(drops("有雨"), drops("大雨"))  # 雨越大,雨滴越多

    def test_icons_are_decorative_and_text_stays(self):
        self.assertEqual(self.site._icon("怪天氣"), "")
        icon = self.site._icon("有雨")
        self.assertIn('aria-hidden="true"', icon)
        self.assertIn(icon + "有雨</span>", self.page)  # 圖示後面仍有文字

    def test_icons_appear_where_the_weather_is_named(self):
        place = self.page[self.page.index('<article class="place"'):self.page.index('<section class="page" data-page="radar"')]
        ribbon = place[place.index('class="ribbon"'):place.index('class="key"')]
        self.assertEqual(ribbon.count('class="ico"'), 7)  # 時間軸每天一個
        grid = place[place.index('class="grid"'):]
        grid = grid[:grid.index("</table>")]
        # 時段預報:有天氣用語的格子都有圖示(最後一個時段若只有氣溫、沒有雨量資料,就沒有用語)
        self.assertEqual(grid.count('class="ico"'), grid.count("</b><span>"))
        self.assertGreaterEqual(grid.count('class="ico"'), 27)
        self.assertEqual(place.count('<div class="pd"'), 7)
        self.assertIn('<h3 data-rel><svg class="ico"', place)  # 白話總結每天一個
        overview = self.page[self.page.index('<section class="page on" data-page="overview"'):self.page.index('<section class="page" data-page="place"')]
        self.assertEqual(overview.count('class="ico"'), 7)

    def test_sprite_is_defined_once_and_colours_follow_the_theme(self):
        self.assertEqual(self.page.count('<svg class="sprite"'), 1)
        for name in self.site.ICON_SHAPES:
            self.assertEqual(self.page.count(f'<symbol id="i-{name}"'), 1)
        self.assertEqual(self.page.count("--sun:"), 2)  # 淺色與深色各一組
        self.assertIn("svg.ico{display:inline-block;min-width:0", self.page)  # 不被圖表的 svg 規則拉寬

    def test_about_page_explains_the_icons(self):
        about = self.page[self.page.index('<section class="page" data-page="about"'):]
        self.assertIn("<h2>天氣圖示</h2>", about)
        self.assertEqual(about[about.index('class="icons"'):about.index("<h2>名詞解釋</h2>")].count('class="ico"'), 12)


class WorldPlacesTest(unittest.TestCase):
    """國外地點:內建世界主要城市,預報邏輯在臺灣以外也要站得住。"""

    def test_city_list_is_sane(self):
        from weekcast.cities import CITIES

        self.assertGreaterEqual(len(CITIES), 180)
        self.assertEqual(len({c[0] for c in CITIES}), len(CITIES))
        for chinese, english, country, lat, lon in CITIES:
            self.assertTrue(-90 <= lat <= 90 and -180 <= lon <= 180, chinese)
            self.assertTrue(chinese and english and country, chinese)
        where = {c[0]: (c[3], c[4]) for c in CITIES}
        for name, (lat, lon) in {"東京": (35.7, 139.7), "紐約": (40.7, -74.0), "倫敦": (51.5, -0.1), "雪梨": (-33.9, 151.2), "開普敦": (-33.9, 18.4)}.items():
            self.assertAlmostEqual(where[name][0], lat, delta=0.2, msg=name)
            self.assertAlmostEqual(where[name][1], lon, delta=0.2, msg=name)

    def test_cities_are_found_by_chinese_or_english_name(self):
        first = lambda q: client.find_cities(q)[0][0]
        self.assertEqual(first("東京"), "東京(日本)")
        self.assertEqual(first("tokyo"), "東京(日本)")
        self.assertEqual(first("New York"), "紐約(美國)")
        self.assertEqual([c[0] for c in client.find_cities("聖地牙哥")], ["聖地牙哥(美國)", "聖地牙哥(智利)"])
        self.assertGreaterEqual(len(client.find_cities("日本")), 5)  # 打國名列出該國的城市
        self.assertEqual(client.find_cities("東")[0][0], "東京(日本)")  # 開頭相符就列出
        self.assertEqual(client.find_cities("敦"), [])  # 只有一個字時不比對「包含」,以免洗版
        self.assertEqual(client.find_cities(""), [])

    def test_command_line_lookup_prefers_taiwan_then_world_cities(self):
        self.assertEqual(client.geocode("Paris").name, "巴黎")
        self.assertEqual(client.geocode("東京").country, "日本")
        self.assertEqual(client.geocode("東港").country, "台灣")

    def test_page_carries_the_city_list(self):
        from weekcast import site

        page = site.build_page([("台北", "", 25.0, 121.5)], datetime(2026, 1, 1, tzinfo=timezone.utc), [])
        self.assertIn('["東京","Tokyo","日本",', page)
        self.assertNotIn("__CITIES__", page)
        self.assertIn("geocoding-api.open-meteo.com", page)

    def test_no_trough_overhead_does_not_break_the_passage_check(self):
        # 紐約實際遇到:前一天是「槽前」但剖面上找不到槽線(trough 是 None)
        row = lambda day, regime, trough: upper.UpperDay(day=day, regime=regime, trough=trough)
        self.assertIsNone(upper.trough_passage([row("d1", "槽前", None), row("d2", "槽後", 20.0)]))
        self.assertIsNone(upper.trough_passage([row("d1", "平直", None), row("d2", "脊線上", None)]))

    def test_tropical_wording_is_not_used_at_high_latitudes(self):
        from weekcast import briefing, plain

        text = Path(briefing.__file__).read_text(encoding="utf-8")
        self.assertIn('"低壓或熱帶系統接近" if abs(latitude) < 35 else "低壓接近"', text)
        self.assertIn("低壓接近", plain.SYSTEMS)


class HeroBannerTest(unittest.TestCase):
    """地點頁最上方的天氣景象橫幅(動畫用開源的 Anime.js)。"""

    @classmethod
    def setUpClass(cls):
        from weekcast import site

        cls.site = site
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            cls.page = (Path(tmp) / "index.html").read_text(encoding="utf-8")

    def test_banner_carries_each_day_for_the_browser_to_draw(self):
        import html as html_module
        import re

        raw = re.search(r'<div class="hero" data-days="([^"]*)" data-region="北部" data-tz="Asia/Taipei">', self.page).group(1)  # 台北在北部
        days = json.loads(html_module.unescape(raw))
        self.assertEqual(len(days), 7)
        self.assertEqual(set(days[0]), {"day", "sky", "hi", "lo", "pop", "wind", "cloud"})
        self.assertEqual(days[0]["day"], "2026-11-12")
        self.assertTrue(all(0 <= d["pop"] <= 100 for d in days))

    def test_every_sky_wording_has_a_scene(self):
        scene = self.site.HERO_JS[self.site.HERO_JS.index("const SCENE="):self.site.HERO_JS.index("};")]
        for sky in self.site.ICON_FOR:
            self.assertIn(f"'{sky}':", scene, sky)

    def test_banner_comes_first_and_degrades_gracefully(self):
        place = self.page[self.page.index('<article class="place"'):]
        self.assertLess(place.index('class="hero"'), place.index('class="week"'))
        self.assertIn("prefers-reduced-motion", self.page)  # 讀者關閉動態效果時不動
        self.assertIn("if(calm||!window.anime)return", self.page)  # 函式庫沒載入時仍顯示靜止畫面
        self.assertEqual(self.page.count(self.site.ANIME_URL), 1)
        self.assertIn("animejs/3.2.2", self.site.ANIME_URL)  # 固定版本

    def test_looked_up_places_get_a_banner_too(self):
        self.assertIn("if(window.heroPaint)heroPaint()", self.page)


class EffectsTest(unittest.TestCase):
    """全站的動態效果:輕量、可關閉,不改變內容。"""

    @classmethod
    def setUpClass(cls):
        from weekcast import site

        cls.site = site
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            cls.page = (Path(tmp) / "index.html").read_text(encoding="utf-8")

    def test_no_extra_libraries(self):
        import re

        scripts = re.findall(r'<script src="([^"]+)"', self.page)
        self.assertEqual(sorted(scripts), sorted([self.site.ANIME_URL, "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"]))

    def test_page_stays_small(self):
        import gzip

        # 一個地點、壓縮後;含四區台灣風景、時區/雷達/更新提示與中英日三語詞庫
        self.assertLess(len(gzip.compress(self.page.encode("utf-8"))), 74_000)
        self.assertLess(len(self.site.FX_JS.encode("utf-8")), 4_000)

    def test_code_comments_are_not_sent_to_readers(self):
        code = " // 整行註解\nlet a='https://x.y/z'; // 行尾的留著\n/* 一行 */\n.a{b:url(//x.y)} /* 留著 */\n"
        self.assertEqual(self.site._lean(code), "let a='https://x.y/z'; // 行尾的留著\n.a{b:url(//x.y)} /* 留著 */\n")
        self.assertNotRegex(self.page, r"(?m)^\s*(?://|/\*)")

    @unittest.skipUnless(shutil.which("node"), "需要 Node.js 才能檢查網頁上的程式")
    def test_scripts_on_the_page_have_no_syntax_errors(self):
        scripts = re.findall(r"<script(?: type=\"(module)\")?>(.*?)</script>", self.page, re.S)
        self.assertEqual([kind for kind, _ in scripts], ["", "", "", "module"])
        with tempfile.TemporaryDirectory() as tmp:
            for i, (kind, code) in enumerate(scripts):
                path = Path(tmp) / f"{i}.{'mjs' if kind else 'js'}"
                path.write_text(code, encoding="utf-8")
                done = subprocess.run([shutil.which("node"), "--check", str(path)], capture_output=True, text=True, timeout=60)
                self.assertEqual(done.returncode, 0, done.stderr[-800:])

    def test_everything_respects_reduced_motion(self):
        self.assertIn("if(calm||!window.anime||!('IntersectionObserver' in window))return", self.site.FX_JS)
        css = self.page[self.page.index("<style>"):self.page.index("</style>")]
        motion = css[css.index("@media (prefers-reduced-motion:no-preference){"):]
        for name in ("@keyframes spin", "@keyframes fall", "@keyframes bob", "@keyframes fadein"):
            self.assertIn(name, motion)  # 所有持續播放的動畫都只在讀者允許動態效果時才有

    def test_icon_parts_are_grouped_for_animation(self):
        shapes = self.site.ICON_SHAPES
        self.assertIn('<g class="rays">', shapes["sun"])
        self.assertIn('<g class="cloud">', shapes["cloud"])
        self.assertIn('<g class="rain"', shapes["rain"])
        # 雲的位置寫在 path 的 transform 屬性上,動畫只動外層 <g>,不會把位置蓋掉
        self.assertIn('<g class="cloud"><path style=', shapes["cloud"])

    def test_entrance_animation_returns_styling_to_css(self):
        fx = self.site.FX_JS
        self.assertIn("e.style.opacity='';e.style.transform=''", fx)  # 已過的日子仍維持半透明
        self.assertIn("opacity:[0,base]", fx)

    def test_overview_has_a_banner_for_the_first_place(self):
        overview = self.page[self.page.index('<section class="page on" data-page="overview"'):self.page.index('<section class="page" data-page="place"')]
        self.assertEqual(overview.count('<div class="hero"'), 1)
        self.assertIn('data-name="台北"', overview)
        self.assertLess(overview.index('class="hero"'), overview.index('class="glance"'))

    def test_bars_are_watched_through_their_visible_box(self):
        # 長條先縮成 0 寬再長出來;縮成 0 的元素瀏覽器永遠不會回報「進入畫面」,要改看外面那一格
        self.assertIn("const spot=el=>el.matches('i')?el.parentElement:el", self.site.FX_JS)
        self.assertIn("w.observe(at)", self.site.FX_JS)

    def test_looked_up_places_get_effects_too(self):
        self.assertIn("if(window.fxRun)fxRun()", self.page)


class OverviewTest(unittest.TestCase):
    """總覽頁:先一覽表,再原因與注意事項;長篇文字放在各地點頁。"""

    @classmethod
    def setUpClass(cls):
        from weekcast import site

        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            page = (Path(tmp) / "index.html").read_text(encoding="utf-8")
        cls.overview = page[page.index('<section class="page on" data-page="overview"'):page.index('<section class="page" data-page="place"')]

    def test_table_comes_first_then_reasons(self):
        o = self.overview
        order = [o.index(x) for x in ('<table class="glance"', "注意事項與劇烈天氣", "為什麼:天氣系統怎麼演變", 'class="why"', "各地的文字說明")]
        self.assertEqual(order, sorted(order))
        self.assertNotIn('class="wkd"', o)  # 不再把五個地點的整週文字攤在總覽頁
        self.assertNotIn('class="week"', o)

    def test_one_row_per_place_and_one_column_per_day(self):
        table = self.overview[self.overview.index('<table class="glance"'):self.overview.index("</table>")]
        self.assertEqual(table.count('<tr data-place="台北" data-tz="Asia/Taipei"><th><a href='), 1)  # 一個地點一列,標上地名讓讀者自選要比較的地點
        self.assertEqual(table.count('<th data-day='), 7)
        self.assertEqual(table.count('<td data-day='), 7)
        self.assertEqual(table.count('class="ico"'), 7)
        self.assertIn('<a href="#/place/0/summary">台北</a>', table)
        self.assertIn('<span class="tt"><b>', table)
        self.assertIn('<span class="pb" aria-hidden="true"><i style="width:', table)

    def test_reasons_use_plain_words_next_to_the_system_names(self):
        why = self.overview[self.overview.index('class="why"'):]
        self.assertIn('href="#/place/0/synoptic">台北</a>', why)
        self.assertIn("<small>高壓籠罩,天氣穩定、偏暖</small>", why)

    def test_overview_banner_is_slim(self):
        self.assertIn("data-slim", self.overview)


class CompareTest(unittest.TestCase):
    """總覽可以自選要比較的地點:預設地點直接在畫面上切換,加入的地點在瀏覽器裡算好再一起比。"""

    @classmethod
    def setUpClass(cls):
        import copy
        from weekcast import site

        cls.site = site
        bundle = client.load_raw(FIXTURE)
        raw, upper_raw = client.split_bundle(bundle)
        _, taipei = site.build_place("台北", raw, upper_raw, 7, bundle.get("periods"))
        taipei.pop("runs")
        # 另外兩個地點用同一份資料改位置:花蓮(東部)整週乾燥、沒有危害;枋寮(南部)和台北一樣
        hualien = copy.deepcopy(taipei)
        hualien["location"].update(latitude=23.98, longitude=121.6)
        hualien["briefing"]["hazards"] = []
        for d in hualien["days"]:
            d["pop"] = 0.05
        fangliao = copy.deepcopy(taipei)
        fangliao["location"].update(latitude=22.37, longitude=120.59)
        cls.names = ["台北", "花蓮", "枋寮"]
        cls.payloads = {"台北": taipei, "花蓮": hualien, "枋寮": fangliao}
        cls.html = site._overview(cls.names, cls.payloads)
        cls.data = cls.read_data(cls.html)
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            cls.page = (Path(tmp) / "index.html").read_text(encoding="utf-8")

    @staticmethod
    def read_data(html):
        start = html.index('<script type="application/json" id="ovdata">') + len('<script type="application/json" id="ovdata">')
        return json.loads(html[start:html.index("</script>", start)])

    def test_every_combination_of_presets_has_its_conclusion(self):
        ledes = self.data["ledes"]
        self.assertEqual(self.data["names"], self.names)
        self.assertEqual(len(ledes), 2 ** 3 - 1)  # 只切換預設地點時不必在瀏覽器裡跑分析程式
        # 只選一個地點時用那個地點自己的結論(「各地都有雨」不通順)
        self.assertEqual(ledes["花蓮"], self.payloads["花蓮"]["briefing"]["lede"])
        # 全部地點的結論就是頁面上原本那一句;拿掉乾燥的花蓮,兩地都有雨的日子才是「各地都有雨」
        self.assertIn(f'<p class="lede" id="ovlede">{self.site.esc(ledes["台北|花蓮|枋寮"])}</p>', self.html)
        self.assertNotIn("各地都有雨", ledes["台北|花蓮|枋寮"])
        self.assertIn("東部大致穩定", ledes["台北|花蓮|枋寮"])
        self.assertIn("11/14(六)–11/16(一)、11/18(三) 各地都有雨", ledes["台北|枋寮"])

    def test_each_part_is_tagged_with_its_place(self):
        # 一覽表一列、「為什麼」一段、文字說明一條,都標上地名,瀏覽器才能只顯示勾選的地點
        self.assertEqual(self.html.count('data-place="花蓮"'), 3)
        # 注意事項一列可能涉及好幾個地點,記下全部,取消勾選其中一個時改寫「地點」欄
        places = self.site.esc(json.dumps(["台北", "枋寮"], ensure_ascii=False))
        self.assertIn(f'<tr data-places="{places}"><th>降溫</th><td>11/18(三)</td><td class="where">台北、枋寮</td></tr>', self.html)
        self.assertIn('<p class="sub nohaz" hidden>', self.html)  # 有危害時「沒有危害」那句先藏著
        dry = self.site._overview(["花蓮"], self.payloads)
        self.assertIn('<div class="scroll hazards" hidden>', dry)
        self.assertIn('<p class="sub nohaz">', dry)

    def test_banner_of_every_preset_is_ready(self):
        heroes = self.data["heroes"]
        self.assertEqual(list(heroes), self.names)
        self.assertEqual(heroes["花蓮"]["rows"], self.site._hero_rows(self.payloads["花蓮"]["days"]))
        self.assertEqual((heroes["枋寮"]["low"], heroes["枋寮"]["south"]), (False, False))
        self.assertIn('data-name="台北"', self.html)  # 預設先畫第一個地點

    def test_many_presets_leave_combinations_to_the_browser(self):
        many = {f"地點{i}": self.payloads["台北"] for i in range(self.site.MAX_PRECOMPUTED + 1)}
        data = self.read_data(self.site._overview(list(many), many))
        self.assertEqual(data["ledes"], {})  # 組合太多(2^8 − 1)就不預先算,交給瀏覽器裡的 Python
        self.assertEqual(len(data["heroes"]), len(many))

    def test_place_names_cannot_end_the_data_block(self):
        odd = {"甲</script><b>": self.payloads["台北"]}
        html = self.site._overview(list(odd), odd)
        self.assertEqual(html.count("</script>"), 1)
        self.assertEqual(self.read_data(html)["names"], list(odd))

    def test_picker_is_on_the_page_and_remembered(self):
        o = self.page[self.page.index('<section class="page on" data-page="overview"'):self.page.index('<section class="page" data-page="place"')]
        self.assertLess(o.index('id="pickchips"'), o.index('<table class="glance"'))  # 選單在一覽表上面
        self.assertIn('id="addcmp"', o)
        self.assertIn('id="ovdata"', o)
        self.assertIn(".pick{display:none;", self.page)  # 沒有 JavaScript 時不顯示用不了的選單
        self.assertIn(".js .pick{display:flex;", self.page)
        js = self.site.JS
        self.assertIn("localStorage.getItem('compare')", js)  # 記在讀者的瀏覽器裡
        self.assertIn("至少要選一個地點。", js)
        self.assertIn("fetch('data.json',{cache:'no-store'})", js)  # 預設地點的資料
        self.assertIn("sessionStorage.setItem('wk:'+k", js)  # 加入的地點 3 小時內不重算
        self.assertIn("p.runPython('from weekcast.browser import forecast, bundle, overview')", js)
        self.assertIn("searchBox(form,box,", js)  # 兩個搜尋欄共用同一套找地點的方式
        self.assertIn("searchBox(addf,addq,", js)
        self.assertIn("missed.push(p.name)", js)  # 某個地點抓不到時先比較其他地點
        self.assertIn("b.textContent='再試一次'", js)  # 並且可以再試一次
        self.assertIn("const ovKey=sig=>'ov:'+built+':'+sig", js)  # 畫好的比較表跟著這一版的資料記住,重新整理不必重算
        self.assertIn("const sig=JSON.stringify([pre,cus,cus.map(p=>index[p.name])])", js)  # 分頁位置變了就重畫,連結才不會指錯


class TaiwanScenery(unittest.TestCase):
    """橫幅與頁面底部的台灣風景:依地點在台灣的哪一區來畫,國外用原本的山丘。"""

    @classmethod
    def setUpClass(cls):
        from weekcast import site

        cls.site = site
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            cls.page = (Path(tmp) / "index.html").read_text(encoding="utf-8")

    def test_banner_knows_the_region(self):
        self.assertIn('data-region="北部"', self.page)
        self.assertIn('data-region="南部"', self.site._hero([], region="南部"))
        self.assertNotIn("data-region", self.site._hero([]))  # 國外不畫台灣風景
        self.assertEqual(self.site._region_of({"location": {"latitude": 22.37, "longitude": 120.59}}), "南部")  # 枋寮
        self.assertEqual(self.site._region_of({"location": {"latitude": 23.98, "longitude": 121.6}}), "東部")  # 花蓮
        self.assertIsNone(self.site._region_of({"location": {"latitude": 35.69, "longitude": 139.69}}))  # 東京
        self.assertIsNone(self.site._region_of({"location": {"latitude": 23.5, "longitude": 121.0, "elevation": 3259.0}}))  # 玉山:不畫海岸
        self.assertIsNone(self.site._region_of({"location": {}}))

    def test_each_region_has_its_own_scene(self):
        js = self.site.HERO_JS
        for region, scene in (("北部", "north()"), ("中部", "central()"), ("南部", "south()"), ("東部", "east()")):
            self.assertIn(f"if(region==='{region}')return {scene}", js)
        self.assertIn('class="hill far"', js)  # 其他地方仍是原本的山丘
        self.assertIn("g+=scape(box.dataset.land)+'</svg>'", js)
        # 下雪的日子不畫各區的風景(海岸、日月潭),改畫一般的山丘
        self.assertIn("box.dataset.land=form===1&&rain>=2?'':box.dataset.region||''", js)
        # 只切換預設地點時,換上那個地點的風景
        self.assertIn("if(d.region)h.dataset.region=d.region", self.site.JS)

    def test_page_bottom_scenery_is_light_and_optional(self):
        js = self.site.HERO_JS
        self.assertIn("land.id='land'", js)
        self.assertIn("off=localStorage.getItem('bgfx')==='off'", js)  # 背景動畫關掉時一起關
        self.assertIn("land.classList.toggle('go',k>.15&&!calm&&!thin)", js)  # 看得到才動;省流量與關閉動態時不動
        self.assertIn("addEventListener('scroll',()=>{if(!rising){rising=true;requestAnimationFrame(rise)}},{passive:true})", js)
        self.assertIn("#land{position:fixed;left:0;right:0;bottom:0;", self.page)
        self.assertIn("z-index:-2", self.page)  # 在天氣動畫的畫布後面,雨落在風景前面
        self.assertIn("@keyframes ls-train", self.page)
        self.assertNotIn("// ---- 台灣風景", self.page)  # 說明寫在原始碼的註解裡,不送到瀏覽器


class WeatherSceneTest(unittest.TestCase):
    """華麗版的天氣景象(three.js):只在裝置撐得住時、頁面載完之後才載入。"""

    @classmethod
    def setUpClass(cls):
        from weekcast import site

        cls.site = site
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            cls.page = (Path(tmp) / "index.html").read_text(encoding="utf-8")

    def test_three_is_pinned_and_loaded_lazily(self):
        self.assertIn("three@0.160.0", self.site.THREE_URL)
        self.assertNotIn(f'<script src="{self.site.THREE_URL}"', self.page)  # 不擋住頁面
        self.assertIn('<script type="module">', self.page)
        self.assertIn("import(THREE_URL)", self.page)
        self.assertIn("addEventListener('load',()=>idle(go))", self.page)

    def test_skipped_where_it_would_hurt(self):
        js = self.site.HERO3D_JS
        for guard in ("prefers-reduced-motion: reduce", "saveData", "2g$", "deviceMemory<2", "getContext('webgl"):
            self.assertIn(guard, js)
        self.assertIn("if(!calm&&!weak&&hasGL())", js)
        self.assertIn("Math.min(devicePixelRatio||1,1.25)", js)  # 整頁背景,解析度壓低一點省 GPU
        self.assertIn("Math.min(1600,", js)  # 雨絲數量依畫面面積調整,但有上限

    def test_background_uses_the_same_scenes_as_the_banner(self):
        # 天氣用語的畫法只有一份(橫幅的 SCENE),背景動畫直接拿來用,不會一邊下雪、一邊下雨
        self.assertIn("const SCENE=window.wxScene={", self.site.HERO_JS)
        self.assertIn("const SCENE=window.wxScene;", self.site.HERO3D_JS)
        self.assertLess(self.page.index("window.wxScene={"), self.page.index("const SCENE=window.wxScene;"))

    def test_svg_banner_stays_as_the_fallback(self):
        self.assertIn(".hero.see .sun,.hero.see .drift,.hero.see .rain{display:none}", self.page)  # 背景接手時才藏 SVG
        self.assertIn("if(window.hero3d)hero3d()", self.page)


class WeatherBackgroundTest(unittest.TestCase):
    """動畫擴大到整個背景:整頁只有一個畫布,固定在內容後面,讀者可以關掉。"""

    @classmethod
    def setUpClass(cls):
        from weekcast import site

        cls.site = site
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            cls.page = (Path(tmp) / "index.html").read_text(encoding="utf-8")

    def test_one_fixed_canvas_behind_the_content(self):
        js = self.site.HERO3D_JS
        self.assertIn("canvas.className='bg3d'", js)
        self.assertIn("document.body.prepend(canvas)", js)
        self.assertEqual(js.count("new T.WebGLRenderer("), 1)  # 只有一個 WebGL
        self.assertIn(".bg3d{position:fixed;inset:0;width:100%;height:100%;z-index:-1;pointer-events:none", self.page)

    def test_background_follows_the_place_on_screen(self):
        js = self.site.HERO3D_JS
        self.assertIn("const source=()=>document.querySelector('.page.on article.place.on .hero')", js)
        self.assertIn("if(!bg||k!==key)", js)  # 天氣一樣就不重建

    def test_reader_can_turn_it_off(self):
        self.assertIn('<button id="fxtoggle" type="button" hidden aria-pressed="true">背景動畫:開</button>', self.page)
        js = self.site.HERO3D_JS
        self.assertIn("localStorage.setItem('bgfx'", js)
        self.assertIn("if(!wanted()){if(bg){bg.stop();", js)
        self.assertIn("toggle.hidden=false", js)  # 只有真的會載入背景的裝置才顯示開關

    def test_lightning_is_muted_on_the_full_page(self):
        self.assertIn("flash.material.opacity=lit*.1", self.site.HERO3D_JS)


class ScrollEffectsTest(unittest.TestCase):
    """往下捲動的特效:元素捲進畫面才播;背景從高空降到地面。"""

    @classmethod
    def setUpClass(cls):
        from weekcast import site

        cls.site = site
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            cls.page = (Path(tmp) / "index.html").read_text(encoding="utf-8")

    def test_reveals_wait_until_scrolled_into_view(self):
        fx = self.site.FX_JS
        self.assertIn("new IntersectionObserver(", fx)
        self.assertIn("io.unobserve(e.target)", fx)  # 每個元素只播一次
        self.assertIn("el.dataset.op=getComputedStyle(el).opacity;prime(el)", fx)  # 先記下原本的透明度再藏
        self.assertIn("easeOutBounce", fx)  # 雨柱像雨滴落下彈起
        self.assertIn("@media print{[data-fxk]{opacity:1!important;transform:none!important}}", self.page)

    def test_background_descends_through_the_atmosphere(self):
        js = self.site.HERO3D_JS
        self.assertIn("(scrollY||0)/room", js)  # 捲動進度
        for layer in ("jetU", "fogU", "splashU", "beamU", "snowBed", "spiral"):
            self.assertIn(layer, js)
        self.assertIn("250 hPa 噴流", js)
        self.assertIn("'地面'", js)
        self.assertIn("alt.classList.remove('on'),2600", js)  # 高度標示幾秒後淡出,不壓著內文

    def test_typhoon_spiral_only_when_a_low_is_in_the_week(self):
        self.assertIn("const lowSys=d.low==='1'", self.site.HERO3D_JS)
        self.assertNotIn('data-low="1"', self.page)  # 樣本這一週沒有低壓或颱風
        self.assertIn('data-low="1"', self.site._hero([], low=True))
        self.assertIn('data-south="1"', self.site._hero([], south=True))  # 南半球螺旋方向相反


class SiteReliabilityTest(unittest.TestCase):
    """時區日期、延後載入雷達、不打斷讀者的更新提示。"""

    @classmethod
    def setUpClass(cls):
        from weekcast import client, site

        cls.site = site
        bundle = client.load_raw(FIXTURE)
        cls.raw, cls.upper_raw = client.split_bundle(bundle)
        cls.period_raw = bundle.get("periods")
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            cls.page = (Path(tmp) / "index.html").read_text(encoding="utf-8")

    def test_place_and_glance_carry_timezone(self):
        self.assertIn('<div class="pbody" data-tz="Asia/Taipei">', self.page)
        self.assertIn('<table class="glance" data-tz="Asia/Taipei">', self.page)
        self.assertIn("function dayIn(tz,shift)", self.site.JS)
        self.assertIn("window.dayIn?dayIn(zoneOf(box))", self.site.HERO_JS)

    def test_mixed_timezone_glance_omits_table_tz(self):
        import copy

        ny_raw = copy.deepcopy(self.raw)
        ny_raw["latitude"], ny_raw["longitude"], ny_raw["timezone"] = 40.71, -74.01, "America/New_York"
        _, tp = self.site.build_place("台北", self.raw, self.upper_raw, 7, self.period_raw)
        _, ny = self.site.build_place("紐約", ny_raw, self.upper_raw, 7, self.period_raw)
        body = self.site._overview_body(["台北", "紐約"], {"台北": tp, "紐約": ny})
        self.assertIn('<table class="glance">', body)  # 混了不同時區,表頭不綁單一時區
        self.assertIn('<tr data-place="台北" data-tz="Asia/Taipei">', body)
        self.assertIn('<tr data-place="紐約" data-tz="America/New_York">', body)

    def test_looking_up_a_listed_place_goes_to_its_tab(self):
        # 查「屏東縣枋寮鄉」要切到預設的「枋寮」,不是再加一個一樣的分頁
        self.assertIn("let i=known(name,lat,lon);if(i<0)", self.site.JS)
        self.assertIn("const at=known(name,lat,lon)", self.site.JS)

    def test_cached_places_are_dropped_after_an_update(self):
        # 瀏覽器存的結果帶著這次建置的編號,網站更新之後不會把新舊版的畫面混在一起
        self.assertIn("const k=built+':'+name", self.site.JS)
        self.assertIn("k!=='wk:scroll'&&!k.includes(built)", self.site.JS)

    def test_radar_loads_lazily_and_reduces_rainviewer_requests(self):
        js = self.site.RADAR_JS
        self.assertIn("if(shown())radarShow()", js)
        self.assertNotIn("load();setInterval(load,3e5)", js)
        self.assertIn("setInterval(()=>{if(shown())load()},3e5)", js)
        self.assertIn("/512/{z}/{x}/{y}/2/1_1.png", js)
        self.assertIn("f.time%1200===0", js)
        self.assertIn("pool.get(f.url)", js)

    def test_new_forecast_shows_toast_instead_of_forced_reload(self):
        self.assertIn('<div id="newer" role="status" hidden>', self.page)
        self.assertIn("offerNewer(d.generated)", self.site.JS)
        self.assertIn("if(document.hidden&&!busy()){reloadNow();return}", self.site.JS)
        self.assertIn("sessionStorage.setItem('wk:scroll'", self.site.JS)


class LayoutTest(unittest.TestCase):
    """版面與操作:各欄對齊、只用鍵盤也能操作。"""

    @classmethod
    def setUpClass(cls):
        from weekcast import site

        cls.site = site
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            cls.page = (Path(tmp) / "index.html").read_text(encoding="utf-8")

    def test_day_columns_share_the_same_rows(self):
        """時間軸每一欄都是六列,用語要兩行的日子才不會把那一欄的溫度條往下推。"""
        from html.parser import HTMLParser

        class Rows(HTMLParser):
            def __init__(self):
                super().__init__()
                self.stack, self.rows = [], []

            def handle_starttag(self, tag, attrs):
                if tag in ("meta", "link", "input", "img", "br"):
                    return
                if self.stack and self.stack[-1]:
                    self.rows[-1] += 1
                day = "d" in (dict(attrs).get("class") or "").split() and tag == "div"
                self.stack.append(day)
                if day:
                    self.rows.append(0)

            def handle_startendtag(self, tag, attrs):
                pass

            def handle_endtag(self, tag):
                self.stack.pop()

        parser = Rows()
        parser.feed(self.page[self.page.index('<div class="ribwrap">'):self.page.index('<details class="how nums">')])
        self.assertEqual(parser.rows, [6] * 7)
        self.assertIn("grid-template-rows:subgrid;grid-row:2/span 6", self.site.CSS)

    def test_wordy_tables_carry_their_column_names_on_phones(self):
        """文字多的表格在手機上一筆一塊、不顯示標題列,所以每一格都要帶著自己的欄名。"""
        tables = re.findall(r'<table class="([^"]*\bstack\b[^"]*)">(.*?)</table>', self.page, re.S)
        self.assertGreaterEqual(len(tables), 3)
        for _, table in tables:
            head = re.findall(r"<th>(.*?)</th>", table[:table.index("</thead>")])
            for row in re.findall(r"<tr>(.*?)</tr>", table[table.index("<tbody>"):], re.S):
                self.assertEqual(re.findall(r'<td><small class="lb">(.*?)</small>', row), head[1:])
        self.assertIn(".lb{display:none}", self.site.CSS)

    def test_tabs_and_wide_tables_work_with_the_keyboard(self):
        self.assertEqual(self.page.count('role="tabpanel"'), len(self.site.TABS))
        for piece in ("ArrowRight:(i+1)%n", "e.key==='Delete'&&b.querySelector('.x')", "s.tabIndex=0", "if(e.key==='Tab')reach()"):
            self.assertIn(piece, self.site.JS)

    def test_midnight_is_never_written_as_24(self):
        self.assertEqual(self.page.count("hourCycle:'h23'"), 2)
        self.assertNotIn("hour12", self.page)


class SnowTest(unittest.TestCase):
    """下雪的地點要寫雪、畫雪花:形態由模式的降雪量決定,不是用氣溫猜。"""

    DAYS = [f"2026-01-0{i}" for i in range(1, 8)]

    @classmethod
    def setUpClass(cls):
        from weekcast import plain, site

        cls.plain, cls.site = plain, site

    def forecast(self, tmax, mm, cm, members=10):
        """每天、每個成員都一樣的預報。cm 是 None 時,資料裡沒有降雪量。"""
        fill = lambda v: [[v] * 7 for _ in range(members)]
        system = simple_system(fill(tmax), fill(mm)) | ({"snowfall_sum": fill(cm)} if cm is not None else {})
        return analysis.daily_forecast(analysis.parse(make_raw(self.DAYS, {"ncep_gefs025": system, "ecmwf_ifs025_ensemble": system})))

    def test_snowfall_from_the_models_decides_the_wording(self):
        # 同樣 1 度、同樣 4 mm 的降水,差別只在模式說裡面有多少是雪(1 mm 的水 = 0.7 cm 的雪)
        for cm, form, sky, icon in ((2.8, "snow", "有雪", "snow"), (1.4, "mixed", "有雨或雪", "sleet"), (0.0, "rain", "有雨", "rain")):
            fc = self.forecast(1.0, 4.0, cm)[0]
            self.assertEqual((fc.form, fc.sky), (form, sky))
            self.assertEqual(self.site.ICON_FOR[fc.sky], icon)
        self.assertAlmostEqual(self.forecast(1.0, 4.0, 1.4)[0].snow_share, 0.5)

    def test_amount_of_snow_is_judged_in_centimetres(self):
        self.assertEqual([self.forecast(-5.0, cm / 0.7, cm)[0].sky for cm in (2.0, 6.0, 20.0)], ["有雪", "明顯降雪", "大雪"])
        self.assertEqual(self.forecast(-5.0, 20 / 0.7, 20.0)[0].pop_heavy_snow, 1.0)

    def test_without_snowfall_data_the_temperature_decides(self):
        self.assertEqual([self.forecast(t, 4.0, None)[0].sky for t in (-3.0, 1.5, 8.0)], ["有雪", "有雨或雪", "有雨"])

    def test_a_few_wet_members_do_not_set_the_type(self):
        # 100 個成員只有 5 個有降水、下的是雨;零下 10 度的地方不能因此寫「不會下雨」
        water, snow = {"A": [2.0] * 5 + [0.0] * 95}, {"A": [0.0] * 100}
        self.assertIsNone(precip.share(water, snow, 1.0))
        self.assertEqual(precip.classify(None, -10.0), precip.SNOW)
        self.assertEqual(precip.share({"A": [2.0] * 50 + [0.0] * 50}, snow, 1.0), 0.0)

    def test_periods_tell_rain_from_snow_too(self):
        from weekcast import periods

        times = [f"2026-01-01T{h:02d}:00" for h in range(0, 24, 3)] + ["2026-01-02T00:00"]
        hourly = {"time": times}
        for m in range(4):
            tag = f"_member{m:02d}_ncep_gefs025" if m else "_ncep_gefs025"
            hourly[f"precipitation{tag}"] = [0, 1, 1, 1, 1, 1, 1, 1, 1]
            hourly[f"snowfall{tag}"] = [0, 0, 0, 0.35, 0.35, 0.7, 0.7, 0.7, 0.7]  # 早上雨轉雪,下午起全是雪
            hourly[f"temperature_2m{tag}"] = [2, 2, 1, 1, 0, 0, -1, -1, -1]
            hourly[f"cloud_cover{tag}"] = [90] * 9
        rows = periods.period_forecast({"hourly": hourly}, 1)
        self.assertEqual([r.form for r in rows], ["rain", "mixed", "snow", "snow"])
        self.assertEqual([r.sky for r in rows][:3], ["有雨", "有雨或雪", "明顯降雪"])
        self.assertAlmostEqual(rows[2].snow.p50, 1.4)

    def three_hourly(self, temperature, snow_share, mm=1.0):
        return {"A": {"precipitation": [[mm] * len(temperature)], "temperature_2m": [list(temperature)],
                      "snowfall": [[s * mm * precip.CM_PER_MM for s in snow_share]]}}

    def shares(self, systems):
        return [round(cm / precip.CM_PER_MM, 2) for cm in systems["A"]["snowfall"][0]]

    def test_mountain_colder_than_the_model_ground_gets_snow(self):
        # 玉山:氣溫已換算到 3259 公尺,模式的格子卻還在暖的低處,零下 4 度仍說全是雨
        systems = self.three_hourly([-4.0, -1.0, 1.0, 3.0], [0, 0, 0, 0])
        precip.correct(systems, 3259.0)
        self.assertEqual(self.shares(systems), [1.0, 1.0, 0.6, 0.0])

    def test_mountain_correction_reaches_both_days_and_periods(self):
        from weekcast import periods

        times = [f"2026-01-01T{h:02d}:00" for h in range(0, 24, 3)] + ["2026-01-02T00:00"]
        hourly = {"time": times}
        for m in range(4):
            tag = f"_member{m:02d}_ncep_gefs025" if m else "_ncep_gefs025"
            hourly |= {f"precipitation{tag}": [1.0] * 9, f"snowfall{tag}": [0.0] * 9, f"temperature_2m{tag}": [-3.0] * 9, f"cloud_cover{tag}": [90] * 9}
        for elevation, form in ((3259.0, "snow"), (20.0, "rain")):  # 平地零下 3 度、模式說不是雪:真的凍雨
            raw = {"elevation": elevation, "hourly": hourly}
            daily = simple_system([[-1.0]] * 4, [[8.0]] * 4) | {"snowfall_sum": [[0.0]] * 4}
            ens = analysis.parse(make_raw(["2026-01-01"], {"ncep_gefs025": daily}))
            periods.refine_daily(ens, raw)
            self.assertEqual(analysis.daily_forecast(ens)[0].form, form)
            self.assertEqual({row.form for row in periods.period_forecast(raw, 1)}, {form})

    def test_snow_cut_off_at_freezing_is_restored(self):
        # 札幌、奧斯陸:高於 0 度的雪被資料來源歸零;0 度以下的照用模式
        systems = self.three_hourly([-2.0, 0.5, 1.5, 4.0], [0.9, 0, 0, 0])
        precip.correct(systems, 21.0)
        self.assertEqual(self.shares(systems), [0.9, 0.8, 0.4, 0.0])

    def test_trustworthy_snowfall_is_left_alone(self):
        # 平地、1 度時本來就有雪:模式的降雪量可用;平地零下的雨是真的凍雨
        for temperature, share in (([-1.0, 1.0, 1.4], [1.0, 0.5, 0.0]), ([-3.0, -1.0], [0.0, 0.0])):
            systems = self.three_hourly(temperature, share)
            precip.correct(systems, 120.0)
            self.assertEqual(self.shares(systems), share)
        missing = {"A": {"precipitation": [[1.0]], "temperature_2m": [[-5.0]]}}
        precip.correct(missing, 3000.0)  # 沒有降雪資料時不動
        self.assertNotIn("snowfall", missing["A"])

    def test_drizzle_far_below_freezing_counts_as_snow(self):
        # GEFS 在零下 8 度還會說 0.5 mm 的降水不是雪;零下 3 度可能是真的凍雨,照用模式
        systems = self.three_hourly([-8.0, -3.0], [0.0, 0.0], mm=0.5)
        precip.correct(systems, 100.0)
        self.assertEqual(self.shares(systems), [0.5, 0.0])  # 0.5 mm 的水全部是雪

    def test_too_little_snow_to_matter_is_said_in_centimetres(self):
        self.assertEqual(precip.say("沒有明顯降雨(不到 1 mm)", precip.SNOW), "沒有明顯降雪(不到 1 cm)")
        self.assertEqual(precip.say("沒有明顯降雨(不到 1 mm)", precip.MIXED), "沒有明顯降水(不到 1 mm)")

    def test_temperature_chart_always_shows_the_freezing_line(self):
        for tmax in (-1.0, 3.0, 5.0):  # simple_system 的低溫比高溫低 6 度,所以都跨過 0 度
            chart = self.site._box_chart(self.forecast(tmax, 0.0, 0.0))
            ticks = [int(t) for t in re.findall(r'text-anchor="end">(-?\d+)°<', chart)]
            self.assertIn(0, ticks)
            self.assertTrue(min(ticks) < tmax - 6 and max(ticks) > tmax)

    def test_plain_words_use_snow_and_centimetres(self):
        day = self.forecast(-5.0, 6.0, 4.2)[0]
        self.assertEqual(self.plain._weather(day, None, None), "會下雪(機率 100%),多半是會積起來的雪(約 4 公分);白天約 -5 度、清晨約 -11 度。")
        self.assertEqual(self.plain._advice(day, None, None), ["出門穿防滑的鞋子", "整天在冰點以下,注意保暖和路面結冰"])
        self.assertEqual(self.plain.week_summary([day]).headline, "未來一週幾乎天天都會下雪。")
        self.assertEqual(self.plain.system_words("鋒面通過 → 水氣偏多、有雪", precip.SNOW, cold=True), "冷暖空氣的交界通過,有雪、之後轉冷,接著空氣潮濕,容易下雪")

    def test_cold_dry_day_is_not_called_good_for_laundry(self):
        cold, mild = self.forecast(-15.0, 0.0, 0.0)[0], self.forecast(22.0, 0.0, 0.0)[0]
        for fc in (cold, mild):
            fc.cloud = analysis.Spread(10, 20, 30)
        self.assertNotIn("適合戶外活動和曬衣服", self.plain._advice(cold, None, None))
        self.assertIn("適合戶外活動和曬衣服", self.plain._advice(mild, None, None))

    def test_heavy_snow_is_a_hazard_of_its_own(self):
        forecast = self.forecast(-5.0, 20 / 0.7, 20.0)
        roles = [briefing.DayRole(fc.day, "low", "低壓接近") for fc in forecast]
        hazards = {name: note for name, _, note in briefing.hazards(forecast, roles)}
        self.assertIn("日降雪量達 15 cm 以上的機率:1/1(四) 100%", hazards["大雪"])
        self.assertNotIn("大雨", hazards)
        self.assertNotIn("颱風", hazards["強低壓"])  # 高緯度的低壓不該叫人去看颱風消息
        self.assertTrue(any(line.startswith("大雪風險:日降雪量達 15 cm 以上") for line in report.highlights(forecast)))

    def test_wording_tables_only_replace_whole_words(self):
        self.assertEqual(precip.say("大氣不穩定,可能有雷雨", precip.SNOW), "大氣不穩定,可能有雷雨")
        self.assertEqual(precip.say("terrain effects; rain is likely", precip.SNOW, lang="en"), "terrain effects; snow is likely")
        self.assertEqual(precip.say("會下雨,雨勢可能不小", precip.MIXED), "會下雨或下雪,雨雪可能不小")
        self.assertEqual(precip.say("有雨", precip.RAIN), "有雨")
        self.assertEqual(precip.combine([("snow", 0.9), ("rain", 0.8)]), "mixed")
        self.assertEqual(precip.combine([("snow", 0.9), ("rain", 0.0)]), "snow")  # 不會下的日子不算

    def test_nothing_on_a_snowy_place_page_still_says_rain(self):
        """把真實存檔降溫 30 度、降水全部當成雪:整個地點頁不能再出現雨滴或「下雨」。"""
        import html as html_module

        bundle = client.load_raw(FIXTURE)
        chill = lambda series: [None if v is None else v - 30 for v in series]
        for part, water, snow in ((bundle["surface"]["daily"], "precipitation_sum", "snowfall_sum"), (bundle["periods"]["hourly"], "precipitation", "snowfall")):
            for key in list(part):
                if key.startswith(water):
                    part[key.replace(water, snow, 1)] = [None if v is None else v * precip.CM_PER_MM for v in part[key]]
                elif key.startswith("temperature_2m"):
                    part[key] = chill(part[key])
        block, data = self.site.build_place("雪國", bundle["surface"], bundle["upper"], 7, bundle["periods"], [])
        self.assertEqual({d["form"] for d in data["days"]}, {"snow"})
        icons = set(re.findall(r'href="#i-([\w-]+)"', block))
        self.assertTrue(icons & {"snow", "snow-maybe", "cloud-snow", "sun-snow", "heavy-snow"})
        self.assertFalse(icons & {name for sky, name in self.site.ICON_FOR.items() if "雨" in sky})
        # 說明文字(名詞解釋、怎麼看這些數字)本來就會講到雨,只檢查預報內容
        body = re.sub(r"<details.*?</details>|<h2>其他分頁裡的名詞是什麼意思</h2>.*?</table>", "", block, flags=re.S)
        text = html_module.unescape(re.sub(r"<[^>]*?(?:data-tip|aria-label|data-days)=\"([^\"]*)\"[^>]*>|<[^>]+>", lambda m: f" {m[1] or ''} ", body))
        self.assertEqual([text[max(0, m.start() - 12):m.end() + 12] for m in re.finditer("(?<!雷)雨", text)], [])
        self.assertIn("有雪", text)


class NumberTest(unittest.TestCase):
    """數字的寫法:沒有「-0」,負數的範圍看得懂。"""

    def test_no_negative_zero(self):
        from weekcast import fmt

        self.assertEqual([fmt.num(v) for v in (-0.4, 0.4, -0.6, 12.5)], ["0", "0", "-1", "12"])
        self.assertEqual([fmt.num(v, 1) for v in (-0.04, -0.06)], ["0.0", "-0.1"])
        self.assertEqual([fmt.signed(v) for v in (-0.04, 0.04, 1.26, -1.2)], ["0.0", "0.0", "+1.3", "-1.2"])

    def test_ranges_with_negative_numbers_are_readable(self):
        from weekcast import fmt

        self.assertEqual([fmt.span(*r) for r in ((14, 18), (-6, -4), (-1.2, 2.2), (-0.3, 3))], ["14–18", "-6~-4", "-1~2", "0–3"])
        self.assertEqual(briefing._range([-5.2, -4.9], "°C"), "-5°C")

    def test_just_below_freezing_is_written_as_zero_everywhere(self):
        """氣溫只比 0 度低一點點時,網頁、總覽和文字報表的每個地方都寫「0」,不寫「-0」。"""
        from weekcast import site

        member = lambda key: int((re.findall(r"member(\d+)", key) or [0])[0])
        cases = {
            "整週都一樣": lambda key, day: -0.03,
            "隔天差 5 度": lambda key, day: -0.03 - 5 * (day % 2),
            "模式分成兩派": lambda key, day: -0.03 + ("ecmwf" in key) * (8 if day % 2 else -8),  # 0 度輪流是較暖和較冷的一派
            "成員平均散開": lambda key, day: -0.03 - max(0, member(key) % 10 - 1),
        }
        now = datetime(2026, 11, 12, 9, tzinfo=timezone.utc)
        value = lambda tmax: {"tmax": tmax, "tmin": -0.06, "pop": 0.6}
        runs = [  # 校驗:11/11 報 -0.06、實際 -0.03,誤差也是 -0.03;預報趨勢:11/14 的高溫 4 → 2 → 0
            {"at": "2026-11-10T01:00:00+00:00", "days": {"2026-11-10": value(-0.06), "2026-11-11": value(-0.06), "2026-11-14": value(4)}},
            {"at": "2026-11-11T01:00:00+00:00", "days": {"2026-11-11": value(-0.06), "2026-11-14": value(2)}},
        ]
        observed = {"daily": {"time": ["2026-11-10", "2026-11-11"], "temperature_2m_max": [-0.03, -0.03],
                              "temperature_2m_min": [-0.03, -0.03], "precipitation_sum": [0.0, 3.0]}}
        for name, temperature in cases.items():
            bundle = client.load_raw(FIXTURE)
            for part in (bundle["surface"]["daily"], bundle["surface"]["hourly"], bundle["periods"]["hourly"], bundle["upper"]["profile"]["hourly"]):
                days = [int(stamp[8:10]) for stamp in part["time"]]
                for key in part:
                    if key.startswith("temperature"):
                        part[key] = [None if v is None else temperature(key, day) for v, day in zip(part[key], days)]
                    elif name == "模式分成兩派" and key.startswith("precipitation"):  # 都不下雨,替代情境才會拿氣溫來比
                        part[key] = [None if v is None else 0.0 for v in part[key]]
            block, data = site.build_place("冰點", bundle["surface"], bundle["upper"], 7, bundle["periods"], runs, now, observed)
            page = site.build_page([("冰點", block, 25.0, 121.5)], now, [], {"冰點": data})
            with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as printed:
                path = Path(folder) / "raw.json"
                path.write_text(json.dumps(bundle), encoding="utf-8")
                self.assertEqual(main(["台北", "--from-file", str(path), "--no-history"]), 0)
            for where, text in (("網頁", re.sub(r"(?s)<(style|script)\b.*?</\1>", "", page)), ("文字報表", printed.getvalue())):
                with self.subTest(name, where=where):
                    self.assertRegex(text, r"(?<![\d.])0(?:°| 度|\))")  # 例如「0°」「0 度」「-3 (-8~0)」
                    self.assertEqual(re.findall(r"[^\d.]-0(?:\.0)?(?![\d.]).{0,6}", text), [])


class WordingAgreesWithRainChanceTest(unittest.TestCase):
    """隨機產生的各種天氣裡,固定的說法都不能和同一段日子的降雨機率打架。

    規則:降雨機率 30% 以上不寫「穩定」,不到 30% 不寫會下雨的話;雨勢明顯的日子不寫「雨量有限」。
    """

    RAINY = re.compile("有利(?:較大範圍的)?降[雨雪水]|降[雨雪水]零星|以層狀或地形性|可能有雷雨|只有低雲與淺層|最不穩定|[雨雪]量受限|降水量受限")
    LITTLE = re.compile("量受限|量有限|量不大|不會太大|下不大|零星")
    STRONG = ("大雨", "明顯降雨", "大雪", "明顯降雪", "明顯雨雪")

    @staticmethod
    def settled(text):
        return "穩定" in re.sub("不(?:太)?穩定|穩定度", "", text)

    def test_every_generated_sentence(self):
        from tests import i18n_scenarios
        from weekcast import plain

        checked = 0
        for case in i18n_scenarios.cases(250, seed=5):
            days, brief = {fc.day: fc for fc in case.forecast}, case.brief
            pops = [fc.pop for fc in case.forecast]
            texts = [(fc.pop, fc.pop, fc.sky in self.STRONG, line.split(":", 1)[1]) for line in report.upper_impact(case.upper_days or [], case.forecast)
                     if (fc := next((f for f in case.forecast if line.startswith(briefing.label(f.day) + ":")), None))]
            texts = [(low, high, strong, re.sub("[^。]*迎風面易有[^。]*。|[^。]*有[雨雪或]+時[^。]*。|若有[雨雪或]+是", "", t)) for low, high, strong, t in texts]
            texts += [(pops[0], pops[0], False, meaning) for _, _, meaning in brief.current]
            for stage in brief.stages:
                strong = any(days[d].sky in self.STRONG for d in stage.days)
                texts += [(*stage.pop, strong, text) for text in [stage.coupling, *(t for _, t in stage.rationale)]]
                texts += [(*stage.pop, False, stage.plain)] if "→" not in stage.headline else []
            for low, high, strong, text in texts:
                checked += 1
                said = f"{low:.0%}–{high:.0%}:{text}"
                if high >= analysis.SETTLED:
                    self.assertFalse(self.settled(text), said)
                elif "以系集為準" not in text and "留意之後上修" not in text:
                    self.assertIsNone(self.RAINY.search(text), said)
                if strong and "零星" in text or strong and low == high:
                    self.assertIsNone(self.LITTLE.search(text), said)
            week = plain.week_summary(case.forecast, case.upper_days)
            if max(pops) >= analysis.SETTLED:
                self.assertNotIn("所以天氣穩定", week.cause)
                self.assertNotIn("天氣穩定", week.headline)
            if any(fc.sky in self.STRONG for fc in case.forecast):
                self.assertNotRegex(week.cause, "帶來的小[雨雪]")
            for text in week.story:
                named = [i for i, fc in enumerate(case.forecast) if briefing.label(fc.day) in text]
                highest = max(fc.pop for fc in case.forecast[named[0] : named[-1] + 1])
                self.assertFalse(highest >= analysis.SETTLED and "天氣穩定" in text, f"{highest:.0%}:{text}")
            for fc, day in zip(case.forecast, plain.plain_days(case.forecast, case.upper_days, case.period_list)):
                said = f"{fc.pop:.0%} {fc.sky}:{day.weather}{day.why}"
                checked += 1
                self.assertFalse(fc.pop >= 0.2 and re.search("平穩|還不足以下", day.why), said)
                self.assertFalse(fc.sky in self.STRONG and self.LITTLE.search(day.why), said)
                self.assertFalse("不容易有雷雨" in day.why and "伴隨打雷" in day.why, said)
        self.assertGreater(checked, 5000)


class I18nTest(unittest.TestCase):
    """頁首語言切換(繁中 / English / 日本語)與氣象系統詞庫完整性。"""

    def test_switcher_is_embedded_in_page(self):
        from weekcast import i18n, site

        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            page = (Path(tmp) / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="lang"', page)
        for code in ("zh", "en", "ja"):
            self.assertIn(f'data-lang="{code}"', page)
        self.assertIn("window.i18nApply=apply", page)
        self.assertIn("localStorage.getItem('lang')", i18n.I18N_JS)

    def test_bundles_are_written_and_not_embedded(self):
        from weekcast import i18n, site

        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            page = (Path(tmp) / "index.html").read_text(encoding="utf-8")
            bundles = {lang: json.loads((Path(tmp) / f"i18n-{lang}.json").read_text(encoding="utf-8")) for lang in ("en", "ja")}
        for lang, data in bundles.items():
            self.assertEqual(set(data), {"fx", "sys", "say", "adv", "t", "wk", "ph", "note", "g", "alt"})
            self.assertEqual(len(data["wk"]), 7)
            self.assertEqual(data["fx"]["台北"], "Taipei" if lang == "en" else "台北")
        # 對照表只在切換語言時才下載,不放進網頁;網址帶版本,內容改了就不會拿到舊快取
        self.assertNotIn("Subtropical high", page)
        self.assertIn(i18n.VERSION, page)

    def test_every_entry_has_english_and_japanese(self):
        from weekcast import i18n, i18n_text

        for table in (i18n.EXACT, i18n.SYSTEMS, i18n_text.FIXED, i18n_text.MESSAGES, i18n_text.ADVICE, i18n_text.SAY):
            for key, value in table.items():
                self.assertEqual(len(value), 2, key)
                self.assertTrue(all(isinstance(v, str) and v for v in value), key)
        for key, value in i18n_text.TEMPLATES.items():
            for item in value.values() if isinstance(value, dict) else [value]:
                self.assertEqual(len(item), 2, key)

    def test_fixed_text_covers_glossaries_advice_and_plain_phrases(self):
        import inspect
        import re

        from weekcast import i18n, i18n_text, plain, site

        fixed = {**i18n.EXACT, **i18n_text.FIXED}
        rows = plain.GLOSSARY + plain.HOW_TO_READ + plain.HOW_TO_READ_SNOW + site.GLOSSARY
        chinese = [cell for row in rows for cell in row if re.search("[\u4e00-\u9fff]", cell)]
        self.assertEqual([cell for cell in chinese if cell not in fixed], [])
        say = precip.expand(i18n_text.SAY)  # 下雪、變冷的說法由下雨的說法換出來
        self.assertEqual([p for p in plain.SYSTEMS.values() if p not in say], [])
        self.assertEqual([p for _, table in plain.LESS_RAIN for p in table.values() if p not in say], [])
        advice = re.findall('"([^"]*[\u4e00-\u9fff][^"]*)"', inspect.getsource(plain._advice))
        self.assertGreater(len(advice), 18)
        self.assertEqual([a for a in advice if a not in i18n_text.ADVICE], [])

    def test_every_day_role_name_has_plain_words_and_translations(self):
        import inspect
        import re

        from weekcast import briefing, i18n, plain

        lines = [l for l in inspect.getsource(briefing.day_roles).splitlines() if re.search(r"role = \(|_name = |surge = |south = |DayRole\(", l)]
        names = {n for l in lines for n in re.findall(r'"([^"{}]*[\u4e00-\u9fff][^"{}]*)"', l)}
        self.assertGreater(len(names), 15)
        self.assertEqual(sorted(n for n in names if n not in plain.SYSTEMS), [])
        self.assertEqual(sorted(n for n in names if n not in i18n.SYSTEMS), [])

    def test_system_words_handles_names_containing_a_comma(self):
        from weekcast import plain

        self.assertEqual(
            plain.system_words("鋒面通過、東北季風減弱、回暖"),
            "冷暖空氣的交界通過,有雨、之後轉涼;東北風減弱,氣溫回升",
        )

    def test_all_synoptic_systems_have_en_and_ja_translations(self):
        from weekcast import i18n, plain

        systems = precip.expand(i18n.SYSTEMS)
        for key in plain.SYSTEMS:
            self.assertIn(key, systems, f"缺少系統翻譯: {key}")
            en, ja = systems[key]
            self.assertTrue(en and ja)


class I18nCoverageTest(unittest.TestCase):
    """程式產生的每一句話,切換成英文或日文後都要整句翻好:不能留下中文,也不能半中半英。

    用 Node 執行網頁上真正的翻譯程式;沒有安裝 Node 時略過(GitHub Actions 上有)。
    """

    HARNESS = r"""
const fs = require('fs');
const [engine, dir, input] = process.argv.slice(2);
const src = fs.readFileSync(engine, 'utf8')
  .replace('window.i18nApply=apply;', 'window.i18nApply=apply;window.__tr=tr;window.__set=(l,d)=>{lang=l;L=d};');
global.window = global;
global.document = {querySelectorAll: () => [], getElementById: () => null, documentElement: {lang: ''}, body: {}, title: ''};
global.localStorage = {getItem: () => null, setItem() {}};
global.addEventListener = () => {};
global.MutationObserver = class { observe() {} takeRecords() { return [] } };
eval(src);
const strings = JSON.parse(fs.readFileSync(input, 'utf8'));
const out = {};
for (const lang of ['en', 'ja']) {
  window.__set(lang, JSON.parse(fs.readFileSync(dir + '/i18n-' + lang + '.json', 'utf8')));
  out[lang] = strings.map(s => window.__tr(s));
}
fs.writeFileSync(input, JSON.stringify(out));
"""
    # 英文裡不該有漢字或中文標點;日文裡不該有只有繁體中文才用的字
    LEFT = {
        "en": re.compile("[\u3400-\u9fff\u3000-\u303f\uff01-\uff60]"),
        "ja": re.compile("[們這說與沒還麼嗎呢讓雖卻將氣溫濕圖點變轉區續觀對應經關單實壓驗擊帶讀數舉圍狀從來會寫裡當很吧]"),
    }

    def test_generated_text_is_fully_translated(self):

        from tests import i18n_scenarios
        from weekcast import i18n, site

        node = shutil.which("node")
        if not node:
            self.skipTest("需要 Node.js 才能執行網頁上的翻譯程式")
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            site.main(["台北", "--out", tmp, "--from-file", FIXTURE])
            page = (Path(tmp) / "index.html").read_text(encoding="utf-8")
            # 語言選單本身不翻譯
            found = set(i18n_scenarios.page_strings(page.replace(i18n.LANG_HTML, ""))) | i18n_scenarios.strings(150)
            # 單獨的星期字(日期格子裡的「一」「二」…)由它所在的日期格子決定怎麼翻
            texts = sorted(s for s in found if s not in "一二三四五六日")
            self.assertGreater(len(texts), 3000)
            engine, data = Path(tmp) / "engine.js", Path(tmp) / "strings.json"
            engine.write_text(i18n.I18N_JS, encoding="utf-8")
            data.write_text(json.dumps(texts, ensure_ascii=False), encoding="utf-8")
            harness = Path(tmp) / "harness.js"
            harness.write_text(self.HARNESS, encoding="utf-8")
            subprocess.run([node, str(harness), str(engine), tmp, str(data)], check=True, timeout=120)
            result = json.loads(data.read_text(encoding="utf-8"))
        for lang, out in result.items():
            missing = [s for s, t in zip(texts, out) if t is None]
            mixed = [(s, t) for s, t in zip(texts, out) if t is not None and self.LEFT[lang].search(t)]
            self.assertEqual(missing[:10], [], f"{lang}:{len(missing)} 段文字沒有翻譯(請在 i18n_grammar.py 或對照表補上句型)")
            self.assertEqual(mixed[:10], [], f"{lang}:{len(mixed)} 段文字翻譯後仍夾著中文")

    def test_grammar_tables_are_consistent(self):
        from weekcast import i18n_grammar

        i18n_grammar.check()  # 引用的片語表都存在、樣板裡的名稱都有對應的欄位
        for lang in ("en", "ja"):
            data = i18n_grammar.bundle(lang, ["鋒面通過"])
            self.assertEqual(set(data), {"g", "alt"})
            self.assertGreater(len(data["g"]["s"]), 50)


if __name__ == "__main__":
    unittest.main()
