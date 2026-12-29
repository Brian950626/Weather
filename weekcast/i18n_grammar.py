"""長篇文字的英文與日文句型:白話總結、綜觀分析、高空影響、注意事項、預報趨勢等。

這些句子是程式依天氣資料組出來的,數字、日期和片語每次都不同,沒辦法逐句列對照表。
所以這裡列的是「句型」:中文樣板裡用 {名稱=型別} 標出會變的地方,英文與日文樣板用
{名稱} 引用。翻譯時整句都要對得上某個句型才翻;對不上就保留中文,絕不半中半英。

中文樣板的寫法:

- {名稱=型別}:會變的地方。型別有
  n 數字、p 百分比、d 日期「12/14(日)」、sp 日期或日期區間、sps 好幾個日期區間(用頓號隔開)、
  r:單位 數值或範圍(例如 r:% 對到「75%」「70–85%」,沒有資料時的「–」也算)、
  m 模式名稱、mv「ECMWF 22 / GEFS 20」這類模式數值、ser「20% → 40% → 60%」這類序列、
  sys 天氣系統名稱、f 旗標(放在 [...] 裡,標記那一段有沒有出現)、
  g:片語表 從另一個表裡挑一句、gl:片語表:分隔符 用分隔符隔開的好幾句。
- [...]:可有可無的一段。英文、日文樣板裡的 [...] 只在裡面引用到的名稱都有出現時才保留。
- 英文、日文樣板裡的 {名稱|連接詞} 指定好幾句之間怎麼接;沒寫時英文用「A, B and C」,日文用「、」。

樣板只寫下雨、「變涼」的說法;下雪、雨或雪、很冷時的說法由 precip.variants 自動補上(見 bundle)。

樣板裡的文字和 weekcast 各模組產生的句子必須一字不差(含半形的逗號、括號與空格);
tests 裡有測試會用各種天氣情境產生句子,檢查每一句都翻得出來。
"""

from __future__ import annotations

import re

from . import precip

Entry = tuple[str, str, str]  # (中文樣板, 英文, 日文)

G: dict[str, list[Entry]] = {}

# --------------------------------------------------------------------------- #
# 共用的小片語
# --------------------------------------------------------------------------- #

G["dir"] = [
    ("東北", "northeast", "北東"), ("東南", "southeast", "南東"), ("西北", "northwest", "北西"), ("西南", "southwest", "南西"),
    ("北", "north", "北"), ("東", "east", "東"), ("南", "south", "南"), ("西", "west", "西"),
]
G["dirs"] = [("{a=gl:dir:轉}風", "{a|→} winds", "{a|→}の風"), ("風向不明風", "wind direction unclear", "風向きは不明")]
G["ns"] = [("北", "north", "北"), ("南", "south", "南")]
G["period"] = [("凌晨", "early hours", "未明"), ("上午", "morning", "午前"), ("下午", "afternoon", "午後"), ("晚上", "evening", "夜")]
G["regime"] = [
    ("槽線過境", "trough passing", "気圧の谷が通過"), ("脊線上", "under the ridge", "尾根の下"),
    ("槽前", "ahead of a trough", "気圧の谷の前面"), ("槽後", "behind a trough", "気圧の谷の後面"),
    ("平直", "flat flow", "ほぼ東西の流れ"), ("東風帶", "easterly flow", "東風帯"), ("型態不明", "pattern unclear", "型は不明"),
]
G["updown"] = [("上修", "up", "上方"), ("下修", "down", "下方")]

# --------------------------------------------------------------------------- #
# 白話總結(plain.py)
# --------------------------------------------------------------------------- #

