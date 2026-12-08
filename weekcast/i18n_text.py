"""英文與日文的對照文字(由 i18n.py 打包成 i18n-en.json、i18n-ja.json)。

key 是網頁上的原始繁體中文(整段文字,去掉前後空白),值是 [英文, 日文]。
被連結或粗體切開的句子,每一段分開翻,前後的空白也算在譯文裡,接起來才會通順。
"""

from __future__ import annotations

# --------------------------------------------------------------------------- #
# 固定文字:說明頁、雷達頁、圖例、表頭、分頁說明
# --------------------------------------------------------------------------- #

FIXED: dict[str, list[str]] = {
    # 說明頁:怎麼閱讀
    "最上面先用白話講未來一週的天氣,接著是一週的時間軸,下面有七個分頁。前六個的順序和預報報告的章節相同:摘要、逐日與時段、綜觀分析、模式與系集、不確定性、校驗;最後一個「白話總結」把每天的原因和準備建議用日常用語再講一次,不熟悉氣象的讀者可以只看最上方的總結和這個分頁。": [
        "The top of each place starts with a plain-language look at the week, then a timeline of the week, then seven tabs. The first six follow the chapters of a forecast report: Summary, Daily & 6h, Synoptic, Models, Uncertainty and Verification. The last one, Plain Guide, retells each day's reasons and what to prepare in everyday words; readers new to meteorology can read just the summary at the top and that tab.",
        "各地点の最上部に今週の天気のやさしい要約、続いて1週間のタイムライン、その下に7つのタブがあります。最初の6つは予報レポートの章立てと同じ順序(概要・日別/時間帯・総観解析・モデル/アンサンブル・不確実性・精度検証)です。最後の「やさしい解説」では毎日の理由と備えを日常の言葉で説明します。気象に詳しくない方は、上部の要約とこのタブだけでも十分です。",
    ],
    "「今天、明天」是依那個地點當地的日期標的": [
        "“Today” and “Tomorrow” follow each place's local date",
        "「今日・明日」はその地点の現地の日付で表示しています",
    ],
    "(國外地點用當地時區,不是你裝置的日期)。已經過去的日子會變淡。": [
        " (places abroad use their own time zone, not your device's date). Past days are dimmed.",
        "(海外の地点は現地の時間帯で、お使いの端末の日付ではありません)。過ぎた日は薄く表示されます。",
    ],
    "用搜尋欄查的地點不會自動更新": [
        "Places found with search don't update on their own",
        "検索欄で調べた地点は自動更新されません",
    ],
    ",每次點開才重新計算,第一次約需 10–20 秒,也沒有預報趨勢與校驗。": [
        ": they're recalculated each time you open them (about 10–20 seconds the first time) and have no forecast trend or verification.",
        "。開くたびに計算し直し、初回は10〜20秒ほどかかります。予報の変化傾向と精度検証もありません。",
    ],
    # 說明頁:分析流程
    "先講結論。": ["Conclusion first. ", "まず結論。"],
    "把一週依主要影響系統分成最多三個時段,每段給信心度與理由。": [
        "The week is split into up to three periods by the dominant weather system, each with a confidence level and reasons.",
        "1週間を主な気象システムごとに最大3つの期間に分け、それぞれに信頼度と理由を示します。",
    ],
    "層次由上而下再回到地面。": ["From the upper air down to the ground. ", "上空から地上へ。"],
    "先看 500 hPa 的槽脊,再看 850 與 925 hPa 的溫度、風與鋒面,最後看 250 hPa 的噴流與高層輻散,並檢查高低層有沒有配合。": [
        "First the 500 hPa troughs and ridges, then temperature, wind and fronts at 850 and 925 hPa, and finally the 250 hPa jet and upper-level divergence, checking whether the upper and lower levels work together.",
        "まず500 hPaの気圧の谷と尾根、次に850・925 hPaの気温・風・前線、最後に250 hPaのジェット気流と上層の発散を見て、上下の層がかみ合っているかを確認します。",
    ],
    "時效越遠看得越粗。": ["Less detail further out. ", "先の日ほど大まかに。"],
    "第 5 到 7 天只看趨勢,第 3 到 5 天看系統的強度與範圍,前 3 天才看一天之內的時段。": [
        "Days 5–7 show only the trend, days 3–5 the strength and extent of systems, and only the first 3 days go down to parts of the day.",
        "5〜7日目は傾向のみ、3〜5日目はシステムの強さと範囲、1日の中の時間帯まで見るのは最初の3日間だけです。",
    ],
    "不確定性用三種方式檢查。": ["Uncertainty is checked three ways. ", "不確実性は3つの方法で確認します。"],
    "比較不同模式、比較同一天的前後幾次預報、看系集成員散得多開。": [
        "Comparing different models, comparing successive forecasts for the same day, and looking at how far ensemble members spread.",
        "異なるモデルの比較、同じ日に対する前後の予報の比較、アンサンブルメンバーのばらつきの確認です。",
    ],
    "事後校驗。": ["Verification afterwards. ", "事後検証。"],
    "過去的每一次預報都留著,那一天過去後和實際狀況比較。": [
        "Every past forecast is kept and compared with what actually happened once the day has passed.",
        "過去の予報はすべて保存し、その日が過ぎたら実際の天気と比べます。",
    ],
    # 說明頁:資料與模式的角色
    "資料": ["Data", "データ"],
    "用途": ["Used for", "用途"],
    "在本站哪裡看到": ["Where on this site", "このサイトでの表示場所"],
    "ECMWF IFS 系集(51 個成員)": ["ECMWF IFS ensemble (51 members)", "ECMWF IFS アンサンブル(51メンバー)"],
    "ECMWF AIFS 系集(51 個成員)": ["ECMWF AIFS ensemble (51 members)", "ECMWF AIFS アンサンブル(51メンバー)"],
    "NCEP GEFS(31 個成員)": ["NCEP GEFS (31 members)", "NCEP GEFS(31メンバー)"],
    "傳統數值模式。地面預報、高空各層、可降水量與 CAPE": [
        "Traditional numerical model. Surface forecast, upper-air levels, precipitable water and CAPE",
        "従来型の数値予報モデル。地上予報・上空の各層・可降水量・CAPE",
    ],
    "AI 模式。地面預報與高空各層;系統的位置與時間通常較準,強度偏弱": [
        "AI model. Surface forecast and upper-air levels; position and timing of systems are usually good, intensity tends to be weak",
        "AIモデル。地上予報と上空の各層。システムの位置とタイミングは比較的正確だが、強さは弱めに出やすい",
    ],
    "另一個中心的看法,用來檢查前兩者;只有地面預報": [
        "A second centre's view, used to check the other two; surface forecast only",
        "別の予報センターの見方で、前の2つの確認に使用。地上予報のみ",
    ],
    "過去幾天的分析資料": ["Analyses of recent days", "過去数日の解析データ"],
    "校驗:和先前的預報比較": ["Verification: compared with earlier forecasts", "精度検証:以前の予報と比較"],
    "RainViewer、日本氣象廳、中央氣象署": ["RainViewer, JMA, CWA Taiwan", "RainViewer・気象庁・台湾中央気象署"],
    "只在瀏覽器裡即時顯示,不進入預報計算": [
        "Shown live in the browser only; not used in the forecast",
        "ブラウザでリアルタイム表示するのみで、予報の計算には使いません",
    ],
    "時間軸、逐日預報": ["Timeline, Daily Forecast", "タイムライン・日別予報"],
    "時間軸、綜觀分析": ["Timeline, Synoptic", "タイムライン・総観解析"],
    "時間軸、不確定性": ["Timeline, Uncertainty", "タイムライン・不確実性"],
    "模式與系集的預報趨勢": ["Forecast trend in Models", "モデル・アンサンブルの予報傾向"],
    # 說明頁:天氣圖示
    "圖示依當天的降雨機率與雲量決定,旁邊一定有文字。雨滴越多,雨越明顯。": [
        "Icons follow each day's rain chance and cloud cover and always come with text. More raindrops mean more rain.",
        "アイコンはその日の降水確率と雲量で決まり、必ず文字が添えられます。雨粒が多いほど雨が強いことを表します。",
    ],
    "雲很少,不會下雨": ["Few clouds, no rain", "雲が少なく、雨なし"],
    "有些雲,不會下雨": ["Some clouds, no rain", "雲がやや多いが、雨なし"],
    "雲多,不會下雨": ["Mostly cloudy, no rain", "雲が多いが、雨なし"],
    "整天都是雲,不會下雨": ["Cloudy all day, no rain", "一日中くもりで、雨なし"],
    "降雨機率 20–40%,雲不多": ["Rain chance 20–40%, few clouds", "降水確率20〜40%、雲は少なめ"],
    "降雨機率 20–40%,雲多": ["Rain chance 20–40%, cloudy", "降水確率20〜40%、雲が多い"],
    "降雨機率 40–70%": ["Rain chance 40–70%", "降水確率40〜70%"],
    "降雨機率 70% 以上": ["Rain chance 70% or more", "降水確率70%以上"],
    "會下雨,而且雨量 10 毫米以上;大雨也用這個圖示": [
        "Rain of 10 mm or more; also used for heavy rain",
        "雨で、降水量10 mm以上。大雨もこのアイコン",
    ],
    "有顏色的地方都有固定的意思:綠色是降雨,紅色是高溫與暖空氣,藍色是低溫與冷空氣。這是手繪天氣圖的習慣。": [
        "Colours always mean the same thing: green is rain, red is heat and warm air, blue is cold and cold air — the convention of hand-drawn weather maps.",
        "色には決まった意味があります。緑は雨、赤は高温と暖気、青は低温と寒気。手書き天気図の慣習に従っています。",
    ],
    # 說明頁:名詞解釋(GLOSSARY)
    "名詞": ["Term", "用語"],
    "簡單解釋": ["In short", "かんたんな説明"],
    "hPa 與層次": ["hPa and levels", "hPa と高さ"],
    "氣壓的單位。925、850、700、500、250 hPa 大約是 0.8、1.5、3、5.5、10.5 公里高。": [
        "A unit of air pressure. 925, 850, 700, 500 and 250 hPa are roughly 0.8, 1.5, 3, 5.5 and 10.5 km up.",
        "気圧の単位。925・850・700・500・250 hPa はおよそ高度0.8・1.5・3・5.5・10.5 km にあたります。",
    ],
    "槽、脊": ["Trough, ridge", "気圧の谷・尾根"],
    "高空氣流像波浪。往赤道凹下去的是槽,氣流不穩定;往極地凸出去的是脊,氣流下沉、穩定。": [
        "Upper-air flow moves in waves. A dip toward the equator is a trough, with unsettled flow; a bulge toward the pole is a ridge, with sinking, settled air.",
        "上空の流れは波のようにうねります。赤道側にへこんだ部分が気圧の谷で流れは不安定、極側に張り出した部分が尾根で下降気流となり安定します。",
    ],
    "綜觀分析的 500 hPa": ["500 hPa in Synoptic", "総観解析の500 hPa"],
    "槽前、槽後": ["Ahead of / behind a trough", "谷の前面・後面"],
    "槽線的東邊是槽前,吹偏南風、空氣上升,容易下雨;西邊是槽後,吹偏北風、空氣下沉。": [
        "East of the trough line is ahead of the trough: southerly winds, rising air and a good chance of rain. West of it is behind the trough: northerly winds and sinking air.",
        "谷の線の東側が谷の前面で、南寄りの風・上昇気流となり雨が降りやすい。西側が谷の後面で、北寄りの風・下降気流となります。",
    ],
    "副熱帶高壓、588 線": ["Subtropical high, 5880 m line", "亜熱帯高気圧・5880 m 線"],
    "太平洋上的暖高壓。500 hPa 高度 5880 m 的等高線常用來標示它的範圍,在線內通常穩定、偏熱。": [
        "The warm high over the Pacific. The 5880 m contour at 500 hPa is often used to mark its extent; inside it the weather is usually settled and hot.",
        "太平洋上の暖かい高気圧。500 hPa の高度5880 mの等高線がその範囲の目安で、線の内側は安定して暑くなりやすい。",
    ],
    "噴流": ["Jet stream", "ジェット気流"],
    "高空一條風速特別強的窄帶(本站以 250 hPa 風速 30 m/s 以上為準)。它的位置代表冷暖空氣交界在哪裡。": [
        "A narrow band of very strong wind aloft (here: 250 hPa wind of 30 m/s or more). Its position marks where cold and warm air meet.",
        "上空の特に風が強い細い帯(このサイトでは250 hPaで風速30 m/s以上)。その位置は寒気と暖気の境目を表します。",
    ],
    "綜觀分析的 250 hPa": ["250 hPa in Synoptic", "総観解析の250 hPa"],
    "輻散、輻合": ["Divergence, convergence", "発散・収束"],
    "高層空氣流出去叫輻散,會帶動下方空氣上升;流進來叫輻合,不利上升。": [
        "Air flowing out aloft is divergence, which draws air up from below; air flowing in is convergence, which works against rising air.",
        "上層で空気が流れ出すのが発散で、下の空気を持ち上げます。流れ込むのが収束で、上昇を妨げます。",
    ],
    "鋒面": ["Front", "前線"],
    "冷暖空氣的交界。通過時低層風向會突然轉變,本站用 925 hPa 風向在 12 小時內轉 80° 以上來判斷。": [
        "The boundary between cold and warm air. When it passes, low-level winds shift suddenly; this site counts a 925 hPa wind shift of 80° or more within 12 hours.",
        "寒気と暖気の境目。通過すると下層の風向きが急に変わります。このサイトでは925 hPaの風向が12時間以内に80°以上変わったら通過と判断します。",
    ],
    "綜觀分析的 850 hPa": ["850 hPa in Synoptic", "総観解析の850 hPa"],
    "東北季風": ["Northeast monsoon", "北東季節風"],
    "冬半年大陸冷高壓南下時,臺灣附近低層吹的東北風。迎風的北部、東半部多雲有雨,背風的中南部通常乾。": [
        "The low-level northeasterly near Taiwan when the continental cold high pushes south in the cool season. The windward north and east turn cloudy and wet; the sheltered centre and south usually stay dry.",
        "寒候期に大陸の寒冷高気圧が南下するとき、台湾付近の下層に吹く北東の風。風上の北部・東部は曇りや雨、風下の中南部はたいてい乾燥します。",
    ],
    "暖平流、冷平流": ["Warm / cold advection", "暖気移流・寒気移流"],
    "風把較暖(或較冷)的空氣吹過來。暖平流增溫並有利上升,冷平流降溫、空氣下沉。": [
        "Wind carrying in warmer (or colder) air. Warm advection warms and helps air rise; cold advection cools and makes air sink.",
        "風が暖かい(または冷たい)空気を運んでくること。暖気移流は気温を上げて上昇を助け、寒気移流は気温を下げて下降気流をもたらします。",
    ],
    "可降水量 PWAT": ["Precipitable water (PWAT)", "可降水量 PWAT"],
    "把整層大氣的水氣全部凝結下來有多少毫米。數值越大,有雨時雨勢可能越大。": [
        "How many millimetres you'd get if all the water vapour in the air column condensed. The higher it is, the heavier rain can be.",
        "大気全体の水蒸気をすべて凝結させたときの量(mm)。値が大きいほど、雨のときに強く降りやすくなります。",
    ],
    "K 指數": ["K-index", "K指数"],
    "用 850、700、500 hPa 的溫度與濕度估計大氣穩不穩定。30 以上容易有雷雨。": [
        "Estimates instability from temperature and humidity at 850, 700 and 500 hPa. 30 or more favours thunderstorms.",
        "850・700・500 hPa の気温と湿度から大気の安定度を見積もります。30以上で雷雨が起きやすくなります。",
    ],
    "對流可用位能,空氣塊上升時能得到多少能量。1000 J/kg 以上視為不穩定。": [
        "Convective available potential energy: how much energy a rising parcel of air can gain. 1000 J/kg or more counts as unstable.",
        "対流有効位置エネルギー。持ち上げられた空気塊が得られるエネルギーの量で、1000 J/kg以上を不安定とみなします。",
    ],
    "垂直結構檢查": ["Vertical consistency check", "鉛直構造のチェック"],
    "看低層的舉升與高層的輻散有沒有配合。配合才有大範圍的雨;只有低層,多半是迎風面的淺層降雨。": [
        "Whether low-level lifting and upper-level divergence work together. Together they bring widespread rain; low-level lifting alone mostly gives shallow rain on windward slopes.",
        "下層の持ち上げと上層の発散がかみ合っているかを見ます。かみ合えば広い範囲で雨、下層だけなら多くは風上側の浅い雨です。",
    ],
    "各時段的預報理由": ["Forecast reasoning by period", "期間ごとの予報根拠"],
    "系集預報": ["Ensemble forecast", "アンサンブル予報"],
    "把初始條件稍微改一點,讓同一個模式算幾十次;每一次叫一個成員。成員散得越開,越沒把握。": [
        "Running the same model dozens of times from slightly different starting conditions; each run is a member. The wider the members spread, the less certain the forecast.",
        "初期条件を少しずつ変えて同じモデルを何十回も計算すること。1回ごとの計算をメンバーと呼びます。メンバーのばらつきが大きいほど不確かです。",
    ],
    "決定性預報": ["Deterministic forecast", "決定論的予報"],
    "模式只算一次的預報。它只是一種可能的情境,不能當機率用。": [
        "A single model run. It is just one possible outcome and can't be read as a probability.",
        "モデルを1回だけ計算した予報。起こりうる1つのシナリオにすぎず、確率としては使えません。",
    ],
    "分析場": ["Analysis", "解析値"],
    "模式把各種觀測整合出來的「現在的大氣狀態」。它很接近實際,但不等於觀測。": [
        "The model's best estimate of the current atmosphere, blended from many observations. Close to reality, but not the same as observations.",
        "さまざまな観測をモデルで統合した「現在の大気の状態」。実際に近いものの、観測値そのものではありません。",
    ],
    "依成員是否集中、各模式是否一致算出的經驗分數,分成高、中高、中、中低、低。不是命中率。": [
        "A rule-of-thumb score from how tightly members cluster and how well models agree: High, Med-High, Medium, Med-Low or Low. It is not a hit rate.",
        "メンバーのまとまり具合とモデル間の一致度から出す経験的な点数で、高・やや高・中・やや低・低に分けます。的中率ではありません。",
    ],
    "本站指日雨量達 1 mm 的成員比例。機率高不代表雨大,要一起看雨量。": [
        "Here, the share of members with at least 1 mm of rain in the day. A high chance doesn't mean heavy rain — check the amount too.",
        "このサイトでは、日降水量が1 mm以上になるメンバーの割合です。確率が高くても雨が強いとは限らないので、降水量も合わせて見てください。",
    ],
    "前後報": ["Successive forecasts", "前後の予報"],
    "同一天的預報,這一次和前幾次比。連續往同方向修正較可信;穩定不等於準確。": [
        "This forecast for a day compared with earlier ones. Steady corrections in one direction are more trustworthy; being stable doesn't mean being right.",
        "同じ日の予報を今回と前回以前で比べたもの。同じ方向への修正が続く場合は信頼しやすい。ただし安定していることと正確なことは別です。",
    ],
    "漏報、空報": ["Miss, false alarm", "見逃し・空振り"],
    "沒報下雨卻下了是漏報;報了下雨卻沒下是空報。": [
        "Rain that wasn't forecast is a miss; forecast rain that didn't fall is a false alarm.",
        "雨の予報がないのに降ったら見逃し、雨の予報が出たのに降らなかったら空振りです。",
    ],
    "雷達回波": ["Radar echo", "レーダーエコー"],
    "回答「接下來幾小時會不會下雨」,這件事雷達比預報準。": [
        "For “will it rain in the next few hours?”, radar beats the forecast.",
        "「この数時間で雨が降るか」は、予報よりレーダーの方が正確です。",
    ],
    "來源": ["Source", "出典"],
    # 說明頁:注意事項
    "這不是官方預報。": ["This is not an official forecast. ", "公式の予報ではありません。"],
    "颱風、豪雨、寒流等災害性天氣,請以中央氣象署的警特報為準。": [
        "For typhoons, torrential rain, cold surges and other hazardous weather, follow the warnings of Taiwan's Central Weather Administration (CWA).",
        "台風・豪雨・寒波などの災害につながる天気は、台湾中央気象署の警報・注意報に従ってください。",
    ],
    "程式的判斷是推論。": ["The program's judgements are inferences. ", "プログラムの判断は推論です。"],
    "「鋒面通過」「東北季風」這些名稱是從單一地點上空的數值推出來的,沒有看天氣圖,請對照實際的天氣圖。": [
        "Labels such as “Frontal passage” and “NE monsoon” are inferred from values above a single point, without looking at weather maps — compare with real charts.",
        "「前線通過」「北東季節風」などの名前は1地点の上空の数値から推定したもので、天気図は見ていません。実際の天気図と照らし合わせてください。",
    ],
    "越後面的日子越不準。": ["Later days are less accurate. ", "先の日ほど精度が下がります。"],
    "信心度低代表模式之間看法分歧。": [
        "Low confidence means the models disagree.",
        "信頼度が低いのはモデル間で見解が分かれているためです。",
    ],
    "降雨機率高不代表雨大。": ["A high rain chance doesn't mean heavy rain. ", "降水確率が高くても雨が強いとは限りません。"],
    "請一起看雨量,以及綜觀分析裡是否寫著淺層降雨。": [
        "Check the amount too, and whether Synoptic mentions shallow rain.",
        "降水量と、総観解析に浅い雨と書かれていないかも確認してください。",
    ],
    "解析度約 25 公里。": ["Resolution is about 25 km. ", "解像度は約25 km。"],
    "相鄰鄉鎮的結果會很接近;落山風、山區午後雷陣雨、海陸風這類局部現象,模式解析不出來。": [
        "Neighbouring towns get similar results; local effects such as downslope winds, afternoon mountain thunderstorms and sea breezes are too small for the models.",
        "隣り合う町はほぼ同じ結果になります。おろし風・山地の午後の雷雨・海陸風のような局地的な現象はモデルでは表現できません。",
    ],
    "氣溫沒有用測站觀測校正。": ["Temperatures aren't corrected with station data. ", "気温は観測所のデータで補正していません。"],
    "山區與海邊的誤差會比平地大。": [
        "Errors are larger in the mountains and on the coast than on flat land.",
        "山地や海沿いでは平地より誤差が大きくなります。",
    ],
    "預設地點大約每 6 小時更新一次。": ["Default places update about every 6 hours. ", "既定の地点はおよそ6時間ごとに更新します。"],
    "更新由 GitHub 的排程觸發,排程有時會延後甚至跳過,所以網站每小時檢查一次,資料超過 3 小時就重算(實際上 GitHub 每 4 到 7 小時才觸發一次)。資料太舊時,右上角會出現「立即重算」,按下去會在你的瀏覽器裡用最新資料重算目前的地點,不必等排程。頁面右上角會寫資料是幾小時前的;超過 9 小時沒更新會出現提醒。開著的頁面每 10 分鐘檢查一次,有新預報時下方會出現「載入新預報」的提示,按下去才重新載入,停在原本的位置;分頁放在背景、沒有正在操作時才會自動更新。": [
        "Updates are triggered by scheduled jobs, which are sometimes late or skipped, so the site checks every hour and recomputes once data is more than 3 hours old. When data is too old, a “Recompute” button appears at the top right that recalculates the current place in your browser with the latest data, without waiting. The top right shows how many hours old the data is, with a warning after 9 hours. Open pages check every 10 minutes; when a new forecast is ready, a “Reload” prompt appears at the bottom and the page reloads only when you press it, keeping your place. It reloads on its own only when the tab is in the background and idle.",
        "更新はスケジュール実行で起動しますが、遅れたり飛ばされたりすることがあるため、サイトは1時間ごとに確認し、データが3時間より古ければ再計算します。データが古すぎるときは右上に「今すぐ再計算」が表示され、押すとお使いのブラウザで最新データを使って現在の地点を再計算します。右上にはデータが何時間前のものかを表示し、9時間を超えると警告が出ます。開いているページは10分ごとに確認し、新しい予報があると下部に「更新を読み込む」が表示され、押したときだけ元の位置のまま再読み込みします。タブが背景にあり操作していないときだけ自動で更新します。",
    ],
    # 說明頁:相關連結
    "中央氣象署天氣圖": ["CWA weather charts", "台湾中央気象署の天気図"],
    "颱風消息": ["Typhoon information", "台風情報"],
    "一週預報": ["7-day forecast", "週間予報"],
    "Pillar 熱帶氣旋預報": ["Pillar tropical cyclone forecasts", "Pillar の熱帯低気圧予報"],
    ":颱風路徑、侵襲機率與各模式的校驗。": [
        ": typhoon tracks, strike probabilities and model verification.",
        ":台風の進路・接近確率と各モデルの検証。",
    ],
    ":各模式的天氣圖。": [": model weather maps.", ":各モデルの天気図。"],
    ":這一頁所有數字的原始資料。": [": the raw data behind every number on this page. ", ":このページのすべての数値の元データ。"],
    "原始碼與方法筆記": ["Source code and method notes", "ソースコードと手法のメモ"],
    "這個網站把課堂上做一週天氣預報報告的流程,交給程式每 6 小時做一次。": [
        "This site hands the process of writing a classroom 7-day forecast report to a program that runs every 6 hours.",
        "このサイトは、授業で作る週間天気予報レポートの手順をプログラムに任せ、6時間ごとに実行しています。",
    ],
    # 雷達頁
    "顏色由淺藍、深藍到黃、紅,代表雨由小到大;沒有顏色的地方目前沒有下雨。白色圓點是「地點預報」裡目前選的地點。": [
        "Colours from light blue and dark blue to yellow and red show light to heavy rain; uncoloured areas have no rain right now. The white dot is the place selected in Forecast.",
        "水色・青から黄・赤になるほど強い雨を表し、色のない所は今は雨が降っていません。白い点は「地点別予報」で選んでいる地点です。",
    ],
    "最近約 2 小時的回波動畫(全球合成每 20 分鐘一格),停在這一頁時每 5 分鐘自動更新。雷達只能看出現在雨在哪裡、往哪裡移動;更久之後請看預報。": [
        "Animation of roughly the last 2 hours (the global composite has a frame every 20 minutes), refreshed every 5 minutes while you stay on this page. Radar only shows where rain is now and where it's heading; for later, use the forecast.",
        "直近約2時間のエコーのアニメーション(世界合成は20分ごと)で、このページを開いている間は5分ごとに自動更新します。レーダーでわかるのは今どこで雨が降り、どちらへ動いているかだけです。その先は予報をご覧ください。",
    ],
    "來源:全球合成為": ["Sources: the global composite is from", "出典:世界合成は"],
    "(彙整各國氣象單位的雷達);": [
        " (radars from national weather services); ",
        "(各国の気象機関のレーダーを集約);",
    ],
    "降水即時預報(涵蓋日本周邊,台灣只到東北部外海);": [
        " precipitation nowcast (covers Japan and nearby; reaches only the sea off northeastern Taiwan); ",
        "の降水ナウキャスト(日本周辺。台湾は北東部の沖合まで);",
    ],
    "雷達合成回波圖。底圖 © OpenStreetMap。": [
        " radar composite. Base map © OpenStreetMap.",
        "のレーダー合成画像。地図 © OpenStreetMap。",
    ],
    "中央氣象署雷達合成回波圖": ["CWA radar composite", "台湾中央気象署のレーダー合成画像"],
    "無法直接載入中央氣象署的圖,請點下方連結到官網查看": [
        "Can't load the CWA image directly; use the link below to view it on their site",
        "台湾中央気象署の画像を直接読み込めません。下のリンクから公式サイトでご覧ください",
    ],
    # 總覽
    "點地名看那個地點每天的天氣、原因與準備建議。接下來幾小時的雨看": [
        "Tap a place name for its daily weather, the reasons and what to prepare. For rain in the next few hours, see ",
        "地点名を押すと、その地点の毎日の天気・理由・備えを表示します。数時間以内の雨については",
    ],
    # 地點頁:這些數字怎麼看(plain.HOW_TO_READ)
    "雨量(毫米)": ["Rain amount (mm)", "降水量(mm)"],
    "時段降雨": ["Rain by part of day", "時間帯別の雨"],
    "括號裡的範圍": ["Range in brackets", "かっこ内の範囲"],
    "風速(公里/小時)": ["Wind (km/h)", "風速(km/h)"],
    "顏色": ["Colours", "色"],
    "70% 以上寫「有雨」,40–70% 是「可能有雨」,20–40% 是「偶有陣雨」,20% 以下不太會下。機率高不代表雨大,要一起看雨量。": [
        "70% or more reads “Rain”, 40–70% “Chance of Rain”, 20–40% “Isolated Showers”, and below 20% rain is unlikely. A high chance doesn't mean heavy rain — check the amount too.",
        "70%以上は「雨」、40〜70%は「雨の可能性」、20〜40%は「一時雨」、20%未満はほとんど降りません。確率が高くても雨が強いとは限らないので、降水量も合わせて見てください。",
    ],
    "一整天不到 1 毫米幾乎沒感覺;1–5 毫米是地面會濕的小雨;5–15 毫米需要撐傘;15–40 毫米雨勢明顯;40 毫米以上是大雨。": [
        "Under 1 mm in a day is barely noticeable; 1–5 mm is light rain that wets the ground; 5–15 mm needs an umbrella; 15–40 mm is steady rain; 40 mm or more is heavy rain.",
        "1日1 mm未満はほとんど気になりません。1〜5 mmは地面がぬれる程度の小雨、5〜15 mmは傘が必要、15〜40 mmははっきりした雨、40 mm以上は大雨です。",
    ],
    "每天分成凌晨 0–6 點、上午 6–12 點、下午 12–18 點、晚上 18–24 點四段,各段的數字是這 6 小時內下雨(0.5 毫米以上)的機率。柱子或橫條的深色部分是下到 5 毫米以上、需要撐傘的機率;雨可能更大時會再列出 15 毫米以上的機率。三天以後的時段只當參考。": [
        "Each day has four parts — overnight 0–6, morning 6–12, afternoon 12–18 and evening 18–24 — and each number is the chance of rain (0.5 mm or more) in those 6 hours. The dark part of each bar is the chance of 5 mm or more, enough to need an umbrella; when heavier rain is possible, the chance of 15 mm or more is listed too. Beyond three days, treat the parts of the day as a rough guide.",
        "1日を未明0〜6時・午前6〜12時・午後12〜18時・夜18〜24時の4つに分け、それぞれの数字はその6時間に雨(0.5 mm以上)が降る確率です。棒の濃い部分は傘が必要な5 mm以上になる確率で、強い雨の可能性があるときは15 mm以上の確率も示します。3日より先の時間帯は参考程度にしてください。",
    ],
    "例如「28(27–29)」:最可能是 28 度,十次裡約有八次會落在 27 到 29 度之間。範圍越寬,越沒把握。": [
        "For example “28 (27–29)”: most likely 28°, and about eight times in ten it falls between 27° and 29°. The wider the range, the less certain.",
        "例えば「28(27〜29)」は、最も可能性が高いのは28度で、10回のうち約8回は27〜29度に収まるという意味です。範囲が広いほど不確かです。",
    ],
    "看各個模式的意見是否一致。格子越多越一致;它不是命中率,信心高也可能報錯。": [
        "Whether the models agree. More squares mean more agreement; it is not a hit rate, and a confident forecast can still be wrong.",
        "各モデルの見解がそろっているか。マスが多いほど一致しています。的中率ではなく、信頼度が高くても外れることがあります。",
    ],
    "12 以下是微風;12–28 樹葉會搖、感覺得到風;29–49 風偏大,撐傘吃力;50 以上是強風,騎車要小心。": [
        "Under 12 is a light breeze; 12–28 moves leaves and you can feel it; 29–49 is windy and umbrellas struggle; 50 or more is strong — take care on a scooter or bike.",
        "12未満はそよ風、12〜28は木の葉が揺れ風を感じる程度、29〜49は風がやや強く傘を差しにくい、50以上は強風で、バイクや自転車は注意が必要です。",
    ],
    "綠色代表降雨,紅色是高溫,藍色是低溫。": ["Green is rain, red is high temperature, blue is low temperature.", "緑は雨、赤は最高気温、青は最低気温です。"],
    # 摘要
    "每天的原因和準備建議在「白話總結」分頁;以下為依天氣系統整理的專業摘要。": [
        "Each day's reasons and what to prepare are in the Plain Guide tab; below is a technical summary by weather system.",
        "毎日の理由と備えは「やさしい解説」タブにあります。以下は気象システムごとの専門的な要約です。",
    ],
    "要注意:": ["Watch for: ", "注意:"],
    "直條的上端是高溫、下端是低溫,各天畫在同一個刻度上;底下四根綠色小柱是凌晨、上午、下午、晚上各 6 小時的降雨機率(數字是 %),柱子裡深綠的部分是雨量達 5 毫米、需要撐傘的機率;方格越多,信心度越高。時段的顏色:綠色是降雨系統、藍色是冷空氣、黃褐色是天氣穩定;時段名稱下方的小字是白話說明。": [
        "The top of each bar is the high and the bottom the low, all on the same scale. The four small green bars below are the rain chances (%) for overnight, morning, afternoon and evening; the dark green part is the chance of 5 mm or more, enough to need an umbrella. More squares mean higher confidence. Period colours: green is a rain system, blue is cold air, tan is settled weather; the small text under each period name explains it in plain words.",
        "棒の上端が最高気温、下端が最低気温で、すべての日を同じ目盛りで描いています。下の4本の小さな緑の棒は未明・午前・午後・夜それぞれ6時間の降水確率(数字は%)で、濃い緑の部分は傘が必要な5 mm以上になる確率です。マスが多いほど信頼度が高いことを示します。期間の色は、緑が雨をもたらすシステム、青が寒気、黄土色が安定した天気です。期間名の下の小さな文字はやさしい説明です。",
    ],
    # 逐日與時段
    "凌晨 00–06": ["Overnight 00–06", "未明 00-06"],
    "上午 06–12": ["Morning 06–12", "午前 06-12"],
    "下午 12–18": ["Afternoon 12–18", "午後 12-18"],
    "晚上 18–24": ["Evening 18–24", "夜 18-24"],
    "幾乎沒有雨量": ["Almost no rain", "ほぼ降らない"],
    "氣溫是所有成員的中位數,括號是 10–90% 的範圍;雨量是中位數/偏多時(90 百分位);降雨機率是日雨量達 1 mm 的成員比例。": [
        "Temperatures are the median of all members, with the 10–90% range in brackets; rain is the median / wet case (90th percentile); rain chance is the share of members with at least 1 mm in the day.",
        "気温は全メンバーの中央値で、かっこ内は10〜90%の範囲。降水量は中央値/多い場合(90パーセンタイル)。降水確率は日降水量が1 mm以上になるメンバーの割合です。",
    ],
    "每格第一行是該時段的氣溫與天氣;第二行是 6 小時內的降雨機率和雨量(中位數,多則是偏多時的 90 百分位),雨可能下得多時再列出下到 5 毫米(要撐傘)和 15 毫米(雨勢明顯)以上的機率。格子底色越深、底部橫條越長越容易下雨,橫條的深色部分是下到 5 毫米以上的機率。鋒面晚到半天,整天的預報仍然對,時段卻會整個錯開,所以三天以後的時段只當參考。": [
        "The first line of each cell is the temperature and sky for that part of the day; the second is the 6-hour rain chance and amount (median, with “up to” as the wet-case 90th percentile), and when more rain is possible, the chances of 5 mm (umbrella) and 15 mm (heavy) or more. A darker cell and a longer bar mean rain is more likely; the dark part of the bar is the chance of 5 mm or more. If a front arrives half a day late, the daily forecast is still right but the parts of the day shift completely, so beyond three days treat them as a rough guide.",
        "各マスの1行目はその時間帯の気温と天気、2行目は6時間の降水確率と降水量(中央値。「多くて」は多い場合の90パーセンタイル)で、雨が多くなりそうなときは5 mm(傘が必要)・15 mm(強い雨)以上の確率も示します。マスの色が濃く、下の棒が長いほど雨が降りやすく、棒の濃い部分は5 mm以上の確率です。前線が半日遅れると1日単位の予報は合っていても時間帯は丸ごとずれるため、3日より先の時間帯は参考程度にしてください。",
    ],
    # 綜觀分析
    "每個時段依 500 hPa 槽脊、850 與 925 hPa、250 hPa 噴流、水氣的順序看,最後檢查高低層是否配合。": [
        "Each period is read in order — 500 hPa troughs and ridges, 850 and 925 hPa, the 250 hPa jet, moisture — and finally checked for upper and lower levels working together.",
        "各期間を500 hPaの谷と尾根、850・925 hPa、250 hPaのジェット気流、水蒸気の順に見て、最後に上下の層がかみ合っているかを確認します。",
    ],
    "層次": ["Level", "高さ"],
    "觀察重點": ["What we see", "観察ポイント"],
    "對預報的意義": ["What it means", "予報への意味"],
    "地面": ["Surface", "地上"],
    "整層": ["Whole column", "大気全体"],
    "水氣與不穩定": ["Moisture & instability", "水蒸気と不安定度"],
    "850 / 925 hPa": ["850 / 925 hPa", "850 / 925 hPa"],
    "250風": ["250 wind", "250 風"],
    "噴流軸": ["Jet axis", "ジェット軸"],
    "輻散": ["Div.", "発散"],
    "500槽脊": ["500 pattern", "500 谷/尾根"],
    "高度m": ["Height m", "高度 m"],
    "700濕度": ["700 RH", "700 湿度"],
    "850溫/濕/風": ["850 T/RH/wind", "850 気温/湿度/風"],
    "平流": ["Adv.", "移流"],
    "925風": ["925 wind", "925 風"],
    "ECMWF 與 AIFS 系集的中位數。風速 m/s,輻散 10⁻⁵/s(正值是高層空氣流出,有利下方上升),平流 °C/日(正值是暖平流)。噴流軸欄是 250 hPa 最大風速相對測站的位置與風速;槽脊欄的度數是槽線離測站的經度。925 風欄寫成「西→東北」代表當天低層風向轉變,也就是鋒面通過。PWAT 是整層可降水量(mm);K 指數 30 以上或 CAPE 1000 J/kg 以上容易有雷雨。": [
        "Median of the ECMWF and AIFS ensembles. Wind in m/s, divergence in 10⁻⁵/s (positive means air flowing out aloft, which helps air rise below), advection in °C/day (positive is warm advection). The jet axis column gives the position and speed of the strongest 250 hPa wind relative to the place; the degrees in the pattern column are the longitude distance to the trough line. A 925 wind written “W→NE” means the low-level wind shifted that day, i.e. a front passed. PWAT is precipitable water (mm); a K-index of 30 or more or CAPE of 1000 J/kg or more favours thunderstorms.",
        "ECMWF と AIFS アンサンブルの中央値。風速は m/s、発散は 10⁻⁵/s(正の値は上層で空気が流れ出し、下の上昇を助ける)、移流は °C/日(正の値は暖気移流)。ジェット軸の欄は250 hPaの最大風速の地点に対する位置と風速、谷/尾根の欄の度数は谷の線までの経度差です。925 風の欄が「西→北東」のようになっているのは、その日に下層の風向きが変わった、つまり前線が通過したことを表します。PWAT は可降水量(mm)。K指数30以上または CAPE 1000 J/kg以上で雷雨が起きやすくなります。",
    ],
    "這裡的分析只用單點的數值,看不到系統的形狀。判斷前請對照": [
        "This analysis uses values at a single point and can't show the shape of weather systems. Before drawing conclusions, compare with ",
        "ここでの解析は1地点の数値だけを使っており、システムの形は見えません。判断の前に",
    ],
    "中央氣象署的地面天氣圖": ["CWA surface analysis", "台湾中央気象署の地上天気図"],
    "衛星雲圖": ["satellite imagery", "衛星画像"],
    "與": [" and ", "、"],
    "Tropical Tidbits 的模式圖": ["Tropical Tidbits model maps", "Tropical Tidbits のモデル図"],
    ";有熱帶系統時看": ["; for tropical systems, see ", "と照らし合わせてください。熱帯擾乱の情報:"],
    # 現況表的「對預報的意義」(briefing.current_analysis)
    "氣壓變化不大,天氣型態暫時不變": ["Little pressure change; the pattern holds for now", "気圧の変化が小さく、天気のパターンは当面変わらない"],
    "風向在當天轉變,低層鋒面通過": ["Wind shifts during the day: a low-level front passes", "その日のうちに風向きが変わる:下層の前線が通過"],
    "低層風強且潮濕,迎風面容易有地形雨": ["Strong, moist low-level wind: rain likely on windward slopes", "下層の風が強く湿っており、風上側で地形性の雨が降りやすい"],
    "低層風不強,沒有明顯的水氣輸送": ["Light low-level wind, no notable moisture transport", "下層の風は弱く、目立った水蒸気の流入はない"],
    "溫度平流不明顯": ["No notable temperature advection", "温度移流は目立たない"],
    "中層潮濕,雲可以發展得高": ["Moist mid levels: clouds can grow tall", "中層が湿っており、雲が高く発達できる"],
    "中層乾燥,只有低雲與淺層降雨": ["Dry mid levels: only low cloud and shallow rain", "中層が乾燥しており、低い雲と浅い雨のみ"],
    "中層水氣中等": ["Moderate mid-level moisture", "中層の水蒸気は中程度"],
    "在 588 線(5880 m)以內,副熱帶高壓控制,下沉、穩定": ["Inside the 5880 m line: subtropical high in control, sinking and settled", "5880 m 線の内側:亜熱帯高気圧の支配下で下降気流、安定"],
    "槽前吹偏南風、氣流上升,槽線越近越容易下雨": ["Southerly flow ahead of the trough with rising air; rain grows likelier as the trough nears", "谷の前面で南寄りの風、上昇気流。谷が近づくほど雨が降りやすい"],
    "槽前吹偏北風、氣流上升,槽線越近越容易下雨": ["Northerly flow ahead of the trough with rising air; rain grows likelier as the trough nears", "谷の前面で北寄りの風、上昇気流。谷が近づくほど雨が降りやすい"],
    "槽後氣流下沉,天氣轉穩定": ["Sinking air behind the trough; turning settled", "谷の後面で下降気流、天気は安定に向かう"],
    "槽線在上空,天氣最不穩定的時候": ["Trough overhead: the most unsettled time", "谷が真上にあり、最も不安定な時"],
    "脊線上氣流下沉,天氣穩定": ["Sinking air under the ridge; settled", "尾根の下で下降気流、安定"],
    "氣流平直,沒有明顯的槽脊": ["Flat flow, no clear trough or ridge", "流れは平坦で、目立った谷や尾根はない"],
    "高層輻散不明顯,對降雨沒有額外幫助": ["No notable upper divergence; no extra help for rain", "上層の発散は目立たず、雨を後押ししない"],
    "高層輻散,有利下方空氣上升": ["Upper divergence helps air rise below", "上層の発散が下の空気の上昇を助ける"],
    "高層輻合,不利上升": ["Upper convergence works against rising air", "上層の収束が上昇を妨げる"],
    "大氣不穩定,有對流時可能發展成雷雨": ["Unstable: any convection could become thunderstorms", "大気が不安定で、対流が起これば雷雨に発達しうる"],
    "不穩定度不高,不利深對流": ["Not very unstable; deep convection unlikely", "不安定度は高くなく、背の高い対流は起きにくい"],
    # 垂直結構檢查的結論(briefing 的 coupling)
    "低層舉升與高層條件配合,水氣也深厚,有利較大範圍的降雨。": ["Low-level lifting and upper-level support work together, and moisture is deep: favourable for widespread rain.", "下層の持ち上げと上層の条件がかみ合い、水蒸気も厚い。広い範囲の雨になりやすい。"],
    "低層舉升與高層條件配合,但中層偏乾,雨量受限。": ["Low-level lifting and upper-level support work together, but dry mid levels limit the rain.", "下層の持ち上げと上層の条件はかみ合うが、中層が乾いており雨量は限られる。"],
    "低層舉升與高層條件配合。": ["Low-level lifting and upper-level support work together.", "下層の持ち上げと上層の条件がかみ合っている。"],
    "只有低層的弱舉升、高層不配合,不足以造成降雨,天氣穩定。": ["Only weak low-level lifting without upper support: not enough for rain, settled.", "下層の弱い持ち上げのみで上層が伴わず、雨にはならない。安定。"],
    "低層有舉升、高層不配合,降雨以淺層或地形性為主,集中在迎風面。": ["Low-level lifting without upper support: mostly shallow or terrain-driven rain on windward slopes.", "下層の持ち上げはあるが上層が伴わず、浅い雨や地形性の雨が中心で、風上側に集中。"],
    "高層有利上升,但低層缺少舉升機制,水氣也不足。": ["Upper levels favour rising air, but nothing lifts the low levels and moisture is short.", "上層は上昇に有利だが、下層に持ち上げる仕組みがなく、水蒸気も不足。"],
    "高層有利上升,但低層缺少舉升機制,降雨零星。": ["Upper levels favour rising air, but nothing lifts the low levels: only scattered rain.", "上層は上昇に有利だが、下層に持ち上げる仕組みがなく、雨は散発的。"],
    "高低層都沒有明顯的上升機制,天氣穩定。": ["No clear lifting at any level; settled.", "上層・下層とも目立った上昇の仕組みがなく、安定。"],
    # 模式與系集
    "綜合": ["Blend", "総合"],
    "判斷與理由": ["Verdict & reasons", "判断と理由"],
    "每格依序是高溫、降雨機率、日雨量中位數。各模式整週固定的溫度偏差已先扣掉。": [
        "Each cell shows high, rain chance and median daily rain. Each model's week-long temperature bias has been removed.",
        "各マスは最高気温・降水確率・日降水量の中央値の順です。各モデルの1週間を通じた気温の偏りは差し引いてあります。",
    ],
    "怎麼看這兩張圖": ["How to read these two charts", "2つの図の見方"],
    "上圖紅色是高溫、藍色是低溫,下圖是日雨量(mm),上方的百分比是降雨機率。方框是中間一半的成員(25–75%),細線涵蓋八成(10–90%),粗橫線是中位數。方框越窄,成員越一致、信心越高。系集的離散度通常偏小,實際誤差會比方框寬。": [
        "In the top chart red is the high and blue the low; the bottom chart is daily rain (mm) with the rain chance on top. Boxes hold the middle half of members (25–75%), thin lines cover 80% (10–90%), and the thick line is the median. Narrower boxes mean members agree and confidence is higher. Ensembles are usually under-dispersed, so real errors are wider than the boxes.",
        "上の図は赤が最高気温、青が最低気温、下の図は日降水量(mm)で、上の%は降水確率です。箱は中央の半分のメンバー(25〜75%)、細い線は8割(10〜90%)、太い横線は中央値です。箱が狭いほどメンバーがそろっていて信頼度が高いことを表します。アンサンブルのばらつきは小さめに出やすく、実際の誤差は箱より広くなります。",
    ],
    "還沒有 5 小時以前的預報可以比較。預設地點每 6 小時更新一次,之後這裡會列出每一天的預報改了多少。": [
        "There's no forecast from 5 or more hours ago to compare yet. Default places update every 6 hours; after that, this shows how much each day's forecast has changed.",
        "比較できる5時間以上前の予報がまだありません。既定の地点は6時間ごとに更新され、その後ここに各日の予報がどれだけ変わったかを表示します。",
    ],
    # 不確定性
    "時段": ["Period", "期間"],
    "理由": ["Reasons", "理由"],
    "信心度怎麼算": ["How confidence is scored", "信頼度の計算方法"],
    "信心度由四件事扣分:成員的高溫有多分散、各模式之間差多少、降雨機率是否接近五五波、預報時效有多遠。它是經驗分數,不是命中率;80 以上為高、65 以上中高、50 以上中、35 以上中低。": [
        "Confidence loses points for four things: how spread out the members' highs are, how far apart the models are, how close the rain chance is to 50/50, and how far ahead the day is. It's a rule-of-thumb score, not a hit rate: 80+ is High, 65+ Med-High, 50+ Medium, 35+ Med-Low.",
        "信頼度は4つの点から減点します:メンバーの最高気温のばらつき、モデル間の差、降水確率が五分五分に近いか、予報がどれだけ先か。経験的な点数で的中率ではありません。80以上が高、65以上がやや高、50以上が中、35以上がやや低です。",
    ],
    "情境": ["Scenario", "シナリオ"],
    "內容": ["Outcome", "内容"],
    "發生條件": ["Happens if", "起こる条件"],
    "可能性": ["Likelihood", "可能性"],
    "可能性是成員比例換成的定性描述,不是官方機率。": [
        "Likelihood is a qualitative label from the share of members, not an official probability.",
        "可能性はメンバーの割合を言葉に置き換えたもので、公式の確率ではありません。",
    ],
    "沒有明顯降雨(不到 1 mm)": ["No significant rain (under 1 mm)", "目立った雨なし(1 mm未満)"],
    "少數成員的情況發生": ["The minority of members verifies", "少数メンバーの予想どおりになる"],
    "雲多、降雨或冷空氣提早到達": ["More cloud, rain, or cold air arriving early", "雲が多い、雨、または寒気の到来が早まる"],
    "雲量少或冷空氣延後": ["Less cloud, or cold air arriving later", "雲が少ない、または寒気の到来が遅れる"],
    # 校驗
    "用搜尋欄查的地點沒有保存過去的預報,所以無法校驗。預設地點才有這一頁的內容。": [
        "Places found with search don't keep past forecasts, so they can't be verified. Only default places have this tab.",
        "検索欄で調べた地点は過去の予報を保存していないため検証できません。このタブの内容があるのは既定の地点だけです。",
    ],
    # 白話總結
    "把前面各分頁的高空分析翻成日常用語:每天天氣怎樣、為什麼、該怎麼準備。": [
        "The upper-air analysis from the other tabs in everyday words: what each day looks like, why, and how to prepare.",
        "ほかのタブの上空の解析を日常の言葉に置き換えたものです。毎日の天気、その理由、備え方。",
    ],
    "為什麼:": ["Why: ", "理由:"],
    "怎麼準備:": ["Prepare: ", "備え:"],
    "(各模式對這天的看法不一致,預報可能再變,請之後再確認。)": [
        "(The models disagree about this day; the forecast may change, so check again later.)",
        "(この日はモデルの見解が分かれており、予報が変わる可能性があります。あとで再確認してください。)",
    ],
    "(距離現在較遠,細節還會調整。)": ["(This day is a while off; details will still change.)", "(先の日なので、細部はまだ変わります。)"],
    "高空槽(槽線)": ["Upper trough (trough line)", "上空の気圧の谷(谷の線)"],
    "高空的低壓帶。它靠近時,前方的空氣被迫上升,容易成雲下雨;通過之後轉為下沉,天氣好轉。": [
        "A band of low pressure aloft. As it approaches, air ahead of it is forced up, forming clouds and rain; once it passes, air sinks and the weather improves.",
        "上空の低気圧の帯。近づくと前方の空気が持ち上げられて雲や雨ができやすく、通過すると下降気流になって天気が回復します。",
    ],
    "高空脊、副熱帶高壓": ["Upper ridge, subtropical high", "上空の尾根・亜熱帯高気圧"],
    "高空的高壓帶。空氣下沉、雲長不起來,天氣穩定,夏天常伴隨悶熱。": [
        "A band of high pressure aloft. Air sinks and clouds can't grow, so the weather is settled — often hot and muggy in summer.",
        "上空の高気圧の帯。空気が下降して雲が育たず、天気は安定し、夏は蒸し暑くなりがちです。",
    ],
    "冷空氣和暖空氣的交界。它通過時常有一陣雨,之後風向改變、氣溫下降。": [
        "The boundary between cold and warm air. It often brings a spell of rain as it passes, then the wind shifts and it turns cooler.",
        "寒気と暖気の境目。通過するときにひと雨あることが多く、そのあと風向きが変わって気温が下がります。",
    ],
    "秋冬從北方吹來的涼空氣。迎風的北部和東部多雲有雨,背風的中南部通常晴朗。": [
        "Cool air blowing from the north in autumn and winter. The windward north and east turn cloudy and wet; the sheltered centre and south are usually fine.",
        "秋冬に北から吹く涼しい空気。風上の北部と東部は曇りや雨、風下の中南部はたいてい晴れます。",
    ],
    "約一萬公尺高空的強風帶,時速可超過 200 公里。天氣系統沿著它移動,它靠近時天氣變化快。": [
        "A belt of strong wind about 10 km up that can exceed 200 km/h. Weather systems travel along it, and the weather changes quickly when it's near.",
        "高度約1万mの強風帯で、時速200 kmを超えることもあります。気象システムはこれに沿って動き、近づくと天気が変わりやすくなります。",
    ],
    "高層輻散": ["Upper-level divergence", "上層の発散"],
    "高空的空氣向外流出,像抽風機一樣把下面的空氣往上抽,幫助雲雨發展。相反的「輻合」則會壓抑雲雨。": [
        "Air flowing outward aloft, drawing air up from below like an extractor fan and helping clouds and rain grow. The opposite, convergence, suppresses them.",
        "上空の空気が外へ流れ出し、換気扇のように下の空気を吸い上げて雲や雨の発達を助けること。逆の「収束」は雲や雨を抑えます。",
    ],
    "中層濕度": ["Mid-level humidity", "中層の湿度"],
    "約三千公尺高的空氣有多潮濕。夠濕,雲才能長高、雨才下得久;太乾,就只有低雲和毛毛雨。": [
        "How moist the air is about 3 km up. Moist enough, and clouds grow tall and rain lasts; too dry, and there's only low cloud and drizzle.",
        "高度約3000 mの空気の湿り具合。十分に湿っていれば雲が高く育ち雨も長く続き、乾いていれば低い雲と霧雨だけです。",
    ],
    "衡量大氣容不容易產生雷雨的數字,30 以上表示容易有雷陣雨。": [
        "A number for how readily the air produces thunderstorms; 30 or more means thunderstorms are likely.",
        "雷雨の起きやすさを表す数字で、30以上なら雷雨が起きやすいことを示します。",
    ],
    "風把較暖或較冷的空氣吹過來。暖空氣來會升溫、也容易被抬升成雲;冷空氣來會降溫、天氣轉乾。": [
        "Wind bringing in warmer or colder air. Warm air raises temperatures and is easily lifted into cloud; cold air lowers temperatures and dries the weather out.",
        "風が暖かい空気や冷たい空気を運んでくること。暖かい空気が来ると気温が上がり雲もできやすく、冷たい空気が来ると気温が下がり空気が乾きます。",
    ],
    "系集、成員": ["Ensemble, members", "アンサンブル・メンバー"],
    "同一個模式用稍微不同的起始條件算幾十次,每一次叫一個成員。大家算出來差不多,預報就可信;差很多,就沒把握。": [
        "The same model run dozens of times from slightly different starts; each run is a member. If they agree, the forecast is trustworthy; if they differ a lot, it isn't.",
        "同じモデルを少しずつ違う初期条件で何十回も計算し、1回ごとをメンバーと呼びます。結果がそろえば予報は信頼でき、大きく違えば不確かです。",
    ],
    # 危害類型
    "低壓或熱帶系統": ["Low or tropical system", "低気圧・熱帯擾乱"],
    "較大雨勢": ["Heavier rain", "強めの雨"],
    "雷雨": ["Thunderstorms", "雷雨"],
    "日夜溫差大": ["Big day–night swing", "大きな寒暖差"],
    "大氣不穩定(K 指數 30 以上或 CAPE 1000 J/kg 以上)又有舉升條件,降雨時可能伴隨雷擊與短時強降雨。": [
        "Unstable air (K-index 30+ or CAPE 1000+ J/kg) plus lifting: rain may come with lightning and brief downpours.",
        "大気が不安定(K指数30以上または CAPE 1000 J/kg以上)で持ち上げる条件もあり、雨のときに落雷や短時間の強い雨を伴うおそれ。",
    ],
    # 屬性、圖表標籤
    "主要頁面": ["Main pages", "メインページ"],
    "加入比較的地點": ["Place to add to the comparison", "比較に追加する地点"],
    "搜尋地點": ["Search for a place", "地点を検索"],
    "各時段降雨機率": ["Rain chance by part of day", "時間帯別の降水確率"],
    "每日高低溫的系集分布": ["Ensemble spread of daily highs and lows", "日ごとの最高・最低気温のアンサンブル分布"],
    "每日雨量的系集分布與降雨機率": ["Ensemble spread of daily rain and rain chance", "日ごとの降水量のアンサンブル分布と降水確率"],
    "移除": ["Remove", "削除"],
    "沒有明顯變化,預報穩定。": ["No notable changes; the forecast is steady.", "目立った変化はなく、予報は安定しています。"],
    # 被連結切開的句子之間的標點
    "、": [", ", "、"],
    "。": [".", "。"],
    "先講結論:這一週分成哪幾段、各由什麼天氣系統主導,以及所有地點的逐日預報表。": [
        "Conclusion first: how the week splits into periods, which weather system leads each, and a daily table for every place.",
        "まず結論:今週がいくつの期間に分かれ、それぞれどの気象システムが主導するか、そして全地点の日別予報表。",
    ],
    "搜尋地點:東港、東京、New York": ["Search: Taipei, Tokyo, New York", "地点を検索:台北、東京、New York"],
    "加入比較:東港、東京": ["Add a place: Tainan, Tokyo", "比較に追加:台南、東京"],
    "這一週各地都沒有明顯的降雨系統,天氣穩定。": [
        "No notable rain system anywhere this week; settled weather.",
        "今週は各地とも目立った雨のシステムはなく、安定した天気です。",
    ],
}

