"""yt-dlp 封裝:影片資訊、字幕、音訊下載、直播串流網址。"""
import random
import tempfile
import threading
import time
from pathlib import Path

import yt_dlp

from . import config
from .i18n import t

SUB_LANGS = ["zh-TW", "zh-Hant", "zh", "zh-Hans", "en", "ja"]

# 全域節流:所有 yt-dlp 操作至少間隔 2~3 秒,降低被 YouTube 限流的風險
_THROTTLE_LOCK = threading.Lock()
_last_call = 0.0


def _throttle():
    global _last_call
    with _THROTTLE_LOCK:
        wait = _last_call + 2 + random.random() - time.time()
        if wait > 0:
            time.sleep(wait)
        _last_call = time.time()


def _base_opts(cookies_from_browser: str | None = None) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
    }
    if config.FFMPEG:
        opts["ffmpeg_location"] = str(Path(config.FFMPEG).parent)
    if cookies_from_browser:
        opts["cookiesfrombrowser"] = (cookies_from_browser,)
    return opts


def get_info(url: str, cookies_from_browser: str | None = None) -> dict:
    """抓取影片/直播的 metadata(不下載)。"""
    _throttle()
    with yt_dlp.YoutubeDL(_base_opts(cookies_from_browser)) as ydl:
        return ydl.extract_info(url, download=False)


def download_subtitles(url: str, out_dir: Path,
                       cookies_from_browser: str | None = None) -> Path | None:
    """下載官方或自動字幕(vtt),回傳檔案路徑;沒有字幕回傳 None。

    挑選順序:影片原文軌 → 人工上傳字幕 → 自動(機翻)字幕。
    這個順序很重要:YouTube 為每支影片產生 150+ 個機翻軌,若照偏好語言排序,
    英文影片會被抓成機翻中文軌,內容先被機器翻譯糟蹋一次才送進模型。
    另外逐語言個別嘗試:機翻軌常被 429 限流,一條失敗不能毀掉全部。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    info = get_info(url, cookies_from_browser)
    vid = info.get("id", "")
    manual = set(info.get("subtitles") or {}) - {"live_chat"}
    auto = set(info.get("automatic_captions") or {}) - {"live_chat"}
    available = manual | auto

    def prefer(pool: set[str]) -> list[str]:
        """池內先照偏好語言排,其餘依字母序墊底。"""
        head = [l for l in SUB_LANGS if l in pool]
        return head + sorted(pool - set(head))

    # -orig 是影片原本的語言軌(非翻譯),永遠優先
    orig = sorted(k for k in available if k.endswith("-orig"))
    candidates = orig + prefer(manual - set(orig)) + prefer(auto - set(orig))
    # 去重但保留順序
    seen: set[str] = set()
    candidates = [c for c in candidates if not (c in seen or seen.add(c))]
    for lang in candidates:
        opts = _base_opts(cookies_from_browser) | {
            "skip_download": True,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": [lang],
            "subtitlesformat": "vtt",
            "outtmpl": str(out_dir / "%(id)s.%(ext)s"),
        }
        try:
            _throttle()
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.extract_info(url, download=True)
        except yt_dlp.utils.DownloadError as e:
            print(f"  字幕軌 {lang} 下載失敗({str(e)[-60:]}),換下一個…")
            continue
        hits = sorted(out_dir.glob(f"{vid}.{lang}*.vtt"))
        if hits:
            return hits[0]
    return None


def download_audio(url: str, out_dir: Path,
                   cookies_from_browser: str | None = None) -> Path:
    """下載最佳音訊(優先 m4a,不需轉檔)。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    opts = _base_opts(cookies_from_browser) | {
        "format": "bestaudio[ext=m4a]/bestaudio/best",
        "outtmpl": str(out_dir / "%(id)s.%(ext)s"),
    }
    _throttle()
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return Path(ydl.prepare_filename(info))


def get_live_audio_url(url: str,
                       cookies_from_browser: str | None = None,
                       want_video: bool = False
                       ) -> tuple[str, str | None, dict]:
    """取得直播的串流網址,回傳 (音訊網址, 影像網址, info)。

    影像網址的三種可能:
    - 與音訊網址相同 → 這是影音混流,ffmpeg 一路輸入就夠
    - 與音訊網址不同 → 只有分離的 adaptive 格式,截圖要另開一路輸入
    - None → 這個直播沒有影像可抓,呼叫端要自己關掉截圖
    """
    if want_video:
        # 一定要留分離格式的退路:YouTube 有越來越多直播(例如發表會)
        # 只提供 audio only / video only 的 adaptive 格式,一個混流都沒有。
        # 舊寫法 "best[height<=480]/best" 的 best 依定義是「單檔含影音」,
        # 在這種直播上整串落空,整個任務會以 Requested format is not available 收場。
        fmt = ("best[height<=480]/best/"
               "bestvideo[height<=480]+bestaudio/bestvideo+bestaudio/"
               "bestaudio")
    else:
        fmt = "bestaudio/best"
    opts = _base_opts(cookies_from_browser) | {"format": fmt}
    _throttle()
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)

    # 判別要看 vcodec:純音訊軌的 vcodec 一定是 "none",而它的 acodec 常常是
    # None(代表「未知」而非「沒有」)—— 拿 acodec 當條件會把音訊軌整個濾掉。
    no_video = lambda f: f.get("vcodec") in (None, "none")
    audio_url = video_url = None
    reqs = info.get("requested_formats") or []
    if reqs:
        # 影音分離:兩路網址各自取出
        for f in reqs:
            if no_video(f):
                audio_url = audio_url or f.get("url")
            else:
                video_url = video_url or f.get("url")
        # 極少數情況下合併的兩路都帶音訊,退而求其次直接用第一路
        audio_url = audio_url or reqs[0].get("url")
    else:
        audio_url = info.get("url")
        if info.get("vcodec") != "none":
            video_url = audio_url          # 混流,同一路
    if not audio_url:
        raise RuntimeError(t("run.no_stream_url"))
    return audio_url, (video_url if want_video else None), info


def make_temp_dir(prefix: str) -> Path:
    return Path(tempfile.mkdtemp(prefix=prefix))