G["rainw"] = [
    ("是地面會濕的小雨", "light rain that just wets the ground", "地面が濡れる程度の小雨"),
    ("是需要撐傘的雨", "umbrella-worthy rain", "傘が必要な雨"),
    ("雨勢明顯", "steady, noticeable rain", "はっきりとした雨"),
    ("是大雨", "heavy rain", "大雨"),
    ("是薄薄一層的小雪", "light snow leaving a thin layer", "うっすら積もる程度の小雪"),
    ("是會積起來的雪", "snow that settles", "積もる雪"),
    ("雪勢明顯", "steady, noticeable snow", "はっきりとした雪"),
    ("是大雪", "heavy snow", "大雪"),
    ("是不大的雨雪", "light rain or snow", "弱い雨か雪"),
    ("是需要撐傘的雨雪", "umbrella-worthy rain or snow", "傘が必要な雨か雪"),
    ("雨雪明顯", "steady, noticeable rain or snow", "はっきりとした雨か雪"),
    ("是很大的雨雪", "heavy rain or snow", "強い雨か雪"),
]
G["much"] = [("{n=n} 毫米", "{n} mm", "{n}ミリ"), ("{n=n} 公分", "{n} cm", "{n}センチ")]
G["pamount"] = [("{w=g:rainw}(約 {n=g:much})", "{w} (about {n})", "{w}(約{n})"), ("雨量很少", "very light rain", "ごく弱い雨")]
G["prain"] = [
    ("會下雨(機率 {p=p}),多半{a=g:pamount}[,雨多的話可能到 {x=g:much}]",
     "Rain is expected ({p} chance), mostly {a}[, possibly up to {x} on the wetter side]",
     "雨が降るでしょう(確率{p})。{a}が中心です[が、多い場合は{x}に達するおそれもあります]"),
    ("可能下雨(機率 {p=p}),有下的話多半{a=g:pamount}",
     "Rain is possible ({p} chance); if so, mostly {a}",
     "雨の可能性があります(確率{p})。降る場合は{a}が中心です"),
    ("大致不會下雨,但可能有短暫陣雨(機率 {p=p})",
     "Mostly dry, but a brief shower is possible ({p} chance)",
     "おおむね雨は降りませんが、一時的なにわか雨の可能性があります(確率{p})"),
    ("天氣晴朗", "Sunny", "晴れるでしょう"),
    ("多雲,不太會下雨", "Cloudy, but rain is unlikely", "曇りで、雨はほとんど降らないでしょう"),
    ("陰天,但不太會下雨", "Overcast, but rain is unlikely", "どんよりした曇り空ですが、雨はほとんど降らないでしょう"),
]
G["pwhen"] = [
    ("幾乎整天都可能下", "possibly on and off all day", "ほぼ一日中降る可能性があります"),
    ("主要在{w=gl:period:和}", "mainly in the {w}", "主に{w|と}に降りそうです"),
    ("比較可能在{w=g:period}", "most likely in the {w}", "{w}に降る可能性が比較的高いでしょう"),
]
G["cw"] = [("涼", "cooler", "低くなります"), ("冷", "colder", "低くなります"), ("暖", "warmer", "高くなります")]
G["help"] = [
    ("高空的低壓帶正好通過上空", "an upper-level trough (a band of low pressure aloft) is passing right overhead",
     "上空の気圧の谷がちょうど真上を通過する"),
    ("高空有一道低壓帶從西邊靠近,它前方的空氣會上升", "an upper-level trough is approaching from the west, and the air ahead of it rises",
     "上空の気圧の谷が西から近づき、その前面で空気が上昇する"),
    ("更高處的強風正把空氣往外抽,帶動下方空氣上升", "strong winds higher up are drawing air outward, pulling the air below upward",
     "さらに上空の強い風が空気を外へ吸い出し、下の空気を持ち上げる"),
    ("低空有較暖的空氣移入", "warmer air is moving in at low levels", "低い所に暖かい空気が流れ込む"),
    ("從低空到高空都很潮濕", "the air is moist from low to high levels", "低い所から高い所まで空気が湿っている"),
    ("低空風強又潮濕,迎風的山坡和海岸容易有雨", "low-level winds are strong and moist, so windward slopes and coasts catch rain easily",
     "低い所の風が強く湿っていて、風上の山の斜面や海岸で雨が降りやすい"),
]
G["block"] = [
    ("高空的低壓帶已經通過,後方的空氣下沉", "the upper-level trough has already passed and the air behind it is sinking",
     "上空の気圧の谷がすでに通過し、その後ろで空気が下降している"),
    ("高空是高壓,空氣下沉", "there is high pressure aloft, with sinking air", "上空が高気圧で、空気が下降している"),
    ("上空有副熱帶高壓,空氣下沉", "the subtropical high sits overhead, with sinking air", "上空を亜熱帯高気圧が覆い、空気が下降している"),
    ("更高處的空氣在堆積,往下壓", "air is piling up higher up and pressing down", "さらに上空で空気がたまり、下へ押し下げている"),
    ("空氣偏乾", "the air is rather dry", "空気が乾いている"),
    ("只有低空潮濕、高處乾燥,雲長不高", "only the low levels are moist and higher up is dry, which keeps clouds shallow",
     "湿っているのは低い所だけで上空は乾いており、雲が高く発達しない"),
]
G["wresult"] = [("雨下不太起來", "Rain will struggle to get going", "雨は降りにくいでしょう"), ("不太會下雨", "Rain is unlikely", "雨はほとんど降らないでしょう")]
G["wreason"] = [
    ("水氣只在低空、雲長不高", "the moisture is only at low levels, so clouds stay shallow", "水蒸気が低い所にしかなく雲が高く発達しない"),
    ("上升的力量不夠強", "the lift isn't strong enough", "空気を持ち上げる力が弱い"),
]
G["wres2"] = [("頂多有短暫陣雨", "at most there will be brief showers", "降っても一時的なにわか雨程度でしょう"), ("不太會下雨", "rain is unlikely", "雨はほとんど降らないでしょう")]
G["willmay"] = [("會", "is expected", "降る"), ("可能", "is possible", "降るかもしれない")]
G["seg"] = [
    ("會下雨,雨勢可能不小", "rain, possibly heavy", "雨、強く降るおそれあり"),
    ("會下雨,但雨量不大", "rain, though not much of it", "雨、ただし量は少なめ"),
    ("會下雨", "rain", "雨"),
    ("雲多、可能下雨", "cloudy with a chance of rain", "雲が多く雨の可能性あり"),
    ("天氣穩定、{s=g:segsky},{r=g:segshow}", "settled, {s}, {r}", "安定した天気で{s}、{r}"),
    ("{s=g:segsky},{r=g:segshow}", "{s}, {r}", "{s}、{r}"),
]
G["segsky"] = [("多雲到晴", "cloudy to sunny", "曇りから晴れ"), ("雲量偏多", "rather cloudy", "雲が多め")]
G["segshow"] = [("偶爾有短暫陣雨", "with an occasional brief shower", "ときどき一時的なにわか雨"), ("不太會下雨", "mostly dry", "雨はほとんど降らない")]
G["segchg"] = [(",而且明顯變涼", ", turning noticeably cooler", "、ぐっと涼しくなる"), (",氣溫回升", ", warming up again", "、気温は持ち直す")]
G["trange"] = [("{a=r:}", "{a}", "{a}")]
G["cause"] = [
    ("{d=d}前後有一道高空的低壓帶接近,是天氣轉壞的主因", "an upper-level trough approaching around {d} is the main reason the weather turns",
     "{d}前後に上空の気圧の谷が近づくことが、天気が崩れる主な原因です"),
    ("{d=d}有一波冷空氣從近地面移入,所以會變涼", "a wave of cold air moving in near the ground on {d} brings cooler weather",
     "{d}に地上付近へ寒気が流れ込むため、涼しくなります"),
    ("下雨的日子多半是低雲帶來的小雨,不是大範圍的強降雨", "most of the rain will be light rain from low clouds, not widespread heavy rain",
     "雨の日も多くは低い雲による弱い雨で、広い範囲の強い雨ではありません"),
    ("高空的空氣多半在下沉,所以天氣穩定", "the air aloft is mostly sinking, which keeps the weather settled", "上空は下降気流の日が多く、天気は安定します"),
    ("高空的空氣多半在下沉,所以多數日子天氣穩定", "the air aloft is mostly sinking, which keeps most days settled", "上空は下降気流の日が多く、多くの日は天気が安定します"),
]
G["wwatch"] = [
    ("{s=sps}雨勢可能較大", "heavier rain possible on {s}", "{s}は雨が強まるおそれがあります"),
    ("{s=sps}明顯變涼,記得加衣服", "noticeably cooler on {s}, so bring an extra layer", "{s}はぐっと涼しくなるので、上着を一枚お忘れなく"),
    ("{s=sps}很熱,注意防曬補水", "very hot on {s}: protect yourself from the sun and drink plenty of water", "{s}は暑くなるので、日焼け対策と水分補給を"),
    ("{s=sps}風大", "strong winds on {s}", "{s}は風が強いでしょう"),
    ("{s=sps}的預報還不確定,出門前再看一次", "the forecast for {s} is still uncertain, so check again before you go out",
     "{s}の予報はまだ不確かなので、出かける前にもう一度確認を"),
]

# --------------------------------------------------------------------------- #
# 綜觀分析:各時段的預報理由(briefing._rationale)
# --------------------------------------------------------------------------- #