# --------------------------------------------------------------------------- #
# 瀏覽器裡才出現的訊息(搜尋、重算、比較表、更新提示)
# --------------------------------------------------------------------------- #

MESSAGES: dict[str, list[str]] = {
    "正在載入分析程式,第一次約需 10–20 秒。": ["Loading the analysis program — about 10–20 seconds the first time.", "解析プログラムを読み込み中です。初回は10〜20秒ほどかかります。"],
    "氣象資料來源暫時忙線(短時間內查詢太多次),等一分鐘。": ["The weather data source is busy (too many requests in a short time). Wait a minute.", "気象データの提供元が混み合っています(短時間の問い合わせが多すぎます)。1分ほどお待ちください。"],
    "今天向氣象資料來源查詢的次數已達上限,明天才能再查。": ["Today's request limit for the weather data source has been reached. Try again tomorrow.", "本日の気象データへの問い合わせ回数が上限に達しました。明日またお試しください。"],
    "連不上網路或資料來源,請確認網路連線。": ["Can't reach the network or the data source. Check your connection.", "ネットワークまたはデータ提供元に接続できません。接続を確認してください。"],
    "分析程式沒有載入成功,可能是網路較慢。": ["The analysis program didn't load, possibly because the connection is slow.", "解析プログラムを読み込めませんでした。回線が遅い可能性があります。"],
    "這個地點沒有可用的預報資料。": ["No forecast data is available for this place.", "この地点の予報データはありません。"],
    "發生預期外的狀況。": ["Something unexpected happened.", "予期しない問題が発生しました。"],
    "沒有可用的資料": ["No data available", "利用できるデータがありません"],
    "請選擇:": ["Choose one:", "選んでください:"],
    "搜尋中": ["Searching…", "検索中…"],
    "至少要選一個地點。": ["Select at least one place.", "地点を1つ以上選んでください。"],
    "再試一次": ["Try again", "もう一度"],
    "正在整理比較表。": ["Building the comparison table.", "比較表を作成中です。"],
    "(可能是雪)": [" (may be snow)", "(雪の可能性)"],
    "背景高度:地面": ["Background: ground level", "背景の高さ:地上"],
}

