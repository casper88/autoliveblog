# Agensi 試打包:Video & Podcast Deep Summary

把 autoliveblog 的 **VOD / podcast 摘要**那條線,拆成一支符合 Agensi 上架規則的
skill。直播監看沒有包進來——skill 跑在買家的 agent session 裡,沒有常駐程序、沒有
背景任務、不能在買家機器上安裝東西,直播那套技術上過不了。

送審用的檔案是 `video-podcast-deep-summary.zip`（23.0 KB，9 個檔）。
重建與檢查：`python tests/build_package.py`

## 包了什麼

```
SKILL.md                          主指令:觸發條件、六步流程、失敗處理
references/summary-contract.md    四段式輸出規格、[HH:MM:SS] 規則、涵蓋度檢查
references/long-recording.md      超長錄音的 map-reduce 與「缺口不得補洞」規則
references/agensi-tools.md        用哪個工具、多少錢、報價話術
references/glossary.md            同音字修正:什麼時候建、怎麼建、怎麼用
scripts/youtube_status.py         花錢前先問：直播中？多長？字幕人寫還是機器？
scripts/normalize_transcript.py   VTT/SRT/JSON/純文字 → 統一時間戳逐字稿
scripts/chunk_transcript.py       依標記切成帶絕對時間範圍的段落
scripts/fetch_podcast_feed.py     RSS/Atom → 最新集數與音檔網址(純標準庫)
```

四支 script 都只用 Python 標準庫、不連網(只有 youtube_status.py 與 feed reader 會對你指定的那一個
URL 發出請求)、每支都遠低於 20 KB,且互不相依——Agensi 的 script 是各自寫進暫存檔單獨執行
的,讀不到彼此。

## 真正搬過去的是什麼

程式碼不是重點,`autoliveblog/summarizer.py` 裡那幾條用幾百小時換來的規則才是:

| 原始位置 | 搬成 |
| --- | --- |
| `_vod_prompt` 的 `span` 段落 | 必報總長 + 大綱必須走到結尾,防「只摘開頭」 |
| 零填充 `[HH:MM:SS]` 的註解 | contract 的硬規則,防 `[35:00]` 被讀成 35 秒 |
| 「段落標題只描述、不給範本」 | contract 明寫理由,防英文摘要冒出中文標題 |
| `_summarize_long_audio` 的 `gap_note` | 缺口只在結尾聲明、絕不留佔位文字 |
| `subtitles.parse_vtt` 的逐行去重 | normalize script,滾動字幕會讓長度翻倍 |
| `glossary.py` | 整份 glossary.md 方法論 |

## 跟原專案最大的差別

買家不需要任何 API key。字幕用 Agensi 的工具抓(一次約 $0.0022),沒字幕才退回
speech-to-text(每分鐘約 $0.0048,直接吃 URL,不必下載或轉檔),**摘要本身由買家的
agent 自己寫,不花錢**。所以一支三小時、有字幕的影片,全程付費面只有不到半分錢。

Gemini / OpenAI 雙引擎、ffmpeg、yt-dlp 全部不需要。

## 送審前先自己測

```powershell
C:\Users\OMEN\anaconda3\python.exe tests\build_package.py
```

```powershell
C:\Users\OMEN\anaconda3\python.exe pkg\scripts\youtube_status.py https://www.youtube.com/watch?v=szovDslbTLA
```

```powershell
C:\Users\OMEN\anaconda3\python.exe pkg\scripts\normalize_transcript.py tests\fixtures.vtt --stats
```

```powershell
C:\Users\OMEN\anaconda3\python.exe tests\make_long_transcript.py | C:\Users\OMEN\anaconda3\python.exe pkg\scripts\chunk_transcript.py --list
```

`tests/` 裡的 fixture 覆蓋了:滾動字幕重複、cue 內以 NOTE 開頭的台詞、毫秒與秒的
時間單位、跨一小時的時間戳、RSS 與 Atom、非 ASCII 標題、壞 XML、非 http 協定。
這些都是打包過程中真的踩到的 bug,不是裝飾。

## 拿真實影片跑過一遍的結果(2026-12-05)

完整紀錄在 [`tests/real-run-7FXOUkCMzDQ.md`](tests/real-run-7FXOUkCMzDQ.md)。
用「游庭皓的財經皓角 2026/12/4」(36:10)跑字幕路徑:

- 376 KB 原始 VTT → 41 KB 逐字稿(滾動字幕重複清掉 89%),跳距
  `00:00:22–00:36:08` 對得上真實片長。
- 切段器在真實資料上 **6,641/6,641 字、70/70 個標記零遺失**。
- 摘要引用的 39 個時間戳 **全部真實存在於逐字稿,0 個是編的**;四個標題自動寫成
  中文(沒被 contract 的英文標籤帶走);最後一條大綱落在距結尾 1.1 分鐘處,
  最大空隙 3.6 分鐘。

這輪實跑又抓到三件事,都已修:

1. **HTML entity 沒解碼**。真實字幕帶 `&amp;` 與 `&gt;`,摘要裡會出現
   `S&amp;P 500`;財經內容裡的 `&gt; 5%` 更是直接壞掉。
2. **標點前多一個空格**。YouTube 把詞級時間寫成 `Today<c> ,</c>`,拆掉標籤就
   變成 `Today , we`。
3. **沒有任何關卡檔住直播**——最重要的一個。詳見下一節。

## 為什麼多了 youtube_status.py

測試用的是你丟來的**正在直播**的網址。舊版 SKILL.md 雖然寫了「不要用於進行中的
直播」,卻沒給 agent 任何**判別方式**。實際路徑是:

