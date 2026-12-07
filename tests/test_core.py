"""核心純函式的單元測試:字幕解析、秒數解析、辭典、工具函式、費用計算。"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from autoliveblog import glossary, stats
from autoliveblog.live import _fmt_elapsed, _safe_name
from autoliveblog.subtitles import parse_vtt, to_transcript
from autoliveblog.summarizer import _hms, _parse_seconds_list, _transcript_span

VTT = """WEBVTT
Kind: captions
Language: zh-TW

00:00:01.000 --> 00:00:03.000
第一句話

00:00:03.000 --> 00:00:05.000
第一句話
第二句話

00:00:05.000 --> 00:00:07.500
第二句話
第三句話

00:01:10.000 --> 00:01:12.000
<c>帶標籤的</c>句子
"""


def test_parse_vtt_dedupes_rolling_captions(tmp_path):
    p = tmp_path / "test.vtt"
    p.write_text(VTT, encoding="utf-8")
    cues = parse_vtt(p)
    joined = " ".join(text for _, text in cues)
    assert joined.count("第一句話") == 1
    assert joined.count("第二句話") == 1
    assert joined.count("第三句話") == 1
    assert "帶標籤的句子" in joined  # HTML 標籤要剝掉
    assert cues[0][0] == pytest.approx(1.0)


def test_to_transcript_inserts_time_markers(tmp_path):
    p = tmp_path / "test.vtt"
    p.write_text(VTT, encoding="utf-8")
    text = to_transcript(parse_vtt(p), marker_interval=30)
    assert "[0:01]" in text
    assert "[1:10]" in text  # 超過 30 秒間隔要有新標記


def test_parse_seconds_list_tolerates_formats():
    assert _parse_seconds_list([45, "90", "1:30", "abc", 999], 120) == [45, 90, 90]
    assert _parse_seconds_list(None, 120) == []
    assert _parse_seconds_list([], 120) == []
    assert _parse_seconds_list([0, 120], 120) == [0, 120]  # 邊界值含端點


def test_fmt_elapsed():
    assert _fmt_elapsed(0) == "0:00"
    assert _fmt_elapsed(125) == "2:05"
    assert _fmt_elapsed(3661) == "1:01:01"


def test_safe_name_strips_illegal_chars():
    assert "/" not in _safe_name('a/b\\c:d*e?f"g<h>i|j')
    assert len(_safe_name("超" * 100, limit=60)) <= 60


def test_hms_is_unambiguous_and_deep_linkable():
    """時間戳格式的契約:零填充 HH:MM:SS,而且必須能被網頁的跳轉正則解析。

    先前用 {小時}:{分鐘} 產生的 '0:51' 被模型當成 51 秒,導致長影片只總結開頭;
    後來改用中文「第 N 分鐘」又讓網頁的時間戳連結失效。這個測試同時守住兩者。
    """
    assert _hms(3075) == "00:51:15"
    assert _hms(300) == "00:05:00"
    assert _hms(3900) == "01:05:00"
    # 網頁 openHist() 用這個正則把時間戳變成可跳轉連結,格式必須相容
    rx = re.compile(r"\[(\d+):(\d{2})(?::(\d{2}))?\]")
    for secs in (0, 300, 2600, 3900):
        m = rx.fullmatch(f"[{_hms(secs)}]")
        assert m, f"{_hms(secs)} 無法被跳轉正則解析"
        h, mi, s = m.groups()
        assert int(h) * 3600 + int(mi) * 60 + int(s) == secs


def test_transcript_span_reads_last_timestamp():
    assert _transcript_span("[0:30] a [45:12] b") == 2712
    assert _transcript_span("[00:05:00] a [01:05:00] b") == 3900
    assert _transcript_span("沒有時間標記") == 0.0


def test_subtitle_body_starting_with_note_is_kept(tmp_path):
    """標頭過濾器只能作用在 cue 之外:講者說的話以 NOTE 開頭時不該被吃掉。"""
    vtt = ("WEBVTT\nKind: captions\n\n"
           "00:00:01.000 --> 00:00:03.000\n"
           "NOTE this number matters\n\n"
           "00:00:03.000 --> 00:00:05.000\n"
           "Language: is not a header here\n")
    p = tmp_path / "t.vtt"
    p.write_text(vtt, encoding="utf-8")
    joined = " ".join(t for _, t in parse_vtt(p))
    assert "NOTE this number matters" in joined
    assert "Language: is not a header here" in joined


def test_subtitle_track_priority_prefers_original():
    """字幕軌順序。這個測試原本自己複製了一份排序運算式,所以不管正式程式怎麼
    錯都測得過——人工字幕會被 automatic_captions 裡的 -orig 軌蓋掉,而這個
    bug 從 2026-07-25 初版就在。現在直接呼叫正式程式的 candidate_langs。"""
    from autoliveblog.ytdl import candidate_langs as pick

    # 英文影片 + YouTube 自動產生的一堆機翻軌 → 必須挑原文軌
    assert pick(set(), {"en-orig", "zh-Hant", "zh-Hans", "en", "ja"})[0] == "en-orig"
    # 有人工上傳字幕時,人工優先於機翻
    assert pick({"en"}, {"zh-Hant", "zh-TW"})[0] == "en"
    # 中文影片仍照偏好語言挑
    assert pick({"zh-TW", "en"}, set())[0] == "zh-TW"

    # 這就是漏掉的那個組合,也是實際會發生的那一個:中文發音的節目,作者上了
    # 人工 zh-TW,YouTube 另外給一條機器聽寫的 en-orig。-orig 不能越過人工軌,
    # 否則摘要是從機器英文軌寫出來的——指數點位會整個錯掉。
    assert pick({"zh-TW"}, {"en-orig", "zh-Hant", "ja"})[0] == "zh-TW"
    # 人工軌自己帶 -orig 時仍然最優先
    assert pick({"ja-orig", "en"}, {"en-orig"})[0] == "ja-orig"
    # 自動軌內部仍然 -orig 優先,人工池空的時候行為不變
    assert pick(set(), {"zh-TW", "ja-orig"})[0] == "ja-orig"
    # 同一語言同時有人工與自動版本 → 只出現一次,且留在人工的位置
    cand = pick({"zh-TW"}, {"zh-TW", "en-orig"})
    assert cand[0] == "zh-TW" and cand.count("zh-TW") == 1


def test_dead_fallback_does_not_pin_engine(monkeypatch):
    """備援餘額耗盡時要停用它並回到主引擎。

    實際事故:Gemini 撞每分鐘限流 → 切到 OpenAI → OpenAI 餘額 $0 →
    十分鐘冷卻期把引擎釘在死掉的備援上,一場直播 33 分鐘全部失敗。
    """
    from autoliveblog import config
    from autoliveblog.summarizer import AutoSummarizer

    # _call 只在「有 OpenAI 金鑰」時才會切備援。開發機的 .env 通常有金鑰所以
    # 會通過,CI 沒有 .env 就整個測試失效 —— 這裡明確給值,兩邊行為才一致。
    monkeypatch.setattr(config, "OPENAI_API_KEY", "sk-test")

    auto = AutoSummarizer.__new__(AutoSummarizer)  # 不觸發需要金鑰的 __init__
    auto.lang = None
    auto.glossary = []
    auto._switched_at = 0.0
    auto._fallback_dead = False

    calls = {"primary": 0, "fallback": 0}

    class FakeEngine:
        def __init__(self, name):
            self.name = name
            self.retries = 1

        def _generate(self, *a, **k):
            calls[self.name] += 1
            if self.name == "fallback":
                raise RuntimeError("429 insufficient_quota credit_balance_exhausted")
            if calls["primary"] <= 1:
                raise RuntimeError("429 RESOURCE_EXHAUSTED quota")
            return "ok"

    auto.primary = FakeEngine("primary")
    auto.fallback = FakeEngine("fallback")
    auto.active = auto.primary

    # 主引擎受限 → 切備援 → 備援沒錢 → 停用備援並改回主引擎重試,當下就救回來
    assert auto._call("_generate", ["x"]) == "ok"
    assert auto._fallback_dead is True
    assert auto.active is auto.primary

    before = calls["fallback"]
    assert auto._call("_generate", ["x"]) == "ok"   # 後續直接走主引擎
    assert calls["fallback"] == before, "不該再呼叫已停用的備援"


def test_glossary_matching(tmp_path, monkeypatch):
    monkeypatch.setattr(glossary, "FILE", tmp_path / "g.json")
    glossary.add_terms("財經頻道", ["樺漢(6414)"])
    glossary.add_terms("*", ["台積電(2330)"])
    terms = glossary.terms_for("某某財經頻道日報")
    assert "樺漢(6414)" in terms      # 雙向包含比對
    assert "台積電(2330)" in terms    # 萬用鍵
    assert glossary.terms_for("") == []
    # 重複加入不重複儲存
    glossary.add_terms("財經頻道", ["樺漢(6414)"])
    assert glossary.load_all()["財經頻道"].count("樺漢(6414)") == 1


def test_stats_cost_math(tmp_path, monkeypatch):
    monkeypatch.setattr(stats, "_FILE", tmp_path / "usage.json")
    monkeypatch.setattr(stats, "_data", stats._fresh())
    stats.record_usage("openai", in_tokens=1_000_000, out_tokens=0,
                       audio_seconds=600)
    snap = stats.snapshot()
    # 1M 輸入 tokens × $0.15 + 10 分鐘轉錄 × $0.003
    assert snap["openai"]["usd"] == pytest.approx(0.15 + 0.03)
    stats.record_usage("gemini", in_tokens=0, out_tokens=1_000_000)
    snap = stats.snapshot()
    # 1M 輸出 tokens × flash-lite 出價
    assert snap["gemini"]["usd_equivalent"] == pytest.approx(
        stats.PRICES["gemini"]["out"])
