"""網站多語系支援(繁體中文 / English / 日本語)。

HTML 一律輸出繁體中文(沒有 JavaScript 也能看)。頁首有語言切換鈕,選英文或日文時,瀏覽器才去載入
i18n-en.json 或 i18n-ja.json(建置時由 write_bundles 寫出),所以平常打開網頁不必多下載對照表。

翻譯分三種:
- 固定文字(介面、說明頁、圖例、表頭):整段文字查表。
- 程式產生的短句(表格的數字欄、雨量、信心度的理由、各模式的判斷、滑鼠說明):依樣板比對,
  數字與日期照填,詞彙查表。天氣系統名稱要整串都認得才翻,不會出現中英夾雜的半句。
- 之後才加進頁面的內容(搜尋、重算、比較表、更新提示):用 MutationObserver 接著翻。
較長的推論段落仍是中文,頁面上的提示會寫明。
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import cities
from . import i18n_grammar as grammar
from . import i18n_text as text
from . import precip as pt

LANG_HTML = (
    '<div id="lang" role="group" aria-label="語言 / Language / 言語">'
    '<button type="button" data-lang="zh" aria-pressed="true">繁中</button>'
    '<button type="button" data-lang="en" aria-pressed="false">EN</button>'
    '<button type="button" data-lang="ja" aria-pressed="false">日本語</button>'
    "</div>"
)

LANG_NOTE_HTML = '<p id="langnote" class="sub" hidden></p>'

LANG_CSS = """
#lang{display:inline-flex;border:1px solid var(--line);border-radius:999px;overflow:hidden;margin-left:8px;background:var(--paper)}
#lang button{font:inherit;font-size:12.5px;padding:2px 9px;border:0;background:transparent;color:var(--ink2);cursor:pointer;line-height:1.6}
#lang button[aria-pressed=true]{background:var(--ink);color:var(--sheet);font-weight:600}
#langnote{margin:0 0 12px;padding:6px 12px;border-left:3px solid var(--cold);background:var(--sheet);border-radius:4px;font-size:13px;max-width:none}
/* 時間軸的欄位窄時,「今天、明天」放到日期下一行;英文的字比較長,一律這樣排 */
@media (min-width:761px) and (max-width:900px),(max-width:359px){.d>b .rel{display:block;width:max-content;margin:1px var(--rel,auto) 0}}
html[lang="en"] .d>b .rel{display:block;width:max-content;margin:1px var(--rel,auto) 0}@media (max-width:760px){.d{--rel:0}}
@media (min-width:761px){html:not([lang="zh-Hant"]) .pcol em{width:auto;font-size:9.5px}
/* 英文的天氣用語長,寬螢幕的總覽表可以換行,一週七天才放得進同一個畫面;手機本來就要左右滑,維持一行 */
html[lang="en"] .glance .sk{white-space:normal}}
/* 英文的逐日表格每一欄都比較寬:縮小間距,寬螢幕才放得下整張表,溫度範圍也不會斷成兩行 */
@media (min-width:1101px){html[lang="en"] table.days :is(td,th){padding-left:7px;padding-right:7px}}
.glance .sk,.glance small{text-wrap:balance}
@media (max-width:760px){.brand{order:-2}#lang{order:-1;margin-left:auto;align-self:center}}
"""

# 完整對應表:key 為原始繁體中文,[英文, 日文]
EXACT: dict[str, list[str]] = {
    # 頁首與主導覽
    "一週天氣預報": ["7-Day Weather", "週間天気予報"],
    "總覽": ["Overview", "一覧"],
    "地點預報": ["Forecast", "地点別予報"],
    "即時雷達": ["Radar", "雨雲レーダー"],
    "說明": ["About", "説明"],
    "載入新預報": ["Reload", "更新を読み込む"],
    "稍後": ["Later", "あとで"],
    "立即重算": ["Recompute", "今すぐ再計算"],
    # 總覽頁
    "這一週的天氣": ["This Week's Weather", "今週の天気"],
    "比較的地點": ["Compare", "比較する地点"],
    "加入": ["Add", "追加"],
    "查詢": ["Search", "検索"],
    "地點": ["Place", "地点"],
    "注意事項與劇烈天氣": ["Hazards & Alerts", "注意事項・警戒情報"],
    "危害": ["Hazard", "警戒"],
    "時間": ["When", "時期"],
    "選的地點這一週都沒有大雨、強風或明顯降溫的訊號。": [
        "No heavy rain, strong wind, or sharp cooling signals this week for the selected places.",
        "選択した地点では今週、大雨・強風・急な冷え込みの兆候はありません。",
    ],
    "為什麼:天氣系統怎麼演變": ["Why: Weather System Evolution", "理由：天気システムの推移"],
    "各地的文字說明": ["Plain-Language Summaries", "各地のやさしい要約"],
    "表格可以左右滑動,看後面幾天。": ["Swipe horizontally to see later days.", "横にスクロールして先の日程を見られます。"],
    "每格是天氣、最高 / 最低氣溫(°C)與降雨機率,綠色橫條越長越容易下雨。點地名看那個地點的完整預報;滑鼠移到格子上可以看信心度。": [
        "Each cell shows sky, high/low (°C), and rain probability; longer green bar means higher rain chance. Click a place for the full forecast.",
        "各マスは天気・最高/最低気温(°C)・降水確率を示します。緑のバーが長いほど雨が降りやすくなります。地点名を押すと詳細予報へ移動します。",
    ],
    "各地點這一週的分段。粗體是日期,接著是主導的天氣系統,小字是白話說明;點地名看那裡的綜觀分析。": [
        "Weekly periods by dominant weather system. Click a place name to view its synoptic analysis.",
        "各地点の期間ごとの主な天気システムです。地点名を押すと総観解析を開きます。",
    ],
    "同一個系統在各地的影響不一樣,例如東北季風下,迎風的北部與東部有雨,背風的中南部通常不下。": [
        "The same system affects regions differently: e.g., NE monsoon brings rain to windward north/east Taiwan while leeward central/south stays dry.",
        "同じ気圧配置でも地域により影響は異なります（例：北東季節風では風上の北部・東部は雨、風下の中南部は晴れやすい）。",
    ],
    # 地點預報分頁與標題
    "摘要": ["Summary", "概要"],
    "逐日與時段": ["Daily & 6h", "日別・時間帯"],
    "綜觀分析": ["Synoptic", "総観解析"],
    "模式與系集": ["Models", "モデル・アンサンブル"],
    "不確定性": ["Uncertainty", "不確実性"],
    "校驗": ["Verification", "精度検証"],
    "白話總結": ["Plain Guide", "やさしい解説"],
    "未來一週天氣總結": ["7-Day Plain Summary", "向こう1週間のまとめ"],
    "圖例與這些數字怎麼看": ["Legend & How to Read These Numbers", "凡例と数値の見方"],
    "這些數字怎麼看": ["How to Read These Numbers", "数値の見方"],
    "怎麼看這張表": ["How to read this table", "この表の見方"],
    "這一週怎麼分段": ["Weekly Periods", "今週の期間区分"],
    "重點": ["Key Highlights", "ポイント"],
    "逐日預報": ["Daily Forecast", "日別予報"],
    "一天之內:凌晨、上午、下午、晚上的降雨機率與雨量": [
        "6-Hour Breakdown: Overnight, Morning, Afternoon & Evening",
        "時間帯別（未明・午前・午後・夜）の降水確率と降水量",
    ],
    "現況:由地面往上看": ["Current State (Surface to Upper Air)", "実況（地上から上空へ）"],
    "各時段的預報理由": ["Forecast Reasoning by Period", "期間ごとの予報根拠"],
    "逐日高空分析": ["Daily Upper-Air Analysis", "日別高層解析"],
    "高空條件和地面預報對不對得上": ["Vertical Consistency Check", "上空条件と地上予報の整合性"],
    "天氣型態的轉變": ["Pattern Transitions", "天気パターンの変化"],
    "對照實際的天氣圖": ["Compare with Official Weather Charts", "実際の天気図との対照"],
    "各模式怎麼說": ["Model Comparison", "各モデルの見解"],
    "系集分布": ["Ensemble Spread", "アンサンブル分布"],
    "預報趨勢:和前幾次比": ["Forecast Trend vs. Previous Runs", "前回予報との変化傾向"],
    "各時段的信心度": ["Confidence by Period", "期間ごとの信頼度"],
    "替代情境": ["Alternative Scenarios", "代替シナリオ"],
    "接下來要觀察什麼": ["What to Watch Next", "今後の注目点"],
    "分歧的細節": ["Details of Model Disagreement", "モデル間の相違点"],
    "過去幾天報得準不準": ["Recent Forecast Verification", "過去数日の予報検証"],
    "逐日對照": ["Day-by-Day Verification", "日別対照"],
    "這一週的天氣、原因與影響": ["Daily Weather, Why & What to Prepare", "毎日の天気・理由・準備"],
    "其他分頁裡的名詞是什麼意思": ["Glossary of Terms", "専門用語の解説"],
    # 表頭
    "日期": ["Date", "日付"],
    "主要影響系統": ["Dominant System", "主な影響システム"],
    "天氣": ["Sky", "天気"],
    "高溫 °C": ["High °C", "最高 °C"],
    "低溫 °C": ["Low °C", "最低 °C"],
    "降雨機率": ["Rain %", "降水確率"],
    "雨量 mm": ["Rain mm", "降水量 mm"],
    "最大風 km/h": ["Max Wind km/h", "最大風速 km/h"],
    "信心度": ["Confidence", "信頼度"],
    "信心": ["Conf.", "信頼度"],
    "凌晨 00-06": ["00–06", "未明 00-06"],
    "上午 06-12": ["06–12", "午前 06-12"],
    "下午 12-18": ["12–18", "午後 12-18"],
    "晚上 18-24": ["18–24", "夜 18-24"],
    "凌晨": ["00h", "0時"],
    "上午": ["06h", "6時"],
    "下午": ["12h", "12時"],
    "晚上": ["18h", "18時"],
    "名詞": ["Term", "用語"],
    "白話解釋": ["Plain Meaning", "やさしい説明"],
    "實際(高 / 低)": ["Observed (Hi/Lo)", "実況(最高/最低)"],
    # 校驗分頁
    "幾天前的預報": ["Lead time", "何日前の予報"],
    "樣本": ["Samples", "サンプル数"],
    "高溫平均誤差": ["High: mean error", "最高気温の平均誤差"],
    "高溫平均絕對誤差": ["High: mean abs. error", "最高気温の平均絶対誤差"],
    "低溫平均誤差": ["Low: mean error", "最低気温の平均誤差"],
    "低溫平均絕對誤差": ["Low: mean abs. error", "最低気温の平均絶対誤差"],
    "降雨:有對 / 漏報 / 空報": ["Rain: hit / miss / false alarm", "降水:適中 / 見逃し / 空振り"],
    "有對": ["hit", "適中"],
    "漏報": ["miss", "見逃し"],
    "空報": ["false alarm", "空振り"],
    "這個校驗的限制": ["Limits of this verification", "この検証の限界"],
    "誤差是預報減實際,正值代表預報偏暖。降雨機率 40% 以上算「報了會下雨」,實際日雨量 1 mm 以上算「有下雨」;"
    "沒報卻下了是漏報,報了卻沒下是空報。": [
        "Error is forecast minus observed, so a positive value means the forecast was too warm. A rain chance of 40% or more"
        " counts as “rain forecast”, and 1 mm or more of observed daily rain counts as “it rained”; rain that was not forecast"
        " is a miss, and forecast rain that did not fall is a false alarm.",
        "誤差は予報から実況を引いた値で、正の値は予報が高めだったことを示します。降水確率40%以上を「雨の予報」、"
        "実際の日降水量1 mm以上を「雨が降った」とし、予報なしで降ったら見逃し、予報したのに降らなければ空振りです。",
    ],
    "「實際」不是測站觀測,而是 Open-Meteo 整理的分析資料(各模式最短時效的預報接起來),它本身也有誤差。樣本只有幾天,"
    "只能看出明顯的系統性偏差,例如某個地點的低溫連續幾天都報太高。時效越遠誤差越大是正常的。": [
        "“Observed” is not station data but Open-Meteo’s analysis (the shortest-range forecasts of each model stitched"
        " together), which has errors of its own. With only a few days of samples, only clear systematic biases show up,"
        " such as a place whose low is forecast too high several days in a row. Larger errors at longer lead times are normal.",
        "「実況」は観測所の観測ではなく、Open-Meteo がまとめた解析データ(各モデルの最も短い予報時間の予報をつないだもの)で、"
        "それ自体にも誤差があります。サンプルは数日分しかないため、ある地点の最低気温が何日も続けて高めに予報されるといった、"
        "はっきりした系統的な偏りしか分かりません。予報期間が長いほど誤差が大きいのは普通です。",
    ],
    "這次沒有取得高空資料,所以只有地面的判斷,沒有各層的分析。": [
        "No upper-air data this time, so there is only the surface assessment and no level-by-level analysis.",
        "今回は高層データを取得できなかったため、地上の判断だけで、各層の解析はありません。",
    ],
    # 天氣用語
    "晴": ["Clear", "晴れ"],
    "晴時多雲": ["Partly Cloudy", "晴れ時々曇り"],
    "多雲": ["Cloudy", "曇り"],
    "陰": ["Overcast", "くもり"],
    "晴偶陣雨": ["Isolated Showers", "晴れ一時雨"],
    "多雲偶雨": ["Scattered Showers", "曇り一時雨"],
    "可能有雨": ["Chance of Rain", "雨の可能性"],
    "有雨": ["Rain", "雨"],
    "明顯降雨": ["Moderate Rain", "本降りの雨"],
    "大雨": ["Heavy Rain", "大雨"],
    "晴偶陣雪": ["Isolated Snow Showers", "晴れ一時雪"],
    "多雲偶雪": ["Scattered Snow Showers", "曇り一時雪"],
    "可能有雪": ["Chance of Snow", "雪の可能性"],
    "有雪": ["Snow", "雪"],
    "明顯降雪": ["Moderate Snow", "本降りの雪"],
    "大雪": ["Heavy Snow", "大雪"],
    "偶有雨或雪": ["Occasional Rain or Snow", "一時雨か雪"],
    "可能有雨或雪": ["Chance of Rain or Snow", "雨か雪の可能性"],
    "有雨或雪": ["Rain or Snow", "雨か雪"],
    "明顯雨雪": ["Steady Rain or Snow", "本降りの雨か雪"],
    # 危害類型
    "強風": ["Strong Wind", "強風"],
    "降溫": ["Cooling", "冷え込み"],
    "明顯降溫": ["Sharp Cooling", "急な冷え込み"],
    "高溫": ["Heat", "高温"],
    "低溫": ["Cold", "低温"],
    # 相對日期與時間
    "今天": ["Today", "今日"],
    "明天": ["Tomorrow", "明日"],
    "已過": ["Past", "過去"],
    "接下來": ["Upcoming", "今後"],
    "最近一筆": ["Latest", "最新"],
    # 信心度
    "高": ["High", "高"],
    "中高": ["Med-High", "やや高"],
    "中": ["Medium", "中"],
    "中低": ["Med-Low", "やや低"],
    "低": ["Low", "低"],
    # 雷達頁
    "即時雷達回波": ["Live Weather Radar", "雨雲レーダー"],
    "接下來一到三小時會不會下雨,看雷達比看預報準。": [
        "For rain in the next 1–3 hours, live radar is more accurate than model forecasts.",
        "今後1〜3時間の雨は、数値予報よりリアルタイムのレーダーが正確です。",
    ],
    "全球合成": ["Global (RainViewer)", "世界合成 (RainViewer)"],
    "日本氣象廳": ["JMA", "気象庁"],
    "中央氣象署": ["CWA Taiwan", "台湾中央気象署"],
    "暫停": ["Pause", "一時停止"],
    "播放": ["Play", "再生"],
    "地圖元件載入失敗": ["Failed to load map library", "地図コンポーネントの読み込みに失敗しました"],
    "雷達資料暫時無法取得": ["Radar data temporarily unavailable", "レーダーデータを取得できませんでした"],
    # 說明頁標題
    "怎麼閱讀": ["How to Read", "読み方"],
    "分析流程": ["Analysis Pipeline", "解析フロー"],
    "資料與模式的角色": ["Data & Models", "データとモデルの役割"],
    "天氣圖示": ["Weather Icons", "天気アイコン"],
    "名詞解釋": ["Glossary", "用語集"],
    "注意事項": ["Notes & Limitations", "注意事項"],
    "相關連結": ["Related Links", "関連リンク"],
    # 頁尾
    "資料來自 Open-Meteo(ECMWF、AIFS、GEFS 系集)。數值是系集中位數;影響系統、信心度與高空研判是程式依經驗法則做的推論,不是官方預報。颱風與災害性天氣請以中央氣象署為準。": [
        "Data from Open-Meteo (ECMWF, AIFS, GEFS ensembles). Values are ensemble medians; systems, confidence, and upper-air notes are heuristic and not official forecasts. Always follow official agency warnings for typhoons and severe weather.",
        "データ出典: Open-Meteo（ECMWF・AIFS・GEFS アンサンブル）。数値はアンサンブル中央値、システム判定や信頼度は経験則による推定であり公式予報ではありません。台風や警報は公式発表をご確認ください。",
    ],
    # 預設與常見地名
    "枋寮": ["Fangliao", "枋寮"],
    "日月潭": ["Sun Moon Lake", "日月潭"],
    "東港": ["Donggang", "東港"],
    "恆春": ["Hengchun", "恆春"],
    "墾丁": ["Kenting", "墾丁"],
    "阿里山": ["Alishan", "阿里山"],
    "合歡山": ["Hehuanshan", "合歓山"],
    "玉山": ["Yushan", "玉山"],
    "綠島": ["Green Island", "緑島"],
    "蘭嶼": ["Orchid Island", "蘭嶼"],
    "小琉球": ["Xiaoliuqiu", "小琉球"],
    "台北": ["Taipei", "台北"],
    "台中": ["Taichung", "台中"],
    "高雄": ["Kaohsiung", "高雄"],
    "花蓮": ["Hualien", "花蓮"],
    "台南": ["Tainan", "台南"],
    "新北": ["New Taipei", "新北"],
    "桃園": ["Taoyuan", "桃園"],
    "新竹": ["Hsinchu", "新竹"],
    "嘉義": ["Chiayi", "嘉義"],
    "屏東": ["Pingtung", "屏東"],
    "宜蘭": ["Yilan", "宜蘭"],
    "台東": ["Taitung", "台東"],
    "基隆": ["Keelung", "基隆"],
    "澎湖": ["Penghu", "澎湖"],
    "金門": ["Kinmen", "金門"],
    "馬祖": ["Matsu", "馬祖"],
    "紐約": ["New York", "ニューヨーク"],
    "東京": ["Tokyo", "東京"],
    "大阪": ["Osaka", "大阪"],
    "首爾": ["Seoul", "ソウル"],
    "香港": ["Hong Kong", "香港"],
    "新加坡": ["Singapore", "シンガポール"],
    "倫敦": ["London", "ロンドン"],
    "巴黎": ["Paris", "パリ"],
    "雪梨": ["Sydney", "シドニー"],
}

# 綜觀系統用語(對應 plain.SYSTEMS 的所有系統,可自動組合「→」與「、」)
SYSTEMS: dict[str, list[str]] = {
    "副熱帶高壓籠罩": ["Subtropical high", "亜熱帯高気圧に覆われる"],
    "高壓脊籠罩": ["Upper ridge", "高気圧の尾根に覆われる"],
    "副熱帶高壓籠罩、水氣偏多": ["Subtropical high, moist", "亜熱帯高気圧に覆われ水蒸気多め"],
    "高壓脊籠罩、水氣偏多": ["Upper ridge, moist", "高気圧の尾根に覆われ水蒸気多め"],
    "高空槽接近": ["Upper trough approaching", "上空の気圧の谷が接近"],
    "低壓或鋒面接近": ["Low or front approaching", "低気圧・前線が接近"],
    "低壓或熱帶系統接近": ["Low or tropical system approaching", "低気圧・熱帯擾乱が接近"],
    "低壓接近": ["Low approaching", "低気圧が接近"],
    "鋒面通過": ["Frontal passage", "前線通過"],
    "東北季風影響": ["NE monsoon", "北東季節風の影響"],
    "東北季風增強": ["NE monsoon strengthening", "北東季節風が強まる"],
    "鋒後冷空氣影響": ["Post-frontal cool air", "前線通過後の寒気"],
    "冷空氣南下": ["Cold air moving south", "寒気南下"],
    "冷空氣北上": ["Cold air moving north", "寒気北上"],
    "偏南風回暖": ["Southerly warming", "南風で昇温"],
    "偏北風回暖": ["Northerly warming", "北風で昇温"],
    "回暖": ["Warming", "昇温"],
    "東北季風減弱、回暖": ["NE monsoon easing, warming", "北東季節風弱まり昇温"],
    "冷空氣減弱、回暖": ["Cold air easing, warming", "寒気弱まり昇温"],
    "鋒面接近": ["Front approaching", "前線接近"],
    "水氣偏多、有雨": ["Moist, rainy", "水蒸気が多く雨"],
    "高壓脊建立": ["Ridge building", "高気圧の尾根が張り出す"],
    "高壓脊建立、水氣偏多": ["Ridge building, moist", "高気圧の尾根が張り出し水蒸気多め"],
    "天氣穩定": ["Settled", "安定"],
    "沒有明顯天氣系統,局部短暫雨": ["No clear system, local showers", "目立ったシステムなし、局地的に一時雨"],
}


LANGS = ("en", "ja")


def places() -> dict[str, list[str]]:
    """內建的國外城市名:英文用英文名;日文在日本的城市用漢字,其他用英文名。"""
    return {zh: [en, zh if country == "日本" else en] for zh, en, country, *_ in cities.CITIES}


def bundle(lang: str) -> dict:
    """某一種語言的完整對照表(瀏覽器切換語言時才載入)。"""
    i = LANGS.index(lang)
    pick = lambda table: {k: v[i] for k, v in table.items()}
    templates = {
        k: (v[i] if isinstance(v, list) else pick(v)) for k, v in text.TEMPLATES.items()
    }
    # 同一個樣板在下雪、雨或雪的日子的說法:名稱後面加 ~s、~m,瀏覽器依中文原句寫的是雪還是雨來挑
    for k, v in list(templates.items()):
        if isinstance(v, str):
            for mark, form in (("~s", pt.SNOW), ("~m", pt.MIXED)):
                if pt.say(v, form, lang=lang) != v:
                    templates[k + mark] = pt.say(v, form, lang=lang)
    fixed = {**text.FIXED, **EXACT}
    varies = {zh: v for zh, v in fixed.items() if zh.startswith(text.VARIES)}
    return {
        "fx": {**pick(places()), **pick(pt.expand(varies)), **pick(text.MESSAGES), **pick(fixed)},
        "sys": pick(pt.expand(SYSTEMS)),
        "say": pick(pt.expand(text.SAY)),
        "adv": pick(pt.expand(text.ADVICE)),
        "t": templates,
        "wk": text.WEEKDAYS[lang],
        "ph": [[zh, v[i]] for zh, *v in text.PHRASES],
        "note": text.NOTE[lang],
        **grammar.bundle(lang, list(pt.expand(SYSTEMS))),
    }


def _dump(lang: str) -> str:
    return json.dumps(bundle(lang), ensure_ascii=False, separators=(",", ":"))


# 對照表的版本:內容一改,網址就跟著變,瀏覽器不會拿到舊的快取
VERSION = hashlib.sha1("".join(_dump(lang) for lang in LANGS).encode()).hexdigest()[:10]


def write_bundles(out: Path) -> list[Path]:
    """寫出 i18n-en.json 與 i18n-ja.json(和 index.html 放在同一個資料夾)。"""
    paths = []
    for lang in LANGS:
        path = Path(out) / f"i18n-{lang}.json"
        path.write_text(_dump(lang), encoding="utf-8")
        paths.append(path)
    return paths


I18N_JS = r"""
(function(){
const VER='__VER__';
const btns=[...document.querySelectorAll('#lang button[data-lang]')];
const note=document.getElementById('langnote');
const HAN=/[㐀-鿿]/,WZ='一二三四五六日',ORD='一二三四五六七八九';
const ATTRS=['data-tip','aria-label','title','placeholder','alt'];
const SKIP={SCRIPT:1,STYLE:1,TITLE:1,TEXTAREA:1};
const tn=new WeakMap(),an=new WeakMap(),cache={};
let lang='zh',L=null,obs=null,tsrc=null,tout=null;
try{const s=localStorage.getItem('lang');if(s==='en'||s==='ja')lang=s}catch(e){}
// ---- 小工具 ----
const F=(k,...a)=>L.t[k].replace(/\{(\d)\}/g,(_,i)=>a[i]);
const X=s=>L.fx[s];
const cap=s=>lang==='en'&&s?s[0].toUpperCase()+s.slice(1):s;
const DT=/(\d{1,2}\/\d{1,2})\(([一二三四五六日])\)/g;
const D=s=>s.replace(DT,(_,d,w)=>F('date',d,L.wk[WZ.indexOf(w)]));
const DL=s=>D(s).replace(/、/g,L.t.sep).replace(/\)–/g,')'+L.t.to);
const names=s=>s.split('、').map(x=>X(x)||x).join(L.t.sep);
const rg=s=>s.replace('~',L.t.til).replace('–',L.t.to);
// 降水的說法有三種:雨、雪、雨或雪(降水)。w 是原句裡的那個詞,決定用哪一版樣板
const W=(w,k,...a)=>{const v=k+(/水|或|雨雪/.test(w)?'~m':/雪/.test(w)?'~s':'');return F(L.t[v]?v:k,...a)};
const DIR='東北|東南|西北|西南|北|東|南|西',CF='中高|中低|高|中|低',DAY='\\d{1,2}\\/\\d{1,2}\\([一二三四五六日]\\)',N='-?[\\d.]+',WET='降雨|降雪|降水',AMT='雨量|降雪量|降水量',HAS='有雨或雪|有雨|有雪';
const R=(s,f)=>[new RegExp('^'+s+'$'),f];
// 天氣系統:整串都認得才翻(「東北季風減弱、回暖」本身含頓號,要先試兩段合起來)
function sys(t){const out=[];
 for(const step of t.split('→')){const p=step.trim().split('、'),row=[];
  for(let i=0;i<p.length;i++){const two=p[i]+'、'+p[i+1];
   if(i+1<p.length&&L.sys[two]){row.push(L.sys[two]);i++}else if(L.sys[p[i]])row.push(L.sys[p[i]]);else return null}
  out.push(row.join(L.t.sep))}
 return out.join(' → ')}
function say(t){const st=t.split(',接著').map(s=>s.split(';'));
 if(!st.every(a=>a.every(k=>L.say[k])))return null;
 return cap(st.map(a=>a.map(k=>L.say[k]).join(L.t.semi)).join(L.t.then))}
function adv(t){if(!t.endsWith('。'))return null;const p=t.slice(0,-1).split('、');
 if(!p.every(k=>L.adv[k]))return null;const v=p.map(k=>L.adv[k]);
 return lang==='en'?cap(v.join(', '))+'.':v.join('。')+'。'}
// 由前往後一段一段比對,中間用 seps 隔開;有一段認不得就整句不翻
function seq(s,rules,seps){let out='',rest=s;
 while(rest){let hit=false;
  for(const [re,f] of rules){const m=rest.match(re);if(m){const o=f(m);if(o==null)return null;out+=o;rest=rest.slice(m[0].length);hit=true;break}}
  if(!hit)return null;if(!rest)break;let ok=false;
  for(const [re,o] of seps){const m=rest.match(re);if(m){out+=typeof o==='function'?o():o;rest=rest.slice(m[0].length);ok=true;break}}
  if(!ok)return null}
 return out}
const S=(s,f)=>[new RegExp('^'+s),f];
const MODEL=[
 S('(\\S+?) (偏乾|偏濕),其餘模式一致;採多數意見,但降低信心',m=>F(m[2]==='偏乾'?'mdry':'mwet',names(m[1]))),
 S('分成兩派\\((\\S+?) ('+HAS+'),(\\S+?) 少[雨雪]+\\),還沒有定論',m=>W(m[2],'msplit',names(m[1]),names(m[3]))),
 S('都偏向([有少])(雨或雪|雨雪|雨|雪),但機率差距大',m=>W(m[2],m[1]==='有'?'mleanwet':'mleandry')),
 S('高溫 (\\S+) 最高、(\\S+) 最低,相差 (\\d+)°C',m=>F('mtemp',m[1],m[2],m[3])),
 S('各模式一致',()=>L.t.magree),S('只有一套模式,無法比較',()=>L.t.mone)];
const REASON=[
 S('('+DAY+'):',m=>D(m[1])+L.t.colon),
 S('成員的高溫分散\\(([^)]+)°C\\)',m=>F('rspread',rg(m[1]))),
 S('各模式高溫相差 (\\d+)°C',m=>F('rtgap',m[1])),
 S('各模式('+WET+')機率相差 (\\d+) 個百分點',m=>W(m[1],'rpgap',m[2])),
 S('下不下([雨雪]+)不明確\\((?:'+WET+')機率 (\\d+)%\\)',m=>W(m[1],'rpop',m[2])),
 S('預報時效較遠',()=>L.t.rfar),S('成員集中、各模式一致',()=>L.t.rtight2),S('成員集中',()=>L.t.rtight)];
const COLUMN=[S('可降水量 (\\d+) mm',m=>F('pwat',m[1])),S('K 指數 (-?\\d+)',m=>F('kidx',m[1])),S('CAPE (\\d+) J/kg',m=>F('cape',m[1]))];
function reasons(t){const o=seq(t,REASON,[[/^;/,()=>L.t.nsep],[/^、/,()=>L.t.sep],[/^/,'']]);
 return o&&cap(o.replace(/^(.*?: )([a-z])/,(_,a,b)=>a+(lang==='en'?b.toUpperCase():b)))}
const SPAN=DAY+'(?:–'+DAY+')?',SPANS=SPAN+'(?:、'+SPAN+')*';
const LEDE=[
 S('這一週分成 (\\d+) 段,天氣在 ('+SPANS+') 轉變。',m=>F('lede3',m[1],DL(m[2]))),
 S('這一週天氣型態變化不大:(.+?)。',m=>{const s=sys(m[1]);return s&&F('ledeflat',s)}),
 S('要注意 (.+?)。',m=>{const it=[...m[1].matchAll(new RegExp('('+SPANS+') 的([^、]+)','g'))];
  if(!it.length||it.map(x=>x[0]).join('、')!==m[1]||!it.every(x=>X(x[2])))return null;
  return F('watch',it.map(x=>F('watchitem',DL(x[1]),lang==='en'?X(x[2]).toLowerCase():X(x[2]))).join(L.t.sep))}),
 S('最沒把握的是 ('+DAY+')。',m=>F('weakest',D(m[1])))];
const dates=s=>!HAN.test(s.replace(DT,'').replace(/、/g,''));
function area(a){return L.t.area[a]||X(a)||null}
function island(t){if(!t.endsWith('。'))return null;const out=[];
 for(const p of t.slice(0,-1).split('。')){let m,o=null;
  if((m=p.match(/^(.+?) 各地都(有雨或雪|有雨|有雪)\((.+)\)$/))){const s=sys(m[3]);if(s)o=W(m[2],'allwet',DL(m[1]),s)}
  else if((m=p.match(/^(其餘幾天)?只有部分地區(有雨或雪|有雨|有雪):(.+?)(?:;(.+))?$/))){
   const parts=m[3].split(',').map(x=>{const k=x.match(/^(\S+) (.+)$/),a=k&&area(k[1]);return a?F('areaw',a,DL(k[2])):null});
   const rest=(m[4]?m[4].split(','):[]).map(x=>{const k=x.match(/^(.+?)(?:大致穩定|(雨雪|雨|雪)比較少)$/),a=k?k[1].split('、').map(area):[null];
    return a.includes(null)?null:W(k[2]||'',k[2]?'lesswet':'drystill',a.join(L.t.sep))});
   if(!parts.includes(null)&&!rest.includes(null)){const x=parts.join(L.t.semi);
    o=(m[1]?W(m[2],'restwet',x):cap(W(m[2],'somewet',x)))+(rest.length?(lang==='en'?'; ':'。')+rest.join(L.t.sep):'')}}
  else if((m=p.match(new RegExp('^(.+?) 各地(?:穩定|('+WET+')機率都不到五成)$'))))o=W(m[2]||'',m[2]?'allbelow':'alldry',DL(m[1]));
  if(o==null)return null;out.push(o)}
 return out.join(lang==='en'?'. ':'。')+L.t.end}
const ago=a=>a==='不到 1 小時前'?L.t.lt1h:F('agoh',a.match(/\d+/)[0]);
const RULES=[
 R('時段(['+ORD+'])(?:\\s+([\\d/()'+WZ+'–]+))?(?:\\s+(.+))?',m=>{const h=m[3]?sys(m[3]):'';if(h==null)return null;
  return F('period',ORD.indexOf(m[1])+1)+(m[2]?' '+DL(m[2]):'')+(h?' '+h:'')}),
 R('(.*?)\\s*·\\s*(今天|明天|接下來|最近一筆)\\s+(\\d+\\/\\d+)',m=>(X(m[1])||m[1])+' · '+X(m[2])+' '+m[3]),
 R('(今天|明天|接下來|最近一筆)\\s+(\\d+\\/\\d+)',m=>X(m[1])+' '+m[2]),
 R('背景動畫:(開|關)',m=>F('anim',L.t[m[1]==='開'?'on':'off'])),
 R('背景高度:(.+)',m=>L.t.band[m[1]]?F('alt',L.t.band[m[1]]):null),
 R('雷達時間\\s+(.*)',m=>F('radar',m[1])),
 R('有新的預報\\(更新於\\s+(.*)\\)',m=>F('newer',m[1])),
 R('(?:資料已 (\\d+) 小時沒有更新,內容可能過時。)?更新於 (.+?)(?:\\((不到 1 小時前|約 \\d+ 小時前)\\))?(?:,上次檢查 (.+)|(,剛才檢查失敗,稍後再試)|;重算沒有成功:(.*))?',
  m=>HAN.test(m[2])?null:(m[1]?F('stale',m[1]):'')+(m[3]?F('updated',m[2],ago(m[3])):F('updated0',m[2]))+(m[4]?F('checked',m[4]):m[5]?L.t.checkfail:m[6]!=null?F('renewfail',tr(m[6])||m[6]):'')),
 R('這個地點剛在你的瀏覽器裡用最新資料重算\\((.+?)\\)。其他地點仍是上面寫的更新時間;預報趨勢與校驗要等網站下次自動更新。',m=>F('renewed',m[1])),
 R('正在抓取 (.+) 的系集資料並分析。',m=>F('fetching',X(m[1])||m[1])),
 R('無法取得預報:(.*?)請再點一次這個地點重試。',m=>F('nofetch',X(m[1])||m[1])),
 R('找不到「(.+)」。臺灣請輸入.*',m=>F('miss',m[1])),
 R('(.+) 這次沒有加入比較:(.*)',m=>F('cmpmiss',names(m[1]),X(m[2])||m[2])),
 R('無法加入比較:(.*)',m=>F('cmpfail',X(m[1])||m[1])),
 R('這次沒能更新:(.+)。',m=>F('notupd',names(m[1]))),
 R('(?:全天)?('+WET+')(?:機率)?\\s*(\\d+%)',m=>W(m[1],'pop',m[2])),
 R('(\\d+ / \\d+)\\(雪 (\\d+ / \\d+) cm\\)',m=>F('amtsnow',...m.slice(1).map(a=>a.replace(/ /g,'\u00a0')))),
 R('信心度('+CF+')',m=>F('confis',X(m[1]))),
 R('(\\d+)\\(陣風\\s*(\\d+)\\)',m=>F('gust',m[1],m[2])),
 R('('+CF+')\\((\\d+)\\)',m=>F('confn',X(m[1]),m[2])),
 R('('+CF+')\\((\\d+)% 的成員\\)',m=>F('share',X(m[1]),m[2])),
 R('多半沒[雨雪]+,多則 ([\\d.]+ [cm]m)',m=>F('dry',m[1])),
 R('約 ([\\d.]+ [cm]m),多則 ([\\d.]+)',m=>F('about',m[1],m[2])),
 R('([AB])\\(主要\\)',m=>F('main',m[1])),
 R('('+HAS+'),(?:'+AMT+')約 (\\S+ [cm]m)',m=>F(m[1]==='有雪'?'snowsc':'wetsc',X(m[1]),rg(m[2]))),
 R('高溫只有約 (-?\\d+)°C',m=>F('cool',m[1])),
 R('高溫約 (-?\\d+)°C',m=>F('warm',m[1])),
 R('(.+?) 的預報正確',m=>F('right',names(m[1]))),
 R('(.+)。',m=>{const o=seq(m[1],MODEL,[[/^;/,()=>L.t.nsep]]);return o&&cap(o)+L.t.end}),
 R('(.+?),高溫 (\\S+?)(?:°C)?、低溫 (\\S+?)(?:°C)?,('+WET+')機率 (\\S+?)%?。',m=>{
  const w=m[1].split(/轉|、/);if(!w.every(X))return null;
  return W(m[4],'stage',w.map(X).join(m[1].includes('轉')?L.t.turn:L.t.sep),rg(m[2]),rg(m[3]),rg(m[5]))}),
 R('((?:\\S+ \\d+ 個成員、?)+)。每套系集的總權重相同.*',m=>F('mcount',m[1].split('、').map(x=>{const k=x.match(/^(\S+) (\d+)/);return F('members',k[1],k[2])}).join(L.t.sep))),
 R('氣溫已換算到這個地點的海拔 (-?\\d+) m。附近高低落差大時,山上和山下會差好幾度。',m=>F('elev',m[1])),
 R('預報取自最接近的模式格點\\((\\S+ \\S+?),格點間距約 25 公里,所以相鄰鄉鎮的結果會很接近\\),綜合 (\\d+) 個系集成員\\(同一批模式算了 \\d+ 次\\)的結果。',m=>F('grid',m[1],m[2])),
 R('(.+) 的日平均,系集中位數。',m=>F('dayavg',D(m[1]))),
 R('(這一週.+)',m=>{const o=seq(m[1],LEDE,[[/^/,'']]);return o&&o.trim()}),
 R('氣溫:白天高溫 (\\S+)°C,最暖 ('+DAY+')、最([涼冷]) ('+DAY+');最低溫出現在 ('+DAY+') 約 (-?\\d+)°C。',m=>F(m[3]==='冷'?'hltc':'hlt',rg(m[1]),D(m[2]),D(m[4]),D(m[5]),m[6])),
 R('明顯變化:(.+)\\(與前一天相比\\)。',m=>{const p=m[1].split('、').map(x=>{const k=x.match(new RegExp('^('+DAY+') (降|升) (\\d+)°C$'));return k?F(k[2]==='降'?'hldown':'hlup',D(k[1]),k[3]):null});
  return p.includes(null)?null:F('hlswing',p.join(L.t.sep))}),
 R('('+WET+'):(.+)。',m=>{const p=m[2].split(';').map(x=>{const k=x.match(/^(.+) (降.機率高|可能有[雨雪或]+|大致無[雨雪]+)$/);
   return k&&dates(k[1])?W(m[1],{降:'hlwet',可:'hlmaybe',大:'hldry'}[k[2][0]],DL(k[1])):null});
  return p.includes(null)?null:W(m[1],'hlrain',p.join(L.t.semi))}),
 R('(大雨或大雪|大雨|大雪)風險:日(?:'+AMT+')達 (?:50 mm|15 cm) 以上的機率 (.+)。',m=>dates(m[2].replace(/\(\d+%\)/g,''))?W(m[1],m[1]==='大雪'?'hlsnow':'hlheavy',DL(m[2])):null),
 R('強風:(.+) 風勢較大。',m=>dates(m[1])?F('hlwind',DL(m[1])):null),
 // 綜觀分析的表格與現況
 R('('+DIR+') (\\d+)',m=>L.t.dir[m[1]]+' '+m[2]),
 R('('+DIR+')→('+DIR+') (\\d+)',m=>L.t.dir[m[1]]+'→'+L.t.dir[m[2]]+' '+m[3]),
 R('無\\((\\d+)\\)',m=>F('jetnone',m[1])),
 R('上空 (\\d+)',m=>F('jetover',m[1])),
 R('(北|南) (\\d+)°(\\+?) (\\d+)',m=>L.t.dir[m[1]]+' '+m[2]+'°'+m[3]+' '+m[4]),
 R('(槽線過境|脊線上|槽前|槽後|平直|東風帶|型態不明)',m=>L.t.regime[m[1]]),
 R('(槽前|槽後)\\(槽在(西|東) (\\d+)°\\)',m=>F('trough',L.t.regime[m[1]],L.t.dir[m[2]],m[3])),
 R('(\\d+) 副高',m=>F('sth',m[1])),
 R('(-?\\d+)°C (\\d+)% ('+DIR+') (\\d+)',m=>m[1]+'°C '+m[2]+'% '+L.t.dir[m[3]]+' '+m[4]),
 R('海平面氣壓 (\\d+) hPa',m=>F('slp',m[1])),
 R('('+DIR+')風 (\\d+) m/s(?:,(-?\\d+)°C)?',m=>F('wind',L.t.dir[m[1]],m[2])+(m[3]?F('tdeg',m[3]):'')),
 R('(-?\\d+)°C、濕度 (\\d+)%(?:、('+DIR+')風 (\\d+) m/s)?',m=>F('trh',m[1],m[2])+(m[3]?L.t.sep+F('wind',L.t.dir[m[3]],m[4]):'')),
 R('濕度 (\\d+)%',m=>F('rh',m[1])),
 R('(槽線過境|脊線上|槽前|槽後|平直|東風帶|型態不明),高度 (\\d+) m',m=>F('z',L.t.regime[m[1]],m[2])),
 R('噴流軸在(?:(測站上空)|北方 (\\d+)°|南方 (\\d+)°),(\\d+) m/s',m=>F('jetat',m[1]?L.t.jetabove:m[2]?F('jetn',m[2]):F('jets',m[3]),m[4])),
 R('沒有噴流\\(最大 (\\d+) m/s\\)',m=>F('nojet',m[1])),
 R('隔天(上升|下降) (\\d+) hPa,(?:高壓增強|低壓或鋒面接近)',m=>F(m[1]==='上升'?'rise':'fall',m[2])),
 R('暖平流 ([+-]?[\\d.]+) °C/日,增溫並有利上升',m=>F('wadv',m[1])),
 R('冷平流 ([+-]?[\\d.]+) °C/日,降溫、氣流下沉',m=>F('cadv',m[1])),
 R('((?:可降水量|K 指數|CAPE).*)',m=>seq(m[1],COLUMN,[[/^、/,()=>L.t.sep]])),
 // 滑鼠移上去的說明(一行一行翻)
 R('('+DAY+') (凌晨|上午|下午|晚上)',m=>D(m[1])+' '+L.t.part[m[2]]),
 R('('+WET+')機率 (\\d+)%\\((\\d+) 小時內(?:下到|降水) ([\\d.]+) mm 以上\\)',m=>W(m[1],'tpop6',m[2],m[3],m[4])),
 R('下到 (\\d+) mm 以上\\(要撐傘\\)(\\d+)%、(\\d+) mm 以上\\((雨勢|雨雪)明顯\\)(\\d+)%',m=>W(m[4],'theavy',m[1],m[2],m[3],m[5])),
 R('('+AMT+')中位數 ([\\d.]+ [cm]m),偏多時 ([\\d.]+ [cm]m)',m=>F('tamt',L.t.amt[m[1]],m[2],m[3])),
 R('氣溫 ('+N+')°C\\(範圍 ([^)]+)\\)',m=>F('ttemp',m[1],rg(m[2]))),
 R('高溫 ('+N+')°C\\(10–90% 範圍 ([^)]+)\\)',m=>F('thi',m[1],rg(m[2]))),
 R('低溫 ('+N+')°C\\(範圍 ([^)]+)\\)',m=>F('tlo',m[1],rg(m[2]))),
 R('('+WET+')機率 (\\d+)%,('+AMT+')中位數 ([\\d.]+ [cm]m)、偏多時 ([\\d.]+ [cm]m)',m=>W(m[1],'tpopamt',m[2],L.t.amt[m[3]],m[4],m[5])),
 R('(高溫|低溫):中位數 ('+N+')°C,一半成員在 ([^,]+),八成在 (\\S+)',m=>F('tdist',L.t[m[1]==='高溫'?'hi':'lo'],m[2],rg(m[3]),rg(m[4]))),
 R('('+WET+')機率 (\\d+)%\\(日(?:'+AMT+')達 1 mm 的成員比例\\)',m=>W(m[1],'tpop1',m[2])),
 R('('+AMT+')中位數 ([\\d.]+) mm,一半成員在 ([\\d.]+)–([\\d.]+),偏多時 ([\\d.]+)',m=>F('tamtd',L.t.amt[m[1]],m[2],m[3],m[4],m[5])),
 R('(\\S+?),高溫 (-?\\d+)°C、低溫 (-?\\d+)°C',m=>X(m[1])?F('tsky',X(m[1]),m[2],m[3]):null),
 R('('+WET+')機率 (\\d+)%,信心度('+CF+')',m=>W(m[1],'tpopc',m[2],X(m[3]))),
 R('(.+?) ('+DAY+')',m=>(X(m[1])||m[1])+' '+D(m[2])),
 R('[^\\s、]+(?:、[^\\s、]+)+',m=>{const p=m[0].split('、');return p.every(X)?p.map(X).join(L.t.sep):null}),
];
// ---- 長句:句型表在對照檔裡(L.g),依「。」切成一句一句,每一句都要整句對上某個句型 ----
const RX={};
const ex=s=>s.replace(/\x01(\w+)\x01/g,(_,k)=>'(?:'+ex(L.alt[k])+')');
const rx=(k,s)=>RX[k]||(RX[k]=new RegExp(s));
function G(s,k){const rs=L.g&&L.g[k];if(!rs)return null;
 for(let i=0;i<rs.length;i++){const r=rs[i];if(r[3]&&!s.includes(r[3]))continue;
  const m=rx(k+i,'^(?:'+ex(r[0])+')$').exec(s);if(!m)continue;
  const v={};let ok=1;
  for(const n in r[1]){const x=m.groups[n];if(x===undefined)continue;const y=slot(r[1][n],x);if(y==null){ok=0;break}v[n]=y}
  if(ok)return fill(r[2],v)}
 return null}
function slot(t,s){const [k,a,b]=t.split(':');
 if(k==='g')return G(s,a);
 if(k==='gl'){const re=rx('@'+a+b,'^(?:'+ex(L.alt[a])+')(?='+b+'|$)'),o=[];
  while(s){const m=re.exec(s);if(!m)return null;const y=G(m[0],a);if(y==null)return null;o.push(y);s=s.slice(m[0].length);
   if(s){if(!s.startsWith(b))return null;s=s.slice(b.length)}}
  return o}
 if(k==='sys')return sys(s);
 if(k==='d'||k==='sp')return DL(s).replace(/到/g,L.t.to);
 if(k==='sps')return s.split('、').map(x=>DL(x).replace(/到/g,L.t.to));
 if(k==='r')return s==='–'?s:rg(s);
 if(k==='m')return names(s);
 return s}
const join=(a,j)=>j!=null?a.join(j):lang!=='en'?a.join('、'):a.length<3?a.join(' and '):a.slice(0,-1).join(', ')+' and '+a[a.length-1];
const fill=(t,v)=>t.replace(/\[([^\[\]]*)\]/g,(_,x)=>[...x.matchAll(/\{(\w+)/g)].every(m=>v[m[1]]!==undefined)?x:'')
 .replace(/\{(\w+)(?:\|([^}]*))?\}/g,(_,n,j)=>Array.isArray(v[n])?join(v[n],j):v[n]);
function para(t){const ss=t.match(/[^。]+(?:。|$)/g),o=[];if(!ss)return null;
 for(const s of ss){const x=G(s.trim(),'s');if(x==null)return null;o.push(cap(x))}
 return o.join(lang==='en'?' ':'')}
// 最後的備援:片語表(L.ph)能把整句的中文都換掉才採用,換不完就不翻,不會半中半英
function prose(t){let o=D(t),z=t.replace(DT,'');
 for(const [a,b] of L.ph||[])if(z.includes(a)){o=o.split(a).join(b);z=z.split(a).join(' ')}
 if(HAN.test(z))return null;
 return lang==='en'?o.replace(/、/g,', ').replace(/。(?!$)/g,'. ').replace(/。$/,'.').replace(/([,;:])(?=\S)/g,'$1 ').replace(/\s{2,}/g,' ').trim()
  :o.replace(/,/g,'、').replace(/;/g,'。').trim()}
function tr(t){
 let r=X(t);if(r!=null)return r;
 // 沒有漢字的(例如「≥5 mm 36%、≥15 mm 8%」):只換中文標點
 if(!t||!HAN.test(t))return /[、。]/.test(t)?t.replace(/、/g,L.t.sep).replace(/。$/,L.t.end).replace(/。/g,lang==='en'?'. ':'。'):null;
 if(t[0]===':'){r=tr(t.slice(1));return r!=null?L.t.colon+r:null}
 if((r=sys(t))||(r=say(t))||(r=adv(t))||(r=island(t))||(r=reasons(t)))return r;
 for(const [re,f] of RULES){const m=t.match(re);if(m){const o=f(m);if(o!=null)return o}}
 if(dates(t))return DL(t);
 r=para(t);return r!=null?r:prose(t)}
// ---- 套用到頁面:記住原文,切回中文時還原;頁面自己改過的內容當成新的原文 ----
function doText(n){const p=n.parentElement;if(!p||SKIP[p.tagName]||p.closest('#lang'))return;
 const v=n.nodeValue;let r=tn.get(n);if(!r||v!==r.o){r={s:v,o:v};tn.set(n,r)}
 let out=r.s;
 if(lang!=='zh'&&L){const t=r.s.trim();
  if(t.length===1&&WZ.includes(t)&&p.tagName==='SPAN'&&p.parentElement&&(p.parentElement.hasAttribute('data-rel')||p.parentElement.hasAttribute('data-day')))out=r.s.replace(t,L.wk[WZ.indexOf(t)]);
  else{const x=tr(t);if(x!=null)out=r.s.match(/^\s*/)[0]+x+r.s.match(/\s*$/)[0]}}
 r.o=out;if(v!==out)n.nodeValue=out}
function doAttr(el,a){const v=el.getAttribute(a);if(v==null||el.closest('#lang'))return;
 let m=an.get(el);if(!m){m={};an.set(el,m)}
 let r=m[a];if(!r||v!==r.o)r=m[a]={s:v,o:v};
 let out=r.s;
 if(lang!=='zh'&&L&&HAN.test(r.s))out=r.s.split('\n').map(l=>{const x=tr(l.trim());return x!=null?x:l}).join('\n');
 r.o=out;if(v!==out)el.setAttribute(a,out)}
function walk(root){
 if(root.nodeType===3)return doText(root);
 if(root.nodeType!==1||SKIP[root.tagName])return;
 const w=document.createTreeWalker(root,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);let n=root;
 do{if(n.nodeType===3)doText(n);else for(const a of ATTRS)if(n.hasAttribute(a))doAttr(n,a)}while((n=w.nextNode()))}
function doTitle(){const t=document.title;if(t!==tout)tsrc=t;let out=tsrc;
 if(lang!=='zh'&&L){out=tsrc.split('|').map(p=>{p=p.trim();let x=X(p);if(x)return x;
  const m=p.match(/^(.+) (\S+)$/);return m?(X(m[1])||m[1])+' '+(X(m[2])||m[2]):p}).join(' | ')}
 tout=out;if(t!==out)document.title=out}
function start(){if(obs)return;
 obs=new MutationObserver(recs=>{if(lang==='zh'||!L)return;
  for(const r of recs){if(r.type==='childList')r.addedNodes.forEach(walk);
   else if(r.type==='characterData')doText(r.target);else doAttr(r.target,r.attributeName)}
  doTitle();obs.takeRecords()});
 obs.observe(document.documentElement,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:ATTRS})}
function apply(){
 document.documentElement.lang=lang==='zh'?'zh-Hant':lang;
 btns.forEach(b=>b.setAttribute('aria-pressed',b.dataset.lang===lang));
 if(lang!=='zh'&&!L)return;
 if(note)note.hidden=true;
 walk(document.body);doTitle();if(obs)obs.takeRecords()}
function load(l){return cache[l]?Promise.resolve(cache[l]):fetch('i18n-'+l+'.json?v='+VER).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}).then(d=>cache[l]=d)}
function use(l){lang=l;try{localStorage.setItem('lang',l)}catch(e){}
 if(l==='zh'){L=null;apply();return}
 apply();
 load(l).then(d=>{if(lang!==l)return;L=d;start();apply()}).catch(()=>{if(lang!==l)return;
  lang='zh';L=null;try{localStorage.setItem('lang','zh')}catch(e){}apply();
  if(note){note.hidden=false;note.textContent=l==='en'?'Couldn’t load the English text. Please try again.':'日本語の表示データを読み込めませんでした。もう一度お試しください。'}})}
btns.forEach(b=>b.addEventListener('click',()=>use(b.dataset.lang)));
window.i18nApply=apply;
window.i18nLang=()=>lang;
addEventListener('hashchange',()=>setTimeout(apply,10));
if(lang!=='zh')use(lang);
})();
""".replace("__VER__", VERSION)