G["r500"] = [
    (",在 588 線(5880 m)以內,下沉、穩定、偏暖", "; inside the 588 line (5880 m): sinking, stable and warm", "。588線(5880 m)の内側で、下降気流・安定・暖かめ"),
    (",在 588 線(5880 m)以內,下沉、偏暖", "; inside the 588 line (5880 m): sinking and warm", "。588線(5880 m)の内側で、下降気流・暖かめ"),
    (",槽前氣流上升、有利降雨", "; rising air ahead of the trough favours rain", "。気圧の谷の前面で上昇気流となり、雨が降りやすい"),
    (",槽前氣流上升,但不太會下雨", "; the air rises ahead of the trough, but rain is unlikely", "。気圧の谷の前面で上昇気流となるが、雨はほとんど降らない見込み"),
]
G["adv850"] = [
    (",暖平流({r=r:} °C/日),增溫並有利上升", ", warm advection ({r} °C/day): warming and favouring ascent", "、暖気移流({r} °C/日):昇温し上昇に有利"),
    (",冷平流({r=r:} °C/日),降溫、氣流下沉", ", cold advection ({r} °C/day): cooling, with sinking air", "、寒気移流({r} °C/日):降温・下降気流"),
    (",先暖平流、後轉冷平流,是鋒面通過的特徵", ", warm then cold advection — the signature of a front passing", "、暖気移流のあと寒気移流に転じる(前線通過の特徴)"),
    (",先冷平流、後轉暖平流,冷空氣過後氣溫回升", ", cold then warm advection — temperatures recover once the cold air has passed", "、寒気移流のあと暖気移流に転じる(寒気が抜けて気温が戻る)"),
    (",偏暖平流(最大 {v=n} °C/日)", ", weak warm advection (up to {v} °C/day)", "、弱い暖気移流(最大{v} °C/日)"),
    (",偏冷平流(最強 {v=n} °C/日)", ", weak cold advection (strongest {v} °C/day)", "、弱い寒気移流(最強{v} °C/日)"),
    (",溫度平流不明顯", ", little temperature advection", "、温度移流は目立たない"),
]
G["shift850"] = [
    (";925 hPa 在 {d=d} 由{a=g:dir}風轉{b=g:dir}風(低層鋒面通過)[,之後降溫 {c=n}°C]",
     "; at 925 hPa the wind turns from {a} to {b} on {d} (a low-level front passing)[, then cools {c}°C]",
     "。925 hPa では{d}に{a}の風から{b}の風に変わる(下層の前線が通過)[。その後{c}°C下がる]"),
]
G["where"] = [("測站上空", "overhead", "真上"), ("正上方", "directly overhead", "真上"), ("{n=g:ns}方 {deg=n}°", "{deg}° to the {n}", "{n}へ{deg}°")]
G["jet250"] = [
    ("噴流軸最近時在{w=g:where},最大風速 {s=r: m/s}", "jet axis at its closest {w}, max wind {s}", "ジェット軸は最も近いときで{w}、最大風速{s}"),
    ("附近沒有噴流(250 hPa 風速不到 30 m/s)", "no jet nearby (250 hPa winds below 30 m/s)", "近くにジェット気流はない(250 hPa の風速30 m/s未満)"),
]
G["div250"] = [
    (",高層輻散,有利下方空氣上升", "; upper-level divergence favours rising air below", "。上層発散で下の空気が上昇しやすい"),
    (",高層輻合,不利上升", "; upper-level convergence works against ascent", "。上層収束で上昇しにくい"),
    (",高層輻散與輻合交替", "; upper-level divergence and convergence alternate", "。上層の発散と収束が交互に現れる"),
    (",高層輻散不明顯", "; no clear upper-level divergence", "。上層発散は目立たない"),
]
G["unst"] = [
    (",大氣不穩定、可能有雷雨", "; the atmosphere is unstable, so thunderstorms are possible", "。大気が不安定で雷雨の可能性"),
    (",大氣不穩定,但不太會下雨", "; the atmosphere is unstable, but rain is unlikely", "。大気は不安定だが、雨はほとんど降らない見込み"),
    (",不穩定度不高,以層狀或地形性降雨為主", "; instability is low, so rain would be mainly stratiform or orographic", "。不安定度は低く、層状性または地形性の雨が主体"),
    (",不穩定度不高", "; instability is low", "。不安定度は低い"),
]

# --------------------------------------------------------------------------- #
# 注意事項(briefing.hazards)、接下來要觀察什麼(briefing.watch_points)
# --------------------------------------------------------------------------- #

G["dpct"] = [("{d=d} {p=p}", "{d} {p}", "{d} {p}")]
G["drop"] = [
    ("{d=d} 高溫比前一天降 {n=n}°C", "{d}: highs {n}°C lower than the day before", "{d}:最高気温が前日より{n}°C低い"),
    ("{d=d} 鋒面通過後低層一天內降溫 {n=n}°C", "{d}: the low levels cool {n}°C within a day after the front passes", "{d}:前線通過後、下層が1日で{n}°C下がる"),
]
G["when500"] = [("{d=d} 當天", "on {d}", "{d}"), ("{a=d} 到 {b=d} 之間", "between {a} and {b}", "{a}〜{b}の間")]

# --------------------------------------------------------------------------- #
# 高空對地面的影響(report.upper_impact)、不確定性、預報趨勢、天氣型態的轉變
# --------------------------------------------------------------------------- #