# --------------------------------------------------------------------------- #
# 白話總結的準備建議(plain._advice 的每一項,網頁上用「、」接起來)
# --------------------------------------------------------------------------- #

ADVICE: dict[str, list[str]] = {
    "出門帶傘": ["take an umbrella", "外出時は傘を"],
    "留意較大雨勢,低窪處小心積水": ["watch for heavier rain and flooding in low spots", "強めの雨に注意し、低い場所の冠水に気をつけて"],
    "帶把傘備用": ["carry an umbrella just in case", "念のため傘を"],
    "包包放把摺疊傘就夠了": ["a folding umbrella in your bag is enough", "折りたたみ傘をかばんに入れておけば十分"],
    "不用帶傘": ["no umbrella needed", "傘は不要"],
    "打雷時避免待在空曠處": ["stay out of open areas if there's thunder", "雷が鳴ったら開けた場所を避けて"],
    "明顯變涼,加件外套": ["noticeably cooler, so add a jacket", "ぐっと涼しくなるので上着を1枚"],
    "早晚偏冷,注意保暖": ["chilly mornings and evenings, so keep warm", "朝晩は冷えるので暖かく"],
    "天氣炎熱,注意防曬和補充水分": ["hot, so use sun protection and drink water", "暑いので日焼け対策と水分補給を"],
    "日夜溫差大,採洋蔥式穿法": ["big day–night swing, so dress in layers", "寒暖差が大きいので重ね着を"],
    "風大,騎車和海邊活動要小心": ["windy, so take care on two wheels and by the sea", "風が強いのでバイクや海辺では注意"],
    "適合戶外活動和曬衣服": ["good for outdoor plans and drying laundry", "外出や洗濯物を干すのに向いている"],
}

