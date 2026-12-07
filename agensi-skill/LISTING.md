# 上架用的文案與表單答案

照「最低成本丟出去」的策略寫的:老實講它能做什麼、不能做什麼,不做行銷語言。
下面英文區塊直接複製貼上即可;中文是給你看的註解。

上傳的檔案是 `video-podcast-deep-summary.zip`(23.0 KB,9 檔)。
重建:`python tests/build_package.py`

---

## Name

```
video-podcast-deep-summary
```

註:全站唯一、先佔先贏,所以這個名字能不能用是第一個會卡住的地方。

## One-line description

```
Turn a long video or podcast into a timestamped summary you can trust — and know what it will cost before you spend anything.
```

## Full description

```
Reads a YouTube video, a podcast episode or any audio URL and writes a
four-part summary: the whole thing in one sentence, a timestamped outline,
the concrete figures and names worth keeping, and what is contested or
unanswered.

What makes it different from asking for a summary directly:

- It checks the source before it spends. A free pre-flight call tells it
  whether the recording has actually finished, how long it is, and whether
  captions exist. A livestream still in progress is refused rather than sent
  to a paid speech-to-text tool that would bill for a recording with no end.
- It prefers captions the creator wrote over machine-generated ones, in any
  language. Machine tracks mangle exactly what a summary is read for. On one
  real test, the machine track of a finance show reported an index closing at
  102 points when it closed at 10,002, and described a central-bank operation
  as the opposite of what it was. The creator-written track of the same video
  got all of it right.
- Every timestamp is real. The summary may only cite times that exist in the
  transcript, zero-padded, so [01:07:20] is never ambiguous. Where the
  captions have a hole, the summary says so instead of filling it in.
- It tells you the price first. If a recording has no captions, speech-to-text
  is quoted in dollars before anything is spent.
- It covers the whole recording. The outline has to reach the end, not stop
  two-thirds in, and no long stretch may pass without an entry.

Four bundled Python scripts do the deterministic work locally and cost
nothing: caption de-duplication (rolling auto-captions are roughly half
repetition), marker-safe chunking for long recordings, RSS/Atom feed reading,
and the free YouTube pre-flight check. The summarizing is done by your own
agent, so there is no API key and no subscription here.

Typical cost for a video that publishes captions: about $0.002. Without
captions, speech-to-text runs about $0.0048/minute — roughly $0.90 for three
hours — and you are asked before it is spent.

What it will not do: monitor a live stream as it happens, post anywhere, run
on a schedule, or download media. It reads a finished recording and gives you
back text.

Needs Python 3 for the bundled scripts. No account, no key, no third-party
service of your own.
```

## 其他欄位

| 欄位 | 填什麼 | 註 |
| --- | --- | --- |
| 價格 | **$5** | 先用低於中位數($9.99)的價格換流量;賣得動再往上調 |
| Requires | `Python 3` | 四支 script 都只用標準庫 |
| Needs access to | 留空 | 買家不用連任何第三方帳號 |
| Agensi tools | Captions of a YouTube video / YouTube Video Transcript / ElevenLabs Speech to Text | 選配:YouTube Video Transcript (Provenance)、Fish Audio Transcribe Audio、Exa podcast search |
| Category | 若有「Research」或「Productivity」就選,沒有就選最接近的 | |

## 只有你能做的步驟

這幾步我不能代勞,順序照這樣走:

1. **註冊 / 登入 Agensi。** 帳號、密碼、驗證碼都要你自己來——我不會輸入
   密碼或驗證碼,也不會替你建帳號。
2. **接受服務條款。** 要你自己讀自己按。特別留意兩件事:平台抽成多少,
   以及上架後**他們對你的內容取得什麼授權**(能不能轉授權、你能不能下架)。
   這是整件事唯一真正不可逆的部分。
3. **設定收款方式。** 銀行或金流資料我不會碰。
4. **上傳 ZIP、貼上上面的文案、定價 $5、送審。** 審查約 24–48 小時。

送出之後就不要管它了。三個月後回頭看數字再決定要不要投入。

## 一個上架前該想清楚的風險

`pkg/references/` 是從主專案的 `_vod_prompt`、`glossary.py`、
`_summarize_long_audio` 手工改出來的**副本**。一旦有買家,你就有兩份會各自
長歪的摘要規則,而且買家回報的問題你得維護。這是上架真正的成本,不是那
一個晚上。