G["nsw"] = [("偏南風", "southerly", "南寄り"), ("偏北風", "northerly", "北寄り")]
G["pass500"] = [(" {d=d} 過境", "passes over on {d}", "{d}に通過"), ("在 {a=d} 到 {b=d} 之間通過", "passes between {a} and {b}", "{a}〜{b}の間に通過")]
G["moist"] = [("深厚", "deep", "深い層まで豊富"), ("淺層", "shallow", "下層のみ"), ("乾燥", "dry", "乏しい"), ("中等", "moderate", "中程度"), ("不明", "unknown", "不明")]
G["thunder"] = [(",且大氣不穩定,可能有雷雨", "; the atmosphere is also unstable, so thunderstorms are possible", "。大気も不安定で雷雨の可能性")]
G["verdict"] = [
    ("有舉升,但水氣只在低層、中層乾燥,降雨以淺層為主、雨量有限",
     "lift is present, but moisture is confined to low levels and the mid-levels are dry, so rain would be shallow and limited",
     "上昇の条件はあるが水蒸気は下層のみで中層は乾燥、雨は浅く量は限られる"),
    ("有舉升,但水氣只在低層、中層乾燥,不太會下雨",
     "lift is present, but moisture is confined to low levels and the mid-levels are dry, so rain is unlikely",
     "上昇の条件はあるが水蒸気は下層のみで中層は乾燥、雨はほとんど降らない見込み"),
    ("有舉升,但水氣只在低層、中層乾燥", "lift is present, but moisture is confined to low levels and the mid-levels are dry",
     "上昇の条件はあるが水蒸気は下層のみで中層は乾燥"),
    ("水氣只在低層、中層乾燥", "moisture is confined to low levels and the mid-levels are dry", "水蒸気は下層のみで中層は乾燥"),
    ("水氣只在低層、中層乾燥,若有雨是低雲的淺層降雨,雨量有限",
     "moisture is confined to low levels and the mid-levels are dry, so any rain would be light, shallow rain from low clouds",
     "水蒸気は下層のみで中層は乾燥、降っても低い雲からの浅い雨で量は限られる"),
    ("有舉升但水氣不足,以雲量增加為主", "lift is present but moisture is lacking, so mainly more cloud", "上昇の条件はあるが水蒸気が足りず、主に雲が増える程度"),
    ("高空不利上升、水氣不足,天氣穩定", "the upper levels suppress ascent and moisture is lacking: stable weather", "上空は上昇に不利で水蒸気も足りず、天気は安定"),
    ("高空不利上升、水氣不足", "the upper levels suppress ascent and moisture is lacking", "上空は上昇に不利で水蒸気も足りない"),
    ("舉升與深厚水氣俱備,有利系統性降雨[{t=g:thunder}]", "lift and deep moisture are both present, favouring organised rain[{t}]",
     "上昇の条件と深い水蒸気がそろい、まとまった雨になりやすい[{t}]"),
    ("有舉升條件、水氣{m=g:moist},有降雨機會[{t=g:thunder}]", "lift is present with {m} moisture, so rain is possible[{t}]",
     "上昇の条件があり水蒸気は{m}、雨の可能性あり[{t}]"),
    ("水氣深厚且大氣不穩定,不需明顯舉升也容易有對流性陣雨或雷雨",
     "deep moisture and an unstable atmosphere make convective showers or thunderstorms likely even without much lift",
     "深い水蒸気と不安定な大気で、目立った上昇がなくても対流性のにわか雨や雷雨が起きやすい"),
    ("水氣充足但高空不利上升,降雨不易發展", "there is plenty of moisture, but the upper levels suppress ascent, so rain struggles to develop",
     "水蒸気は十分だが上空が上昇に不利で、雨は発達しにくい"),
    ("高空不利上升運動,天氣穩定", "the upper levels suppress rising motion: stable weather", "上空は上昇運動に不利で、天気は安定"),
    ("高空不利上升運動", "the upper levels suppress rising motion", "上空は上昇運動に不利"),
    ("舉升與抑制因素並存、互相抵銷", "lifting and suppressing factors coexist and cancel out", "上昇を促す要因と抑える要因が併存し、打ち消し合う"),
    ("高空沒有明顯的舉升或下沉", "no clear lift or subsidence aloft", "上空に目立った上昇も下降もない"),
]
G["lift"] = [
    ("500 hPa 槽線過境", "500 hPa trough passing", "500 hPa 気圧の谷が通過"),
    ("500 hPa 槽前(槽線在西方 {n=n}°)", "ahead of the 500 hPa trough ({n}° to the west)", "500 hPa 気圧の谷の前面(谷は西へ{n}°)"),
    ("500 hPa 槽後", "behind the 500 hPa trough", "500 hPa 気圧の谷の後面"),
    ("500 hPa 脊線上", "500 hPa ridge overhead", "500 hPa 尾根の下"),
    ("副熱帶高壓籠罩", "under the subtropical high", "亜熱帯高気圧に覆われる"),
    ("250 hPa 高層輻散", "250 hPa divergence", "250 hPa 上層発散"),
    ("250 hPa 高層輻合", "250 hPa convergence", "250 hPa 上層収束"),
    ("850 hPa 暖平流", "850 hPa warm advection", "850 hPa 暖気移流"),
    ("850 hPa 冷平流", "850 hPa cold advection", "850 hPa 寒気移流"),
    ("925 hPa 低層鋒面通過", "925 hPa low-level front passing", "925 hPa 下層前線の通過"),
]
G["vsens"] = [
    (";但系集降雨機率只有 {p=p},留意之後上修", "; but the ensemble rain chance is only {p} — watch for upward revisions",
     "。ただしアンサンブルの降水確率は{p}にとどまり、今後の上方修正に注意"),
    (";但系集降雨機率只有 {p=p},高空條件比系集的降雨預報樂觀,以系集為準",
     "; but the ensemble rain chance is only {p}: the upper air looks wetter than the ensemble, so go with the ensemble",
     "。ただしアンサンブルの降水確率は{p}のみ。上空の条件は予報より雨寄りだが、アンサンブルを優先"),
    (";與系集降雨機率 {p=p} 一致", "; consistent with the ensemble rain chance of {p}", "。アンサンブルの降水確率{p}と整合"),
    (";系集降雨機率卻有 {p=p},雨主要由這裡看不到的低層或地形因素造成",
     "; yet the ensemble rain chance is {p}, so the rain comes mainly from low-level or terrain effects not seen here",
     "。それでもアンサンブルの降水確率は{p}あり、雨は主にここでは見えない下層や地形の要因による"),
    (";降雨機率雖有 {p=p},雨量不大(中位數 {n=r: mm})", "; although the rain chance is {p}, amounts are small (median {n})",
     "。降水確率は{p}あるが、雨量は少ない(中央値{n})"),
    (";降雪機率雖有 {p=p},雪量不大(中位數 {n=r: cm})", "; although the snow chance is {p}, amounts are small (median {n})",
     "。降水確率は{p}あるが、雪の量は少ない(中央値{n})"),
    (";但系集降雨機率 {p=p}、中位數 {n=r: mm},比高空條件看起來更容易下雨,以系集為準",
     "; but the ensemble gives a {p} rain chance and a median of {n}: wetter than the upper air suggests, so go with the ensemble",
     "。ただしアンサンブルの降水確率は{p}、中央値は{n}で、上空の条件から見るより降りやすい。アンサンブルを優先"),
    (";但系集降雪機率 {p=p}、中位數 {n=r: cm},比高空條件看起來更容易下雪,以系集為準",
     "; but the ensemble gives a {p} snow chance and a median of {n}: snowier than the upper air suggests, so go with the ensemble",
     "。ただしアンサンブルの降水確率は{p}、降雪量の中央値は{n}で、上空の条件から見るより降りやすい。アンサンブルを優先"),
    (";但系集降雨機率 {p=p},雨應來自低層或地形,高空並不支持",
     "; but the ensemble rain chance is {p}, so the rain must come from low-level or terrain effects — the upper air doesn't support it",
     "。ただしアンサンブルの降水確率は{p}で、雨は下層や地形によるもの。上空の条件は支持していない"),
    (";與系集少雨一致", "; consistent with the ensemble's low rain chance", "。アンサンブルの少雨傾向と整合"),
]
G["shiftwhen"] = [
    (" {a=n} 時到 {b=n} 時之間", " between {a}:00 and {b}:00", "{a}時〜{b}時の間に"),
    ("前一天 {a=n} 時到當天 {b=n} 時之間", " between {a}:00 the day before and {b}:00", "前日{a}時〜当日{b}時の間に"),
]
G["unc"] = [
    ("成員分成兩群:{a=p} 高溫約 {x=n}°C、{b=p} 約 {y=n}°C", "members split into two groups: {a} with highs near {x}°C and {b} near {y}°C",
     "メンバーが2群に分かれる:{a}は最高気温約{x}°C、{b}は約{y}°C"),
    ("各模式高溫中位數 {v=mv}°C", "model median highs {v}°C", "各モデルの最高気温中央値 {v}°C"),
    ("各模式降雨機率 {v=mv}", "model rain chances {v}", "各モデルの降水確率 {v}"),
    ("成員離散度大(高溫 {t=r:°C}、降雨機率 {p=p})", "wide member spread (highs {t}, rain chance {p})",
     "メンバーのばらつきが大きい(最高気温{t}、降水確率{p})"),
]
G["incdec"] = [("提高", "up", "上昇"), ("降低", "down", "低下")]
G["twhat"] = [("降雨機率", "rain chance", "降水確率"), ("高溫", "highs", "最高気温")]
G["cmpbit"] = [
    ("高溫{u=g:updown} {n=n}°C", "highs revised {u} {n}°C", "最高気温を{n}°C{u}修正"),
    ("降雨機率{u=g:incdec} {n=n} 個百分點", "rain chance {u} {n} percentage points", "降水確率が{n}ポイント{u}"),
]
G["cmp"] = [
    ("{b=gl:cmpbit:、}", "{b|, }", "{b|、}"),
    ("{w=g:twhat}來回擺盪({s=ser}),模式還沒有定論", "{w} swinging back and forth ({s}): the models haven't settled yet",
     "{w}が行ったり来たり({s})、モデルの見解はまだ定まらない"),
    ("{w=g:twhat}連續 {k=n} 次{u=g:updown}({s=ser}),修正方向一致、趨勢較可信",
     "{w} revised {u} {k} times in a row ({s}): a consistent trend, so more trustworthy",
     "{w}が{k}回連続で{u}修正({s})、修正の方向がそろっており傾向は比較的信頼できる"),
]
G["lowwarn"] = [("留意熱帶系統或颱風", "watch for a tropical system or typhoon", "熱帯低気圧や台風に注意"), ("留意強低壓", "watch for a deep low", "発達した低気圧に注意")]
G["sig"] = [
    ("氣壓一天下降 {n=n} hPa,低壓或鋒面接近", "pressure falls {n} hPa in a day: a low or front approaching", "気圧が1日で{n} hPa下降、低気圧または前線が接近"),
    ("氣壓一天上升 {n=n} hPa,高壓增強", "pressure rises {n} hPa in a day: high pressure building", "気圧が1日で{n} hPa上昇、高気圧が強まる"),
    ("850 hPa 降溫 {n=n}°C,冷空氣移入", "850 hPa cools {n}°C: cold air moving in", "850 hPa が{n}°C下降、寒気が流入"),
    ("850 hPa 升溫 {n=n}°C,暖空氣移入", "850 hPa warms {n}°C: warm air moving in", "850 hPa が{n}°C上昇、暖気が流入"),
    ("500 hPa 高度下降 {n=n} m,高空槽接近,天氣轉不穩定", "500 hPa heights fall {n} m: an upper trough approaching, turning unsettled",
     "500 hPa 高度が{n} m低下、上空の気圧の谷が接近し天気は不安定に"),
    ("500 hPa 高度上升 {n=n} m,高空脊建立,天氣趨於穩定", "500 hPa heights rise {n} m: an upper ridge building, turning settled",
     "500 hPa 高度が{n} m上昇、上空の尾根が張り出し天気は安定へ"),
    ("500 hPa 高度下降 {n=n} m,高空槽接近", "500 hPa heights fall {n} m: an upper trough approaching", "500 hPa 高度が{n} m低下、上空の気圧の谷が接近"),
    ("500 hPa 高度上升 {n=n} m,高空脊建立", "500 hPa heights rise {n} m: an upper ridge building", "500 hPa 高度が{n} m上昇、上空の尾根が張り出す"),
    ("{p=p} 的成員氣壓低於 {n=n} hPa,{w=g:lowwarn}", "{p} of members drop below {n} hPa: {w}", "{p}のメンバーで気圧が{n} hPaを下回る。{w}"),
]