# --------------------------------------------------------------------------- #
# 時間軸上每個時段的白話說明(plain.SYSTEMS 的值)
# --------------------------------------------------------------------------- #

SAY: dict[str, list[str]] = {
    "高壓籠罩,天氣穩定、偏暖": ["high pressure in control, settled and warm", "高気圧に覆われ、安定して暖かめ"],
    "高壓籠罩,天氣穩定": ["high pressure in control, settled", "高気圧に覆われ、安定"],
    "高空有低壓帶靠近,天氣轉不穩定": ["low pressure aloft approaching, turning unsettled", "上空の低気圧の帯が近づき、不安定に"],
    "有低壓或冷暖空氣的交界靠近,天氣轉壞": ["a low or front approaching, turning worse", "低気圧や前線が近づき、天気は下り坂"],
    "有低壓或颱風類的系統靠近": ["a low or typhoon-like system approaching", "低気圧や台風のようなシステムが接近"],
    "有低壓靠近,天氣轉壞": ["a low approaching, turning worse", "低気圧が近づき、天気は下り坂"],
    "冷暖空氣的交界通過,有雨、之後轉涼": ["a front passes with rain, then cooler", "前線が通過して雨、そのあと涼しく"],
    "東北風帶來涼空氣,迎風面多雲有雨": ["northeasterlies bring cool air, cloud and rain on windward sides", "北東の風が涼しい空気を運び、風上側は曇りや雨"],
    "東北風增強,變涼、迎風面有雨": ["northeasterlies strengthen, cooler with rain on windward sides", "北東の風が強まり涼しく、風上側は雨"],
    "冷空氣影響,偏涼": ["cold air in place, on the cool side", "寒気の影響で涼しめ"],
    "冷空氣南下,變涼": ["cold air pushes south, turning cooler", "寒気が南下して涼しく"],
    "冷空氣北上,變涼": ["cold air pushes north, turning cooler", "寒気が北上して涼しく"],
    "吹南風,氣溫回升": ["southerly winds, warming up", "南風で気温が上がる"],
    "吹北風,氣溫回升": ["northerly winds, warming up", "北風で気温が上がる"],
    "氣溫回升": ["warming up", "気温が上がる"],
    "東北風減弱,氣溫回升": ["northeasterlies ease, warming up", "北東の風が弱まり気温が上がる"],
    "冷空氣減弱,氣溫回升": ["cold air eases, warming up", "寒気が弱まり気温が上がる"],
    "冷暖空氣的交界靠近,有雨,隔天轉涼": ["a front approaches with rain, cooler the next day", "前線が近づいて雨、翌日は涼しく"],
    "空氣潮濕,容易下雨": ["moist air, rain likely", "空気が湿っていて雨が降りやすい"],
    "高壓逐漸增強,天氣轉穩定": ["high pressure building, turning settled", "高気圧が強まり、天気は安定に向かう"],
    "沒有明顯的天氣系統,天氣穩定": ["no clear weather system, settled", "目立った気象システムはなく安定"],
    "沒有明顯的天氣系統,局部有短暫陣雨": ["no clear weather system, local brief showers", "目立った気象システムはなく、局地的に一時雨"],
}