> Step 1 看網址 → 跟 VOD 長得一模一樣 → Step 2a 抓字幕 → 空的
> → 舊 2a.3「落回 speech-to-text」→ 對一個**永遠不會結束**的串流發出付費呼叫。

而「字幕拿不到」在「還在直播」與「關了字幕」兩種情況下長得一模一樣,但正確做法
完全相反。Agensi 的工具清單裡**沒有任何一支**會告訴你是不是直播、片長多少。所以
補了一支免費的前置檢查(一次未認證 GET,純標準庫),直播回 exit 3 擋住流程。實測:

| 網址 | 結果 |
| --- | --- |
| 你的直播 `szovDslbTLA` | exit **3**,擋住,說明原因 |
| 有字幕 VOD `7FXOUkCMzDQ` | exit 0,`00:36:10`,`zh-TW, en (machine)` |
| 無字幕 3 小時存檔 `9rAer3bsg8k` | exit 0 + 先報價「約 $0.90」 |

順手補到一件更值錢的事:它還會講字幕是人寫還是機器生的。測試那支影片
**有一條作者手寫的 `zh-TW` 軌**,而我第一次跑的時候抓到的是機器英文軌。
這支 script 同時省下付費 provenance 版的 $0.0041。

## 挑對字幕軌值多少錢(2026-12-06,A/B 實測)

同一支影片、同一套 script、同一份 contract,只換字幕軌再跑一次。完整對照在
[`tests/track-comparison-7FXOUkCMzDQ.md`](tests/track-comparison-7FXOUkCMzDQ.md),
新摘要在
[`tests/real-run-7FXOUkCMzDQ-zhTW.md`](tests/real-run-7FXOUkCMzDQ-zhTW.md)。

四大指數收盤是決定性的一段。機器軌給的點位三個全壞,而人寫軌的點數、百分比、
點位三者同時成立:

| | 機器英文軌 | 作者手寫中文軌 | 用點數回推漲跌幅 |
| --- | --- | --- | --- |
| 標普 | +4.7 點,**74,005** | +4.7 點,+0.06%,7,405 | +0.064% ✓ |
| 納指 | +84 點,**2,473** | +84 點,+0.34%,24,773 | +0.340% ✓ |
| 費半 | +375 點,**102** | +375 點,+3.9%,10,002 | +3.896% ✓ |

另外三處是意思被改掉,不是拼字問題:機器軌把「25年以來最大」譯成
「largest in 25 years」(差了二十四年)、把附買回寫成 `reverse repo`
(方向相反)、把 GDP 初估 3.4% 寫成 4%。還有三個專有名詞在整份英文逐字稿裡
出現 0 次,其中一個是「華許」——而「聯準會想緊也不敢緊」這個結論在原文裡
是講給他聽的。

也有兩件事要誠實講:

- **人寫字幕不是完美字幕。** 作者自己把法務長寫成提姆泰德 / 泰特 / TED 三種,
  把輝達打成「會達」,把「資安」多處打成「治安」;[00:26:10] 的「Riverton」
  依上下文應是 Louis Vuitton,而機器軌反而拼對了。
- **人寫軌有個洞。** 主持人播放聽證原聲片段的那兩分鐘,作者沒上字幕,機器軌
  有。所以 SKILL.md 補了一條:人寫軌優先,但標記跳空一分鐘以上要在摘要裡講明
  那段沒有字幕,不要去描述片段內容。

順帶一個與語言無關的好處:中文字元密度高,12,825 字一段就讀完,不必
map-reduce,所以細節不會在 reduce 階段流失——第一次跑的摘要就漏掉了幾件
逐字稿裡其實有的事(他曾辭職並重新出任執行長、泰國 25 億美元轉運案)。

## 對你自己的內容而言的一個現實發現

你丟的「2140 加密社群」頻道,**歷史存檔全部沒有字幕**(抽了三支,只有
`live_chat`)。意思是這類內容永遠跑不到便宜的字幕路徑:三小時一集要約
**$0.90**,而不是半分錢。對財經/加密直播此類「開台就講三小時、且很少人開字幕」
的類型,這是買家真正會遇到的成本,不是例外。

## 上架表單要填的東西

| 欄位 | 建議填法 |
| --- | --- |
| Name | `video-podcast-deep-summary`(全站唯一,先佔先贏) |
| 價格 | 建議 **$5–9 一次買斷**。帶工具的付費 skill 中位數是 $9.99;但平台上架數(37,500)比使用者數(31,500)還多,先低價或免費觀察流量更實在 |
| Requires | `Python 3`(跑四支 script);其餘無 |
| Needs access to | 留空——不需要買家連任何第三方帳號 |
| Agensi tools(最多 10) | Captions of a YouTube video / YouTube Video Transcript / YouTube Video Transcript (Provenance) / ElevenLabs Speech to Text。選配:Fish Audio Transcribe Audio、Exa podcast search |
| 審查 | 自動掃描 + 真人,24–48 小時 |

**台灣要先處理收款**:付費 skill 必須先設好收款方式才能上架,而 Stripe 不開放台灣,
所以得走 Zoneless 領 Solana 上的 USDC,每筆押 14 天、累積 $3.50 才放款。不想碰加密
貨幣的話,只能先用免費上架看流量。

## 誠實的預期

這支 skill 本身我認為夠好——它解決的是真問題,而且方法論是打過仗的。但平台的供需
比(上架品項多於使用者)說明:**把它當成一次低成本實驗,不要當成收入規劃**。沉沒成本
就是打包的這幾小時,已經花完了。

原專案的核心價值(直播即時監看、Telegram 推播、看盤畫面重讀)留在 GitHub,那才是
autoliveblog 真正無法被取代的部分。