# --------------------------------------------------------------------------- #
# 整句(一段文字先依「。」切開,每一句都要對上這裡的某個句型)
# --------------------------------------------------------------------------- #

G["s"] = [
    # ---- 白話總結:每天的天氣與原因 ----
    ("{r=g:prain}[,{w=g:pwhen}];白天約 {hi=n} 度、清晨約 {lo=n} 度[,比前一天{c=g:cw} {dt=n} 度]。",
     "{r}[, {w}]. Daytime around {hi}°C, early morning around {lo}°C[, {dt}°C {c} than the day before].",
     "{r}[。{w}]。日中は約{hi}度、朝は約{lo}度[で、前日より{dt}度{c}]。"),
    ("會下雨,是因為{h=gl:help:;}。", "Rain is expected because {h|; }.", "{h|うえ、}ため、雨が降るでしょう。"),
    ("低空有足夠的水氣成雲下雨。", "There is enough moisture at low levels to form clouds and rain.", "低い所に雲を作り雨を降らせるだけの水蒸気があります。"),
    ("不過{b=gl:block:;},所以雨不會太大,也不容易有雷雨。", "However, {b|; }, so the rain won't be heavy and thunderstorms are unlikely.",
     "ただし、{b|うえ、}ため、雨はそれほど強くならず、雷雨も起きにくいでしょう。"),
    ("不過{b=gl:block:;},所以雨不會太大。", "However, {b|; }, so the rain won't be heavy.", "ただし、{b|うえ、}ため、雨はそれほど強くならないでしょう。"),
    ("不過{b=gl:block:;},多少會抑制雨勢。", "However, {b|; }, which should hold the rain back somewhat.", "ただし、{b|うえ、}ため、雨はいくらか抑えられるでしょう。"),
    ("有機會下雨,因為{h=gl:help:;};但{b=gl:block:;},所以不一定下得起來。", "Rain is possible because {h|; }; but {b|; }, so it may not actually rain.",
     "{h|うえ、}ため、雨の可能性があります。ただし、{b|うえ、}ため、実際に降るとは限りません。"),
    ("有機會下雨,因為{h=gl:help:;}。", "Rain is possible because {h|; }.", "{h|うえ、}ため、雨の可能性があります。"),
    ("低空有一些水氣,可能飄點雨[;但{b=gl:block:;},雨下不大]。",
     "There is some moisture at low levels, so a few drops are possible[; but {b|; }, so any rain will be light].",
     "低い所に水蒸気が少しあり、小雨がぱらつくかもしれません[。ただし、{b|うえ、}ため、雨は強くならないでしょう]。"),
    ("{r=g:wresult},因為{b=gl:block:;},雲不容易發展。", "{r} because {b|; }, which keeps clouds from developing.",
     "{b|うえ、}ため雲が発達しにくく、{r}。"),
    ("雖然{h=gl:help:;},但還不足以下雨。", "{h|; }, but that isn't enough to produce rain.", "{h|うえ、}ものの、雨を降らせるほどではありません。"),
    ("雖然{h=gl:help:;},但頂多有短暫陣雨。", "{h|; }, but at most there will be brief showers.", "{h|うえ、}ものの、降っても一時的なにわか雨程度でしょう。"),
    ("雖然{h=gl:help:;},但{y=g:wreason},所以{r=g:wres2}。", "{h|; }, but {y}, so {r}.", "{h|うえ、}ものの、{y}ため、{r}。"),
    ("高空沒有明顯的天氣系統,天氣平穩。", "There is no clear weather system aloft, so conditions stay calm.", "上空に目立った気象システムがなく、穏やかな天気でしょう。"),
    ("高空沒有明顯的天氣系統,頂多有短暫陣雨。", "There is no clear weather system aloft, with brief showers at most.", "上空に目立った気象システムがなく、降っても一時的なにわか雨程度でしょう。"),
    ("大氣不穩定,下雨時可能伴隨打雷。", "The atmosphere is unstable, so rain may come with thunder.", "大気が不安定で、雨の際は雷を伴うおそれがあります。"),
    ("靠近地面有一波冷空氣移入,所以氣溫下降。", "A wave of cold air is moving in near the ground, so temperatures drop.", "地上付近に寒気が流れ込むため、気温が下がります。"),
    ("低空有較冷的空氣移入。", "Colder air is moving in at low levels.", "低い所に冷たい空気が流れ込みます。"),
    # ---- 白話總結:整週 ----
    ("未來一週天氣穩定,幾乎不會下雨。", "A settled week ahead, with almost no rain.", "この先1週間は安定した天気で、雨はほとんど降らないでしょう。"),
    ("未來一週大致穩定,只有{s=sps}可能有短暫陣雨。", "Mostly settled this week; brief showers are possible only on {s}.",
     "この先1週間はおおむね安定し、一時的なにわか雨の可能性があるのは{s}だけでしょう。"),
    ("未來一週頂多有短暫陣雨。", "Brief showers at most in the week ahead.", "この先1週間は、降っても一時的なにわか雨程度でしょう。"),
    ("未來一週幾乎天天都會下雨。", "Rain almost every day in the week ahead.", "この先1週間はほぼ毎日雨が降るでしょう。"),
    ("未來一週前好後壞:前面幾天穩定,{d=d}起轉為有雨。", "Fine first, then wet: settled for the first few days, turning rainy from {d}.",
     "前半は安定、後半は崩れる見込み:はじめの数日は安定し、{d}から雨になるでしょう。"),
    ("未來一週前好後壞:前面幾天穩定,{d=d}起可能下雨。", "Fine first, then less settled: settled for the first few days, with rain possible from {d}.",
     "前半は安定、後半はやや崩れる見込み:はじめの数日は安定し、{d}から雨の可能性があります。"),
    ("未來一週前壞後好:前面幾天可能下雨,{d=d}起轉為穩定。", "Less settled first, then fine: rain is possible for the first few days, settling down from {d}.",
     "前半はやや不安定、後半は回復の見込み:はじめの数日は雨の可能性があり、{d}から安定するでしょう。"),
    ("未來一週前壞後好:前面幾天有雨,{d=d}起轉為穩定。", "Wet first, then fine: rain for the first few days, settling down from {d}.",
     "前半は雨、後半は回復の見込み:はじめの数日は雨で、{d}から安定するでしょう。"),
    ("未來一週前好後壞:前面幾天頂多有短暫陣雨,{d=d}起轉為有雨。", "Drier first, then wet: brief showers at most for the first few days, turning rainy from {d}.",
     "前半は雨が少なく、後半は崩れる見込み:はじめの数日は降っても一時的なにわか雨程度で、{d}から雨になるでしょう。"),
    ("未來一週前好後壞:前面幾天頂多有短暫陣雨,{d=d}起可能下雨。", "Drier first, then less settled: brief showers at most for the first few days, with rain possible from {d}.",
     "前半は雨が少なく、後半はやや崩れる見込み:はじめの数日は降っても一時的なにわか雨程度で、{d}から雨の可能性があります。"),
    ("未來一週前壞後好:前面幾天可能下雨,{d=d}起頂多有短暫陣雨。", "Less settled first, then drier: rain is possible for the first few days, then brief showers at most from {d}.",
     "前半はやや不安定、後半は回復の見込み:はじめの数日は雨の可能性があり、{d}からは降っても一時的なにわか雨程度でしょう。"),
    ("未來一週前壞後好:前面幾天有雨,{d=d}起頂多有短暫陣雨。", "Wet first, then drier: rain for the first few days, then brief showers at most from {d}.",
     "前半は雨、後半は回復の見込み:はじめの数日は雨で、{d}からは降っても一時的なにわか雨程度でしょう。"),
    ("未來一週天氣都不穩定,{s=sps}最容易下雨。", "Unsettled all week; rain is most likely on {s}.", "この先1週間は不安定な天気が続き、特に{s}は雨が降りやすいでしょう。"),
    ("未來一週天氣都不太穩定,每天都可能下雨。", "Somewhat unsettled all week, with a chance of rain every day.", "この先1週間はやや不安定で、毎日雨の可能性があります。"),
    ("未來一週大致穩定,只有{s=sps}{x=g:willmay}下雨。", "Mostly settled this week; rain {x} only on {s}.", "この先1週間はおおむね安定し、雨が{x}のは{s}だけでしょう。"),
    ("未來一週只有{s=sps}{x=g:willmay}下雨,其他日子頂多有短暫陣雨。", "Rain {x} only on {s} this week, with brief showers at most on the other days.",
     "この先1週間で雨が{x}のは{s}だけで、ほかの日は降っても一時的なにわか雨程度でしょう。"),
    ("未來一週多雨,只有{s=sps}雨比較少。", "A wet week, with less rain only on {s}.", "この先1週間は雨が多く、雨が比較的少ないのは{s}だけでしょう。"),
    ("未來一週多雨,只有{s=sps}比較穩定。", "A wet week, with only {s} more settled.", "この先1週間は雨が多く、比較的安定するのは{s}だけでしょう。"),
    ("[{nx=f}接著 ]{s=sp}{w=g:seg}[{c=g:segchg}],白天約 {t=g:trange} 度。", "[{nx}Then ]{s}: {w}[{c}]; daytime highs around {t}°C.",
     "[{nx}続いて]{s}:{w}[{c}]。日中は約{t}度。"),
    ("原因:{n=gl:cause:;}。", "Why: {n|; }.", "理由:{n|。}。"),
    ("要注意:{w=gl:wwatch:;}。", "Watch for: {w|; }.", "注意:{w|。}。"),
    ("{w=gl:wwatch:;}。", "{w|; }.", "{w|。}。"),
    # ---- 綜觀分析:各時段的預報理由 ----
    ("{r=gl:regime:、}[(槽線在西方 {tr=r:°})][,高度 {h=r: m}][{x=g:r500}]。", "{r|, }[ (trough {tr} to the west)][, heights {h}][{x}].",
     "{r|・}[(気圧の谷は西へ{tr})][、高度{h}][{x}]。"),
    ("溫度 {t=r:°C},{w=g:dirs}[{a=g:adv850}][{s=gl:shift850:}]。", "Temperature {t}, {w}[{a}][{s|}].", "気温{t}、{w}[{a}][{s|}]。"),
    ("{j=g:jet250}[{v=g:div250}]。", "{j}[{v}].", "{j}[{v}]。"),
    ("850 hPa 濕度 {a=r:%}、700 hPa {b=r:%}[,可降水量 {p=r: mm}][{rich=f}(整層水氣充沛)][;K 指數 {k=r:}][、CAPE 最大 {c=n} J/kg][{u=g:unst}]。",
     "RH {a} at 850 hPa and {b} at 700 hPa[, precipitable water {p}][{rich} (plenty of moisture through the column)][; K-index {k}][, max CAPE {c} J/kg][{u}].",
     "湿度は850 hPaで{a}、700 hPaで{b}[、可降水量{p}][{rich}(気柱全体が湿潤)][。K指数{k}][、CAPE最大{c} J/kg][{u}]。"),
    # ---- 注意事項 ----
    ("日雨量達 50 mm 以上的機率:{x=gl:dpct:、}。", "Chance of 50 mm or more in a day: {x|, }.", "日降水量50 mm以上の確率:{x|、}。"),
    ("日降雪量達 15 cm 以上的機率:{x=gl:dpct:、}。", "Chance of 15 cm of snow or more in a day: {x|, }.", "日降雪量15 cm以上の確率:{x|、}。"),
    ("偏多的情況下日降雪量可達 {n=n} cm({d=d})。", "On the snowier side, daily snowfall could reach {n} cm ({d}).", "多めの場合は日降雪量{n} cmに達するおそれ({d})。"),
    ("留意積雪與路面結冰,交通可能受影響。", "Watch for snow cover and icy roads; travel may be affected.", "積雪や路面の凍結に注意。交通に影響が出るおそれがあります。"),
    ("單點資料看不出低壓的路徑,請對照實際的天氣圖。", "A single point can't show the low's track; compare with actual weather charts.", "1地点のデータでは低気圧の進路はわかりません。実際の天気図と照らし合わせてください。"),
    ("山區與迎風面的雨量會比模式格點值大。", "Mountains and windward slopes will get more rain than the model grid value.", "山地や風上側の雨量はモデル格子点の値より多くなります。"),
    ("偏多的情況下日雨量可達 {n=n} mm({d=d});模式解析不了地形,山區與迎風面可能更多。",
     "On the wetter side, daily rain could reach {n} mm ({d}); the model can't resolve terrain, so mountains and windward slopes may get more.",
     "多めの場合は日降水量{n} mmに達するおそれ({d})。モデルは地形を表現しきれないため、山地や風上側ではさらに多くなる可能性があります。"),
    ("部分成員出現很低的氣壓。", "Some members show very low pressure.", "一部のメンバーで非常に低い気圧が出ています。"),
    ("單點資料看不出路徑,請看颱風路徑預報與中央氣象署的颱風消息。",
     "A single point can't show the track; see typhoon track forecasts and the Central Weather Administration's typhoon news.",
     "1地点のデータでは進路はわかりません。台風の進路予報や中央気象署の台風情報をご覧ください。"),
    ("陣風偏強時可達 {n=n} km/h({d=d});沿海與空曠地區風更大。", "Gusts could reach {n} km/h ({d}); winds are stronger along the coast and in open areas.",
     "突風は強い場合{n} km/hに達するおそれ({d})。沿岸部や開けた場所ではさらに風が強まります。"),
    ("平均風速偏大。", "Average wind speeds are high.", "平均風速が大きめです。"),
    ("{b=gl:drop:;}。", "{b|; }.", "{b|。}。"),
    ("早晚出門留意保暖。", "Dress warmly in the early morning and evening.", "朝晩の外出は暖かくしてください。"),
    ("高溫可達 {n=n}°C,中午前後避免長時間曝曬。", "Highs up to {n}°C; avoid long periods in the sun around midday.",
     "最高気温は{n}°Cに達する見込み。昼前後は長時間の日差しを避けてください。"),
    ("日夜溫差可達 {n=n}°C。", "Day–night temperature difference of up to {n}°C.", "昼夜の気温差は最大{n}°C。"),
    # ---- 接下來要觀察什麼 ----
    ("{s=sps} 各模式的降雨機率差很多:看下一次更新時,它們是否往同一個方向靠攏(見「模式與系集」分頁的預報趨勢)。",
     "{s}: the models disagree a lot on the chance of rain — see whether they converge at the next update (forecast trend on the Models tab).",
     "{s}:モデル間で降水確率の差が大きい。次回更新で同じ方向にそろうかを確認(「モデル」タブの予報の推移を参照)。"),
    ("500 hPa 槽線目前估計在 {w=g:when500}通過;提早或延後,降雨的時段會跟著移動。",
     "The 500 hPa trough is currently expected to pass {w}; if it comes earlier or later, the rainy period shifts with it.",
     "500 hPa の気圧の谷は現時点で{w}に通過する見込み。早まったり遅れたりすると、雨の時間帯もずれます。"),
    ("500 hPa 槽線目前估計在 {w=g:when500}通過;提早或延後,天氣轉變的時間會跟著移動。",
     "The 500 hPa trough is currently expected to pass {w}; if it comes earlier or later, the change in the weather shifts with it.",
     "500 hPa の気圧の谷は現時点で{w}に通過する見込み。早まったり遅れたりすると、天気の変わり目もずれます。"),
    ("低層鋒面目前估計在 {d=d} {a=n}–{b=n} 時之間通過(誤差 6–12 小時);之後的降溫幅度取決於冷空氣有多厚。",
     "The low-level front is currently expected to pass on {d} between {a}:00 and {b}:00 (±6–12 h); how much it cools afterwards depends on how deep the cold air is.",
     "下層の前線は現時点で{d} {a}〜{b}時に通過する見込み(誤差6〜12時間)。その後の冷え込みの程度は寒気の厚さ次第です。"),
    ("低層鋒面目前估計在 {d=d} {a=n} 時到 {e=d} {b=n} 時之間通過(誤差 6–12 小時);之後的降溫幅度取決於冷空氣有多厚。",
     "The low-level front is currently expected to pass between {a}:00 on {d} and {b}:00 on {e} (±6–12 h); how much it cools afterwards depends on how deep the cold air is.",
     "下層の前線は現時点で{d} {a}時〜{e} {b}時に通過する見込み(誤差6〜12時間)。その後の冷え込みの程度は寒気の厚さ次第です。"),
    ("500 hPa 高度是否維持在 5880 m 以上({s=sps} 在 588 線以內):這條線退開,天氣才會轉變。",
     "Whether 500 hPa heights stay above 5880 m ({s} inside the 588 line): the weather will only change once this line retreats.",
     "500 hPa 高度が5880 m以上を保つか({s}は588線の内側)。この線が退かないと天気は変わりません。"),
    ("{s=sps} 的時效較遠、信心偏低,只看趨勢,不看細節。", "{s}: far out with low confidence — read the trend, not the details.",
     "{s}は先の予報で信頼度が低いため、細部ではなく傾向だけを見てください。"),
    # ---- 不確定性、預報趨勢、天氣型態的轉變 ----
    ("{d=d}:{n=gl:unc:;}。", "{d}: {n|; }.", "{d}:{n|。}。"),
    ("{d=d}:{x=gl:cmp:;}。", "{d}: {x|; }.", "{d}:{x|。}。"),
    ("{d=d}:{x=gl:sig:;}。", "{d}: {x|; }.", "{d}:{x|。}。"),
    # ---- 高空對地面的影響 ----
    ("槽線:500 hPa 槽線{w=g:pass500},通過前高空吹{a=g:nsw}、較易有雨,通過後轉{b=g:nsw}。",
     "Trough: the 500 hPa trough {w}; ahead of it the upper winds are {a} and rain is more likely, and behind it they turn {b}.",
     "気圧の谷:500 hPa の気圧の谷が{w}。通過前は上空で{a}の風が吹いて雨が降りやすく、通過後は{b}の風に変わります。"),
    ("噴流:250 hPa 噴流軸最強 {s=n} m/s({a=d}),最接近時在{w=g:where}({b=d})。",
     "Jet: the 250 hPa jet axis peaks at {s} m/s ({a}) and is closest {w} ({b}).",
     "ジェット気流:250 hPa のジェット軸は最強{s} m/s({a})、最接近時は{w}({b})。"),
    ("{d=d}:{v=g:verdict}[({r=gl:lift:、})][{c=g:vsens}]。", "{d}: {v}[ ({r|, })][{c}].", "{d}:{v}[({r|、})][{c}]。"),
    ("925 hPa 風向在{w=g:shiftwhen}由{a=g:dir}風轉{b=g:dir}風,低層鋒面(冷空氣前緣)通過[,之後一天內 925 hPa 降溫 {c=n}°C]。",
     "At 925 hPa the wind turns from {a} to {b}{w}: a low-level front (the leading edge of cold air) passes[, and 925 hPa cools {c}°C within a day].",
     "925 hPa の風向きが{w}{a}の風から{b}の風に変わり、下層の前線(寒気の先端)が通過[。その後1日で925 hPa が{c}°C下がる]。"),
    ("700 hPa 濕度由 {a=p} 降到 {b=p},中層在當天轉乾。", "700 hPa RH falls from {a} to {b}: the mid-levels dry out during the day.",
     "700 hPa の湿度が{a}から{b}に下がり、中層はこの日のうちに乾燥。"),
    ("700 hPa 濕度由 {a=p} 升到 {b=p},中層在當天轉濕。", "700 hPa RH rises from {a} to {b}: the mid-levels moisten during the day.",
     "700 hPa の湿度が{a}から{b}に上がり、中層はこの日のうちに湿潤に。"),
    ("可降水量 {n=n} mm,整層水氣充沛,有雨時雨勢可能較大。", "Precipitable water {n} mm: plenty of moisture through the column, so any rain could be heavy.",
     "可降水量{n} mm。気柱全体が湿っており、降れば強い雨になるおそれ。"),
    ("925 hPa {a=g:dir}風 {n=n} m/s 輸送低層水氣,迎風面易有地形雨。",
     "925 hPa winds from the {a} at {n} m/s carry low-level moisture, so windward slopes are prone to orographic rain.",
     "925 hPa の{a}の風{n} m/sが下層の水蒸気を運び、風上側で地形性の雨が降りやすい。"),
    ("925 hPa 一天降溫 {n=n}°C,低層冷空氣移入。", "925 hPa cools {n}°C in a day: cold air moving in at low levels.", "925 hPa が1日で{n}°C下がり、下層に寒気が流入。"),
    ("925 hPa 一天升溫 {n=n}°C。", "925 hPa warms {n}°C in a day.", "925 hPa が1日で{n}°C上がる。"),
    # ---- 預報趨勢的標題與說明 ----
    ("和 {n=n} 小時前的預報比", "Compared with the forecast from {n} hours ago", "{n}時間前の予報との比較"),
    ("和 {n=n} 小時前的預報比較。", "Compared with the forecast from {n} hours ago.", "{n}時間前の予報と比較しています。"),
    ("連續幾次往同一個方向修正,趨勢較可信;來回擺盪代表模式還沒有定論。",
     "Several revisions in the same direction make a trend more credible; swinging back and forth means the models have not settled yet.",
     "何回も同じ方向に修正されていれば傾向は信頼でき、行ったり来たりしているならモデルの見解はまだ定まっていません。"),
    ("穩定不等於準確。", "Steady does not mean accurate.", "安定していても正確とは限りません。"),
    # ---- 校驗的表格 ----
    ("1 天前", "1 day", "1日前"),
    ("{n=n} 天前", "{n} days", "{n}日前"),
    ("{n=n} 天前的預報", "{n}-day lead", "{n}日前の予報"),
    ("1 天", "1 day", "1日"),
    ("{n=n} 天", "{n} days", "{n}日"),
    ("雨量 {x=n} mm", "Rain {x} mm", "降水量 {x} mm"),
    ("{a=n}° / {b=n}°,降雨 {p=p}", "{a}° / {b}°, rain {p}", "{a}° / {b}°、降水 {p}"),
    ("高溫 {a=n}、低溫 {b=n},降雨", "High {a}, low {b}, rain: ", "最高 {a}、最低 {b}、降水:"),
]