NOTE = {
    "en": "Menus, tables, charts and figures are in English. Longer explanations written by the analysis (reasoning paragraphs and daily plain-language notes) are still in Traditional Chinese.",
    "ja": "メニュー・表・グラフ・数値は日本語で表示しています。解析が書く長めの説明文(根拠の段落や毎日のやさしい解説)は繁体字中国語のままです。",
}

# --------------------------------------------------------------------------- #
# 程式產生的短句的樣板:{0}、{1}… 由瀏覽器填入數字、日期或已翻好的詞
# --------------------------------------------------------------------------- #

_DIRS = {"北": ["N", "北"], "東北": ["NE", "北東"], "東": ["E", "東"], "東南": ["SE", "南東"],
         "南": ["S", "南"], "西南": ["SW", "南西"], "西": ["W", "西"], "西北": ["NW", "北西"]}

TEMPLATES: dict[str, list[str] | dict[str, list[str]]] = {
    # 通用
    "date": ["{0} ({1})", "{0}({1})"],
    "sep": [", ", "、"],
    "semi": ["; ", "；"],
    "then": [", then ", "、その後"],
    "turn": [" then ", "のち"],
    "colon": [": ", ":"],
    "nsep": ["; ", "。"],
    "end": [".", "。"],
    "period": ["Period {0}", "期間{0}"],
    # 頁首、橫幅、雷達與更新提示
    "anim": ["Animation: {0}", "背景アニメ:{0}"],
    "on": ["On", "オン"],
    "off": ["Off", "オフ"],
    "alt": ["Background height: {0}", "背景の高さ:{0}"],
    "band": {
        "高空 · 約 10 公里 · 250 hPa 噴流": ["Upper air · ~10 km · 250 hPa jet", "上空 · 約10 km · 250 hPa ジェット気流"],
        "中層 · 約 5.5 公里 · 500 hPa": ["Mid levels · ~5.5 km · 500 hPa", "中層 · 約5.5 km · 500 hPa"],
        "低層 · 約 1.5 公里 · 850 hPa 雲層": ["Low levels · ~1.5 km · 850 hPa clouds", "下層 · 約1.5 km · 850 hPa の雲"],
        "地面": ["ground level", "地上"],
    },
    "radar": ["Radar time {0}", "レーダー時刻 {0}"],
    "newer": ["New forecast available (updated {0})", "新しい予報があります(更新 {0})"],
    "stale": ["Data hasn't been updated for {0} hours and may be out of date. ", "データが{0}時間更新されておらず、古い可能性があります。"],
    "updated": ["Updated {0} ({1})", "更新 {0}({1})"],
    "lt1h": ["<1 h ago", "1時間以内"],
    "agoh": ["~{0} h ago", "約{0}時間前"],
    "checked": [", checked {0}", "、確認 {0}"],
    "checkfail": [", the last check failed; will try again", "、確認に失敗しました。のちほど再試行します"],
    "renewfail": ["; recompute failed: {0}", "。再計算に失敗しました:{0}"],
    "renewed": [
        "This place was just recomputed in your browser with the latest data ({0}). Other places still show the update time above; the forecast trend and verification wait for the site's next scheduled update.",
        "この地点はお使いのブラウザで最新データを使って再計算しました({0})。ほかの地点は上の更新時刻のままです。予報の変化傾向と精度検証はサイトの次回の自動更新を待ちます。",
    ],
    "fetching": ["Fetching ensemble data for {0} and analysing.", "{0}のアンサンブルデータを取得して解析しています。"],
    "nofetch": ["Couldn't get the forecast: {0} Tap this place again to retry.", "予報を取得できません:{0}もう一度この地点を押して再試行してください。"],
    "miss": [
        "Couldn't find “{0}”. For Taiwan, enter a township or district in Chinese (e.g. 東港, 恆春鎮); abroad, a city name in Chinese or English (e.g. 東京, Paris), or coordinates such as 35.68,139.69",
        "「{0}」が見つかりません。台湾は郷鎮市区名を中国語で(例:東港、恆春鎮)、海外は都市名を中国語か英語で(例:東京、Paris)、または座標(例:35.68,139.69)を入力してください",
    ],
    "cmpmiss": ["{0} couldn't be added to the comparison this time: {1}", "{0}は今回比較に追加できませんでした:{1}"],
    "cmpfail": ["Couldn't add to the comparison: {0}", "比較に追加できません:{0}"],
    # 數字欄
    "gust": ["{0} (gust {1})", "{0}(突風 {1})"],
    "confn": ["{0} ({1})", "{0}({1})"],
    "confis": ["Confidence: {0}", "信頼度:{0}"],
    "pop": ["Rain chance {0}", "降水確率 {0}"],
    "dry": ["Mostly dry, up to {0} mm", "ほぼ降らない、多くて{0} mm"],
    "about": ["About {0} mm, up to {1}", "約{0} mm、多くて{1}"],
    # 替代情境
    "main": ["{0} (main)", "{0}(主)"],
    "share": ["{0} ({1}% of members)", "{0}(メンバーの{1}%)"],
    "wetsc": ["Rain, about {0}–{1} mm", "雨、降水量は約{0}〜{1} mm"],
    "cool": ["High only about {0}°C", "最高気温は約{0}°Cどまり"],
    "warm": ["High about {0}°C", "最高気温は約{0}°C"],
    "right": ["{0} turns out right", "{0}の予報どおりになる"],
    # 各模式怎麼說
    "mdry": ["{0} drier than the rest, which agree; going with the majority at lower confidence", "{0}は乾き気味で、ほかのモデルは一致。多数意見を採るが信頼度を下げる"],
    "mwet": ["{0} wetter than the rest, which agree; going with the majority at lower confidence", "{0}は湿り気味で、ほかのモデルは一致。多数意見を採るが信頼度を下げる"],
    "msplit": ["Split ({0} wet, {1} dry); undecided", "見解が二分({0}は雨、{1}は少雨)、まだ結論は出ていない"],
    "mleanwet": ["All lean wet, but the chances differ widely", "いずれも雨寄りだが、確率の差が大きい"],
    "mleandry": ["All lean dry, but the chances differ widely", "いずれも少雨寄りだが、確率の差が大きい"],
    "mtemp": ["highs: {0} warmest, {1} coolest, {2}°C apart", "最高気温は{0}が最も高く{1}が最も低い、差は{2}°C"],
    "magree": ["Models agree", "各モデルが一致"],
    "mone": ["Only one model; nothing to compare", "モデルが1つだけで比較できない"],
    # 信心度的理由
    "rspread": ["members' highs spread out ({0}–{1}°C)", "メンバーの最高気温がばらつく({0}〜{1}°C)"],
    "rtgap": ["models' highs differ by {0}°C", "モデル間で最高気温が{0}°C違う"],
    "rpgap": ["models' rain chances differ by {0} points", "モデル間で降水確率が{0}ポイント違う"],
    "rpop": ["unclear whether it will rain (rain chance {0}%)", "雨が降るか不明確(降水確率{0}%)"],
    "rfar": ["far ahead", "予報期間が先"],
    "rtight2": ["members cluster and models agree", "メンバーがまとまり、モデルも一致"],
    "rtight": ["members cluster", "メンバーがまとまっている"],
    # 摘要的時段
    "stage": ["{0}; high {1}°C, low {2}°C, rain chance {3}%.", "{0}、最高気温 {1}°C、最低気温 {2}°C、降水確率 {3}%。"],
    # 摘要的結論與重點
    "lede3": ["The week splits into {0} periods, with changes on {1}. ", "今週は{0}つの期間に分かれ、{1}に天気が変わります。"],
    "ledeflat": ["Little change in the pattern this week: {0}. ", "今週は天気のパターンに大きな変化はありません:{0}。"],
    "watch": ["Watch for {0}. ", "{0}に注意。"],
    "watchitem": ["{1} on {0}", "{0}の{1}"],
    "weakest": ["Least certain: {0}.", "最も不確かなのは{0}。"],
    "hlt": ["Temperature: highs {0}–{1}°C, warmest {2}, coolest {3}; lowest on {4} at about {5}°C.", "気温:最高気温は{0}〜{1}°C、最も暖かいのは{2}、最も涼しいのは{3}。最低気温は{4}の約{5}°C。"],
    "hlswing": ["Big changes: {0} (vs. the day before).", "大きな変化:{0}(前日比)。"],
    "hldown": ["{0} down {1}°C", "{0} {1}°C下降"],
    "hlup": ["{0} up {1}°C", "{0} {1}°C上昇"],
    "hlrain": ["Rain: {0}.", "雨:{0}。"],
    "hlwet": ["{0} likely", "{0} 降水確率が高い"],
    "hlmaybe": ["{0} possible", "{0} 雨の可能性"],
    "hldry": ["{0} mostly dry", "{0} おおむね雨なし"],
    "hlheavy": ["Heavy-rain risk: chance of 50 mm or more in a day {0}.", "大雨リスク:日降水量50 mm以上の確率 {0}。"],
    "hlwind": ["Strong wind: windy on {0}.", "強風:{0}は風が強い。"],
    # 模式與系集、地點頁的說明
    "members": ["{0} {1} members", "{0} {1}メンバー"],
    "mcount": [
        "{0}. Each ensemble carries the same total weight, so one with more members doesn't outweigh one with fewer. ECMWF and AIFS come from the same centre, so they're more likely to be wrong together than either is with GEFS.",
        "{0}。各アンサンブルの重みの合計は同じで、メンバーが多いものが少ないものを押し切ることはありません。ECMWF と AIFS は同じセンターのモデルなので、GEFS とよりも同時に外れやすくなります。",
    ],
    "elev": [
        "Model grid elevation {0} m. The further this is from the real elevation, the larger the temperature error.",
        "モデル格子点の標高 {0} m。実際の地点との標高差が大きいほど、気温の誤差が大きくなります。",
    ],
    "grid": [
        "Forecast taken from the nearest model grid point ({0}; grid spacing about 25 km, so neighbouring towns get similar results), combining {1} ensemble members (the same set of models run {1} times).",
        "予報は最も近いモデル格子点({0}。格子間隔は約25 kmのため、隣の町とはほぼ同じ結果になります)の値で、{1}のアンサンブルメンバー(同じモデル群を{1}回計算)を総合しています。",
    ],
    "dayavg": ["Daily mean for {0}, ensemble median.", "{0}の日平均、アンサンブル中央値。"],
    # 總覽的「為什麼」結論
    "allwet": ["{0}: rain everywhere ({1})", "{0} 各地で雨({1})"],
    "somewet": ["only some areas get rain: {0}", "一部の地域だけ雨:{0}"],
    "restwet": ["On the other days, only some areas get rain: {0}", "そのほかの日は一部の地域だけ雨:{0}"],
    "drystill": ["; {0} mostly settled", "。{0}はおおむね安定"],
    "alldry": ["{0}: settled everywhere", "{0} 各地で安定"],
    "areaw": ["{0} {1}", "{0} {1}"],
    "area": {"北部": ["the north", "北部"], "中部": ["central Taiwan", "中部"], "南部": ["the south", "南部"],
             "東部": ["the east", "東部"], "離島": ["outlying islands", "離島"]},
    # 綜觀分析的表格
    "dir": _DIRS,
    "jetnone": ["None ({0})", "なし({0})"],
    "jetover": ["Overhead {0}", "真上 {0}"],
    "regime": {"槽前": ["Ahead of trough", "谷の前面"], "槽後": ["Behind trough", "谷の後面"],
               "槽線過境": ["Trough passing", "谷が通過"], "脊線上": ["Under ridge", "尾根の下"],
               "平直": ["Flat", "平坦"], "型態不明": ["Unclear", "不明"]},
    "trough": ["{0} (trough {1} {2}°)", "{0}(谷は{1} {2}°)"],
    "sth": ["{0} subtrop. high", "{0} 亜熱帯高気圧"],
    "slp": ["Sea-level pressure {0} hPa", "海面気圧 {0} hPa"],
    "wind": ["{0} wind {1} m/s", "{0}の風 {1} m/s"],
    "tdeg": [", {0}°C", "、{0}°C"],
    "trh": ["{0}°C, humidity {1}%", "{0}°C、湿度 {1}%"],
    "rh": ["Humidity {0}%", "湿度 {0}%"],
    "z": ["{0}, height {1} m", "{0}、高度 {1} m"],
    "jetat": ["Jet axis {0}, {1} m/s", "ジェット軸は{0}、{1} m/s"],
    "jetabove": ["overhead", "真上"],
    "jetn": ["{0}° north", "北に{0}°"],
    "jets": ["{0}° south", "南に{0}°"],
    "nojet": ["No jet (max {0} m/s)", "ジェットなし(最大 {0} m/s)"],
    "pwat": ["Precipitable water {0} mm", "可降水量 {0} mm"],
    "kidx": ["K-index {0}", "K指数 {0}"],
    "cape": ["CAPE {0} J/kg", "CAPE {0} J/kg"],
    "rise": ["Up {0} hPa the next day: high strengthening", "翌日 {0} hPa上昇、高気圧が強まる"],
    "fall": ["Down {0} hPa the next day: low or front approaching", "翌日 {0} hPa下降、低気圧や前線が接近"],
    "wadv": ["Warm advection {0} °C/day: warming and helping air rise", "暖気移流 {0} °C/日、昇温し上昇を助ける"],
    "cadv": ["Cold advection {0} °C/day: cooling, sinking air", "寒気移流 {0} °C/日、降温し下降気流"],
    # 滑鼠移上去的說明
    "part": {"凌晨": ["overnight", "未明"], "上午": ["morning", "午前"], "下午": ["afternoon", "午後"], "晚上": ["evening", "夜"]},
    "tpop6": ["Rain chance {0}% (≥{2} mm within {1} h)", "降水確率 {0}%({1}時間に{2} mm以上)"],
    "theavy": ["≥{0} mm (umbrella) {1}%, ≥{2} mm (heavy) {3}%", "{0} mm以上(傘が必要){1}%、{2} mm以上(強い雨){3}%"],
    "theavy1": ["≥{0} mm (umbrella) {1}%", "{0} mm以上(傘が必要){1}%"],
    "tamt": ["Median rain {0} mm, wet case {1} mm", "降水量の中央値 {0} mm、多い場合 {1} mm"],
    "ttemp": ["Temperature {0}°C (range {1}–{2})", "気温 {0}°C(範囲 {1}〜{2})"],
    "thi": ["High {0}°C (10–90% range {1}–{2})", "最高 {0}°C(10〜90%の範囲 {1}〜{2})"],
    "tlo": ["Low {0}°C (range {1}–{2})", "最低 {0}°C(範囲 {1}〜{2})"],
    "tpopamt": ["Rain chance {0}%, median {1} mm, wet case {2} mm", "降水確率 {0}%、降水量の中央値 {1} mm、多い場合 {2} mm"],
    "tdist": ["{0}: median {1}°C, half of members {2}–{3}, 80% {4}–{5}", "{0}:中央値 {1}°C、半数のメンバーが{2}〜{3}、8割が{4}〜{5}"],
    "hi": ["High", "最高気温"],
    "lo": ["Low", "最低気温"],
    "tpop1": ["Rain chance {0}% (share of members with ≥1 mm in the day)", "降水確率 {0}%(日降水量1 mm以上のメンバーの割合)"],
    "tamtd": ["Median rain {0} mm, half of members {1}–{2}, wet case {3}", "降水量の中央値 {0} mm、半数のメンバーが{1}〜{2}、多い場合 {3}"],
    "tsky": ["{0}, high {1}°C, low {2}°C", "{0}、最高 {1}°C、最低 {2}°C"],
    "tpopc": ["Rain chance {0}%, confidence {1}", "降水確率 {0}%、信頼度{1}"],
}

WEEKDAYS = {"en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "ja": ["月", "火", "水", "木", "金", "土", "日"]}
