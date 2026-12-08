"""網站多語系支援(繁體中文 / English / 日本語)。

採「方案 A」設計:不改動底層氣象分析模組,HTML 預設仍輸出完整繁體中文(兼顧無 JS 與既有測試),
在頁首提供語言切換鈕(繁中 / EN / 日本語),於瀏覽器端即時切換介面、時間軸、一覽表、橫幅、
雷達、表頭、常見台灣地名與所有綜觀系統用語,並保留原始中文文字以便隨時無損切回。
"""

from __future__ import annotations

import json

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
html:not([lang="zh-Hant"]) .pcol em{width:auto;font-size:9.5px}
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
    "日本氣象廳": ["JMA Nowcast", "気象庁ナウキャスト"],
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

# 綜觀系統用語(對應 plain.SYSTEMS 的所有 18 個系統,可自動組合「→」與「、」)
SYSTEMS: dict[str, list[str]] = {
    "副熱帶高壓籠罩": ["Subtropical high", "亜熱帯高気圧に覆われる"],
    "高壓脊籠罩": ["Upper ridge", "高気圧の尾根に覆われる"],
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
}

I18N_JS = (
    r"""
(function(){
const EX=__EXACT__,SYS=__SYSTEMS__;
const WK={en:['Mon','Tue','Wed','Thu','Fri','Sat','Sun'],ja:['月','火','水','木','金','土','日']};
const WZ='一二三四五六日',ORD='一二三四五六七八九';
const CONF={en:{'高':'High','中高':'Med-High','中':'Medium','中低':'Med-Low','低':'Low'},
 ja:{'高':'高','中高':'やや高','中':'中','中低':'やや低','低':'低'}};
const PH={
 q:{zh:'搜尋地點:東港、東京、New York',en:'Search: Taipei, Tokyo, NYC',ja:'地点検索：台北・東京・NYC'},
 addq:{zh:'加入比較:東港、東京',en:'Add place: Tokyo, Tainan',ja:'比較に追加：東京・台南'}
};
const NOTE={
 en:'Interface, timeline, tables, and weather system terms are shown in English; detailed narrative analysis remains in Traditional Chinese.',
 ja:'UI・タイムライン・一覧表・主な気象用語を日本語で表示しています（詳細な文章解説は繁体字中国語のままです）。'
};
const btns=[...document.querySelectorAll('#lang button[data-lang]')];
const note=document.getElementById('langnote');
const orig=new WeakMap();
let lang='zh';
try{const s=localStorage.getItem('lang');if(s==='en'||s==='ja')lang=s}catch(e){}
const idx=()=>lang==='en'?0:1;
function trExact(t){const v=EX[t];return v?v[idx()]:null}
function trSys(t){
 if(!t)return null;
 if(SYS[t])return SYS[t][idx()];
 if(t.includes('→')||t.includes('、')){
  let hit=false;
  const out=t.split('→').map(seg=>{
   const s=seg.trim();
   if(SYS[s]){hit=true;return SYS[s][idx()]}
   return s.split('、').map(p=>{const k=p.trim();if(SYS[k]){hit=true;return SYS[k][idx()]}return p}).join(lang==='en'?', ':'・');
  }).join(' → ');
  if(hit)return out;
 }
 return null;
}
function trDynamic(raw){
 const t=raw.trim();if(!t)return null;
 let r=trExact(t)||trSys(t);if(r)return r;
 let m;
 if((m=t.match(/^全天降雨\s*(\d+%)$/))){return (lang==='en'?'Rain ':'降水 ')+m[1]}
 if((m=t.match(/^降雨機率\s*(\d+%)$/))){return (lang==='en'?'Rain ':'降水確率 ')+m[1]}
 if((m=t.match(/^降雨\s*(\d+%)$/))){return (lang==='en'?'Rain ':'降水 ')+m[1]}
 if((m=t.match(/^信心度(中高|中低|高|中|低)$/))){return (lang==='en'?'Conf: ':'信頼度 ')+CONF[lang][m[1]]}
 if((m=t.match(/^時段([一二三四五六七八九])(?:\s+(.*))?$/))){
  const n=ORD.indexOf(m[1])+1,rest=m[2]?' '+trDateSpan(m[2]):'';
  return (lang==='en'?'Period ':'期間 ')+n+rest;
 }
 if((m=t.match(/^(.*?)\s*·\s*(今天|明天|接下來|最近一筆)\s+(\d+\/\d+)$/))){
  const who=trExact(m[1])||m[1],w=trExact(m[2])||m[2];
  return who+' · '+w+' '+m[3];
 }
 if((m=t.match(/^(今天|明天|接下來|最近一筆)\s+(\d+\/\d+)$/))){
  return (trExact(m[1])||m[1])+' '+m[2];
 }
 if((m=t.match(/^背景動畫:(開|關)$/))){
  return lang==='en'?'3D Sky: '+(m[1]==='開'?'On':'Off'):'背景アニメ:'+(m[1]==='開'?'オン':'オフ');
 }
 if((m=t.match(/^雷達時間\s+(.*)$/))){return (lang==='en'?'Radar ':'レーダー時刻 ')+m[1]}
 if((m=t.match(/^有新的預報\(更新於\s+(.*)\)$/))){return lang==='en'?'New forecast available ('+m[1]+')':'新しい予報があります（'+m[1]+'）'}
 if((m=t.match(/^更新於\s+([^(]+)\(([^)]+)\)(.*)$/))){
  const ago=m[2]==='不到 1 小時前'?(lang==='en'?'<1h ago':'1時間以内'):m[2].replace(/^約\s*(\d+)\s*小時前$/,lang==='en'?'~$1h ago':'約$1時間前');
  const tail=m[3].replace(/,上次檢查\s*/g,lang==='en'?', checked ':', 確認 ');
  return (lang==='en'?'Updated ':'更新 ')+m[1]+' ('+ago+')'+tail;
 }
 if((m=t.match(/^(\d+)\(陣風\s*(\d+)\)$/))){return m[1]+(lang==='en'?' (gust ':' (突風 ')+m[2]+')'}
 if((m=t.match(/^(中高|中低|高|中|低)\((\d+)\)$/))){return CONF[lang][m[1]]+' ('+m[2]+')'}
 if((m=t.match(/^(\d+\/\d+)\(([一二三四五六日])\)$/))){
  const w=WK[lang][WZ.indexOf(m[2])];return m[1]+' ('+w+')';
 }
 return null;
}
function trDateSpan(s){
 return s.replace(/(\d+\/\d+)\(([一二三四五六日])\)/g,(_,d,w)=>d+'('+WK[lang][WZ.indexOf(w)]+')');
}
function walkText(root){
 const tw=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let n;
 while((n=tw.nextNode())){
  const p=n.parentElement;
  if(!p||p.tagName==='SCRIPT'||p.tagName==='STYLE'||p.closest('#lang'))continue;
  if(!orig.has(n))orig.set(n,n.nodeValue);
  const src=orig.get(n);
  if(lang==='zh'){if(n.nodeValue!==src)n.nodeValue=src;continue}
  // 星期單字(位在日期欄位 <b>11/14<span>六</span></b> 或 <th data-day><span>六</span></th>)
  const trimmed=src.trim();
  if(trimmed.length===1&&WZ.includes(trimmed)&&p.tagName==='SPAN'&&p.parentElement&&(p.parentElement.hasAttribute('data-rel')||p.parentElement.hasAttribute('data-day'))){
   n.nodeValue=WK[lang][WZ.indexOf(trimmed)];continue;
  }
  const lead=src.match(/^\s*/)[0],trail=src.match(/\s*$/)[0];
  const out=trDynamic(trimmed);
  if(out!==null)n.nodeValue=lead+out+trail;
  else if(n.nodeValue!==src)n.nodeValue=src;
 }
}
function apply(){
 document.documentElement.lang=lang==='zh'?'zh-Hant':lang;
 btns.forEach(b=>b.setAttribute('aria-pressed',b.dataset.lang===lang));
 if(note){note.hidden=lang==='zh';if(lang!=='zh')note.textContent=NOTE[lang]}
 const q=document.getElementById('q'),aq=document.getElementById('addq');
 if(q)q.placeholder=PH.q[lang];if(aq)aq.placeholder=PH.addq[lang];
 walkText(document.body);
 // 同步更新網頁標題
 if(lang!=='zh'){
  const t=document.title.split('|');
  document.title=(trExact(t[0].trim())||t[0].trim())+' | '+EX['一週天氣預報'][idx()];
 }
}
btns.forEach(b=>b.addEventListener('click',()=>{
 lang=b.dataset.lang;
 try{localStorage.setItem('lang',lang)}catch(e){}
 apply();
}));
window.i18nApply=apply;
window.i18nLang=()=>lang;
addEventListener('hashchange',()=>setTimeout(apply,10));
if(lang!=='zh')apply();
})();
"""
    .replace("__EXACT__", json.dumps(EXACT, ensure_ascii=False, separators=(",", ":")))
    .replace("__SYSTEMS__", json.dumps(SYSTEMS, ensure_ascii=False, separators=(",", ":")))
)