# --------------------------------------------------------------------------- #
# 把句型編成瀏覽器用的正規表示式
# --------------------------------------------------------------------------- #

LANGS = ("en", "ja")
_DAY = r"\d{1,2}/\d{1,2}\([一二三四五六日]\)"
_SPAN = _DAY + "(?:[–到]" + _DAY + ")?"
_NUM = r"[-+]?\d+(?:\.\d+)?"
BASIC = {
    "n": _NUM,
    "p": r"\d+%",
    "d": _DAY,
    "sp": _SPAN,
    "sps": _SPAN + "(?:、" + _SPAN + ")*",
    "m": r"[A-Za-z][\w-]*(?:、[A-Za-z][\w-]*)*",
    "mv": r"[A-Za-z][\w-]* -?\d+%?(?: / [A-Za-z][\w-]* -?\d+%?)*",
    "ser": r"-?\d+%?(?: → -?\d+%?)+(?:°C)?",
    "f": "",
}
_TOKEN = re.compile(r"\{(\w+)=([^{}]+)\}|\[|\]")
REF = "\x01"  # 引用另一個片語表的記號:\x01名稱\x01,瀏覽器編譯時才展開,對照檔才不會太大


def _esc(text: str) -> str:
    return re.sub(r"([\\^$.*+?()\[\]{}|/])", r"\\\1", text)


def _slot(kind: str, systems: list[str]) -> str:
    """一個會變的地方對應的正規表示式(不含捕捉群組)。"""
    name, _, rest = kind.partition(":")
    if name in BASIC:
        return BASIC[name]
    if name == "r":
        return f"(?:–|{_NUM}(?:[–~]{_NUM})?{_esc(rest)})"
    if name == "sys":
        alt = "|".join(_esc(s) for s in sorted(systems, key=len, reverse=True))
        return f"(?:{alt})(?:(?:、| → )(?:{alt}))*"
    if name == "g":
        return REF + rest + REF
    if name == "gl":
        table, _, sep = rest.partition(":")
        return f"{REF}{table}{REF}(?:{_esc(sep)}{REF}{table}{REF})*"
    raise ValueError(f"未知的型別:{kind}")


def compile_pattern(zh: str, systems: list[str], named: bool = True) -> tuple[str, dict[str, str]]:
    """中文樣板 → (正規表示式, {名稱: 型別})。named=False 時不加捕捉群組,給別的句型引用。"""
    out, kinds, pos = [], {}, 0
    for m in _TOKEN.finditer(zh):
        out.append(_esc(zh[pos:m.start()]))
        pos = m.end()
        if m.group(0) == "[":
            out.append("(?:")
        elif m.group(0) == "]":
            out.append(")?")
        else:
            name, kind = m.group(1), m.group(2)
            if name in kinds:
                raise ValueError(f"{zh}:名稱 {name} 重複")
            kinds[name] = kind
            body = _slot(kind, systems)
            out.append(f"(?<{name}>{body})" if named else (f"(?:{body})" if body else ""))
    out.append(_esc(zh[pos:]))
    return "".join(out), kinds


def _anchor(zh: str) -> str:
    """樣板裡一定會出現的最長一段固定文字([...] 以外):瀏覽器先用它快速篩掉不可能的句型。"""
    parts, depth, pos = [], 0, 0
    for m in _TOKEN.finditer(zh):
        if depth == 0:
            parts.append(zh[pos:m.start()])
        depth += {"[": 1, "]": -1}.get(m.group(0), 0)
        pos = m.end()
    parts.append(zh[pos:])
    return max(parts, key=len)


def _with_snow(entries: list[Entry]) -> list[Entry]:
    """句型表加上下雪、雨或雪、很冷時的說法;已經有自己寫的就用自己寫的。"""
    seen = {zh for zh, *_ in entries}
    return entries + [v for entry in entries for v in precip.variants(*entry) if v[0] not in seen]


def check() -> None:
    """樣板自我檢查:引用的片語表要存在,英日文樣板引用的名稱要在中文樣板裡。"""
    for table, entries in G.items():
        for zh, *targets in _with_snow(entries):
            _, kinds = compile_pattern(zh, [])
            for kind in kinds.values():
                if kind.startswith(("g:", "gl:")) and kind.split(":")[1] not in G:
                    raise ValueError(f"{table}:{zh} 引用了不存在的片語表 {kind}")
            for target in targets:
                for ref in re.findall(r"\{(\w+)", target):
                    if ref not in kinds:
                        raise ValueError(f"{table}:{zh} 的譯文引用了不存在的名稱 {ref}")


def bundle(lang: str, systems: list[str]) -> dict:
    """某種語言的句型表:{"g": {表名: [[正規表示式, {名稱: 型別}, 譯文, 篩選字]]}, "alt": {表名: 不含捕捉群組的選項}}。"""
    i = LANGS.index(lang) + 1
    grammar, alt = {}, {}
    for table, entries in G.items():
        entries = _with_snow(entries)
        rows = []
        for entry in entries:
            source, kinds = compile_pattern(entry[0], systems)
            rows.append([source, kinds, entry[i], _anchor(entry[0])])
        grammar[table] = rows
        # 長的選項放前面:同一段文字可以有兩種切法時,先試比較完整的那種
        options = sorted(entries, key=lambda e: len(e[0]), reverse=True)
        alt[table] = "|".join(compile_pattern(e[0], systems, named=False)[0] for e in options)
    return {"g": grammar, "alt": alt}


check()
