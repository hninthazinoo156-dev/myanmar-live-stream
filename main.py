#!/usr/bin/env python3
"""Myanmar Live — YouTube Live streamer.

Streams a 1280x720 live 2D results screen to YouTube via RTMP,
automatically Mon-Fri Asia/Yangon: 09:15-12:10 and 13:45-16:40.
Outside sessions ffmpeg stops (unless ALWAYS_STREAM=1, which keeps a
"next session" slate streaming).

Env:
  YOUTUBE_STREAM_KEY  required for real streaming (never logged)
  YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET / YOUTUBE_REFRESH_TOKEN
                      optional; enables the live-chat auto-reply bot
                      (chat_bot.py). Missing = bot off, streamer unchanged.
  ALWAYS_STREAM       1 = stream slate outside sessions (default 0)
  DRY_RUN             1 = print ffmpeg command (key masked) + render one
                      sample frame, then exit
  SAMPLE_FRAME        path to also save a rendered frame PNG (optional)
"""
import io
import json
import math
import os
import random
import signal
import subprocess
import sys
import time
import urllib.request
from datetime import date, datetime, time as dtime, timedelta
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

from chat_bot import start_chat_bot

TZ = ZoneInfo("Asia/Yangon")
W, H = 1280, 720
FPS = 2
API_LIVE = "https://api.thaistock2d.com/live"
API_RESULT = "https://api.thaistock2d.com/2d_result"
SESSIONS = [(dtime(9, 15), dtime(12, 10)), (dtime(13, 45), dtime(16, 40))]
ROUNDS = ["11:00", "12:01", "15:00", "16:30"]
ALWAYS = os.environ.get("ALWAYS_STREAM", "0") == "1"
# SET (Stock Exchange of Thailand) holidays: no trading, so no 2D rounds.
# 31 Dec 2026 + the 18 Bank of Thailand / SET holidays for 2027.
SET_HOLIDAYS = {
    date(2026, 12, 31),
    date(2027, 1, 1), date(2027, 2, 22), date(2027, 4, 6),
    date(2027, 4, 13), date(2027, 4, 14), date(2027, 4, 15),
    date(2027, 5, 3), date(2027, 5, 4), date(2027, 5, 20),
    date(2027, 6, 3), date(2027, 7, 19), date(2027, 7, 28),
    date(2027, 8, 12), date(2027, 10, 13), date(2027, 10, 25),
    date(2027, 12, 6), date(2027, 12, 10), date(2027, 12, 31),
}
DRY_RUN = os.environ.get("DRY_RUN", "0") == "1"

# Dark green / gold theme (matches the Myanmar Live app)
BG = (4, 21, 14)
CARD = (8, 42, 28)
CARD_EDGE = (28, 92, 60)
GOLD = (240, 197, 84)
GOLD_DIM = (176, 142, 60)
WHITE = (245, 248, 245)
MUTED = (160, 190, 170)
RED = (235, 64, 64)
GREEN = (64, 220, 130)

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansMyanmar-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansMyanmar-Regular.ttf",
    "fonts/NotoSansMyanmar-Bold.ttf",
]
FONT_REG_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansMyanmar-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansMyanmar-Bold.ttf",
    "fonts/NotoSansMyanmar-Regular.ttf",
]
LATIN_BOLD = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
]
LATIN_REG = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
]
_font_cache = {}


def font_latin(size, bold=True):
    key = ("latin", size, bold)
    if key not in _font_cache:
        for path in (LATIN_BOLD if bold else LATIN_REG):
            if os.path.exists(path):
                _font_cache[key] = ImageFont.truetype(path, size)
                break
        else:
            _font_cache[key] = font(size, bold)
    return _font_cache[key]


def font(size, bold=True):
    key = (size, bold)
    if key not in _font_cache:
        for path in (FONT_CANDIDATES if bold else FONT_REG_CANDIDATES):
            if os.path.exists(path):
                _font_cache[key] = ImageFont.truetype(path, size)
                break
        else:
            _font_cache[key] = ImageFont.load_default()
    return _font_cache[key]


def log(msg):
    print(f"[{datetime.now(TZ):%Y-%m-%d %H:%M:%S} MMT] {msg}", flush=True)


# ---------------------------------------------------------------- data
class Data:
    def __init__(self):
        self.live_set = "--"
        self.live_value = "--"
        self.live_twod = "--"
        self.live_time = ""
        self.results = {}  # "11:00" -> twod
        self.result_date = ""
        self.fetched_at = 0.0

    def refresh(self):
        try:
            req = urllib.request.Request(API_LIVE, headers={"User-Agent": "MyanmarLiveStream/1.0"})
            with urllib.request.urlopen(req, timeout=10) as r:
                payload = json.loads(r.read().decode("utf-8"))
            live = payload.get("live") or {}
            self.live_set = str(live.get("set") or "--")
            self.live_value = str(live.get("value") or "--")
            twod = str(live.get("twod") or "--")
            self.live_twod = twod if twod not in ("", "null") else "--"
            self.live_time = str(live.get("time") or "")
            today = datetime.now(TZ).strftime("%Y-%m-%d")
            results = {}
            for row in payload.get("result") or []:
                if row.get("stock_date") == today:
                    results[str(row.get("open_time", ""))[:5]] = str(row.get("twod") or "--")
            self.results = results
            self.result_date = today
            self.fetched_at = time.time()
        except Exception as e:  # keep last good data
            log(f"API fetch failed ({type(e).__name__}); keeping last data")


def trading_day(day):
    return day.weekday() < 5 and day not in SET_HOLIDAYS


def market_open(now):
    if not trading_day(now.date()):
        return False
    t = now.time()
    return (dtime(9, 30) <= t <= dtime(12, 1)) or (dtime(14, 0) <= t <= dtime(16, 30))


def next_round(now):
    """Next official round datetime (today or next weekday)."""
    for add in range(0, 14):
        day = (now + timedelta(days=add)).date()
        if not trading_day(day):
            continue
        for r in ROUNDS:
            hh, mm = map(int, r.split(":"))
            dt = datetime(day.year, day.month, day.day, hh, mm, tzinfo=TZ)
            if dt > now:
                return dt
    return None


def in_session(now):
    if not trading_day(now.date()):
        return False
    t = now.time()
    return any(start <= t < end for start, end in SESSIONS)


def next_session_start(now):
    for add in range(0, 14):
        day = (now + timedelta(days=add)).date()
        if not trading_day(day):
            continue
        for start, _end in SESSIONS:
            dt = datetime(day.year, day.month, day.day, start.hour, start.minute, tzinfo=TZ)
            if dt > now:
                return dt
    return None


# ---------------------------------------------------------------- render
# Fixed twinkle positions; brightness varies per frame
_rng = random.Random(42)
STARS = [(_rng.randint(10, W - 10), _rng.randint(10, H - 10), _rng.uniform(0, 6.28), _rng.randint(2, 4))
         for _ in range(90)]


def text_center(d, cx, y, s, fnt, fill):
    d.text((cx, y), s, font=fnt, fill=fill, anchor="ma")


def rounded(d, box, radius, fill, outline=None, width=1):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def render(data, now, frame_no, slate=False):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")
    t = frame_no / FPS

    # twinkling dots
    for x, y, phase, r in STARS:
        a = int(70 + 110 * (0.5 + 0.5 * math.sin(t * 2.2 + phase)))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(240, 220, 150, a))

    # header
    d.text((48, 34), "Myanmar Live", font=font_latin(52), fill=GOLD)
    d.text((50, 102), "2D LIVE", font=font_latin(30), fill=WHITE)
    date_s = now.strftime("%d.%m.%Y")
    d.text((W - 48, 40), date_s, font=font_latin(34), fill=WHITE, anchor="ra")
    d.text((W - 48, 88), now.strftime("%H:%M:%S") + " MMT", font=font_latin(30, False), fill=MUTED, anchor="ra")

    if slate:
        nxt = next_session_start(now)
        text_center(d, W // 2, 250, "နောက် Live အချိန်", font(44), MUTED)
        if nxt:
            text_center(d, W // 2, 320, nxt.strftime("%d.%m.%Y  %H:%M"), font_latin(76), GOLD)
        text_center(d, W // 2, 440, "တနင်္လာ – သောကြာ", font(34, False), WHITE)
    else:
        is_open = market_open(now)
        # LIVE badge (blinking dot)
        badge = "LIVE" if is_open else "ဈေးပိတ်ထားသည်"
        bw = 190 if is_open else 330
        rounded(d, [48, 150, 48 + bw, 206], 28, (90, 16, 16) if is_open else CARD,
                outline=RED if is_open else CARD_EDGE, width=2)
        if is_open and int(t * 2) % 2 == 0:
            d.ellipse([72, 168, 92, 188], fill=RED)
        d.text((48 + bw // 2 + (14 if is_open else 0), 158), badge,
               font=font_latin(32) if is_open else font(32),
               fill=WHITE, anchor="ma")

        # big number with breathing glow
        glow = int(26 + 18 * (0.5 + 0.5 * math.sin(t * 2.6)))
        for off in (10, 6, 3):
            d.text((W // 2, 168), data.live_twod, font=font_latin(300),
                   fill=(240, 197, 84, max(0, glow - off * 4)), anchor="ma", stroke_width=off)
        d.text((W // 2, 168), data.live_twod, font=font_latin(300), fill=GOLD, anchor="ma")

        # SET / Value cards
        for i, (label, val) in enumerate((("SET", data.live_set), ("Value", data.live_value))):
            x0 = 190 + i * 470
            rounded(d, [x0, 500, x0 + 430, 586], 20, CARD, outline=CARD_EDGE, width=2)
            text_center(d, x0 + 215, 510, label, font_latin(26, False), MUTED)
            text_center(d, x0 + 215, 540, val, font_latin(40), WHITE)

    # today's official results
    y = 606
    label = "ယနေ့ ထွက်ဂဏန်း"
    d.text((48, y + 8), label, font=font(28), fill=MUTED)
    for i, r in enumerate(ROUNDS):
        x0 = 330 + i * 228
        val = data.results.get(r, "--")
        done = val != "--"
        rounded(d, [x0, y, x0 + 208, y + 64], 16, CARD,
                outline=GOLD_DIM if done else CARD_EDGE, width=2)
        d.text((x0 + 20, y + 16), r, font=font_latin(28, False), fill=MUTED)
        d.text((x0 + 188, y + 6), val, font=font_latin(44), fill=GOLD if done else MUTED, anchor="ra")

    # countdown (top-right area under clock) + disclaimer
    if not slate:
        nxt = next_round(now)
        if nxt:
            secs = max(0, int((nxt - now).total_seconds()))
            cd = f"{secs // 3600:02d}:{(secs % 3600) // 60:02d}:{secs % 60:02d}"
            blink = ":" if int(t * 2) % 2 == 0 else " "
            cd = cd.replace(":", blink)
            d.text((W - 48, 150), f"{nxt:%H:%M}", font=font_latin(28, False),
                   fill=MUTED, anchor="ra")
            tw = d.textlength(f"{nxt:%H:%M} ", font=font_latin(28, False))
            d.text((W - 48 - tw, 150), "နောက်ထွက်ချိန်", font=font(28, False),
                   fill=MUTED, anchor="ra")
            d.text((W - 48, 188), cd, font=font_latin(44), fill=GREEN, anchor="ra")
    d.text((W // 2, H - 34), "အချက်အလက် ပြသရန်သာ ဖြစ်ပါသည် | အာမခံချက် မရှိပါ",
           font=font(22, False), fill=(120, 150, 130), anchor="ma")
    return img


# ---------------------------------------------------------------- ffmpeg
def ffmpeg_cmd(key):
    return [
        "ffmpeg", "-hide_banner", "-loglevel", "warning",
        "-f", "image2pipe", "-framerate", str(FPS), "-i", "-",
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-c:v", "libx264", "-preset", "veryfast", "-b:v", "2500k",
        "-maxrate", "2500k", "-bufsize", "5000k",
        "-pix_fmt", "yuv420p", "-g", str(FPS * 2), "-r", str(FPS),
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
        "-f", "flv", f"rtmp://a.rtmp.youtube.com/live2/{key}",
    ]


def masked_cmd(key):
    return " ".join(ffmpeg_cmd("***STREAM_KEY***"))


class Streamer:
    def __init__(self, key):
        self.key = key
        self.proc = None
        self.data = Data()
        self.frame_no = 0
        self.last_fetch = 0.0
        self.backoff = 5

    def start(self):
        log("Starting ffmpeg stream")
        self.proc = subprocess.Popen(ffmpeg_cmd(self.key), stdin=subprocess.PIPE,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        self.backoff = 5

    def stop(self):
        if self.proc and self.proc.poll() is None:
            log("Stopping ffmpeg")
            try:
                self.proc.stdin.close()
            except Exception:
                pass
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
        self.proc = None

    def run_frame(self, slate):
        if time.time() - self.last_fetch >= 10:
            self.data.refresh()
            self.last_fetch = time.time()
        img = render(self.data, datetime.now(TZ), self.frame_no, slate=slate)
        self.frame_no += 1
        buf = io.BytesIO()
        img.save(buf, "PNG", optimize=False)
        try:
            self.proc.stdin.write(buf.getvalue())
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError):
            raise RuntimeError("ffmpeg pipe broken")


def main():
    key = os.environ.get("YOUTUBE_STREAM_KEY", "").strip()
    if DRY_RUN:
        data = Data()
        data.refresh()
        img = render(data, datetime.now(TZ), 0, slate=False)
        out = os.environ.get("SAMPLE_FRAME", "sample-frame.png")
        img.save(out)
        print("DRY_RUN ffmpeg command:")
        print(masked_cmd(key))
        print(f"Sample frame saved: {out} ({img.width}x{img.height})")
        print(f"Live data: twod={data.live_twod} set={data.live_set} "
              f"value={data.live_value} results={data.results}")
        return
    if not key:
        log("ERROR: YOUTUBE_STREAM_KEY env var is not set. Set it in Railway Variables.")
        # Stay alive so Railway logs show the problem instead of crash-looping fast
        while True:
            time.sleep(3600)

    streamer = Streamer(key)
    chat_bot = start_chat_bot(log, lambda: in_session(datetime.now(TZ)))
    stopping = {"flag": False}

    def on_signal(signum, _frame):
        log(f"Signal {signum} received, shutting down")
        stopping["flag"] = True
        if chat_bot:
            chat_bot.stop()
        streamer.stop()

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    log(f"Myanmar Live streamer up. Sessions Mon-Fri 09:15-12:10, 13:45-16:40 MMT. "
        f"ALWAYS_STREAM={int(ALWAYS)}")
    frame_interval = 1.0 / FPS
    while not stopping["flag"]:
        now = datetime.now(TZ)
        active = in_session(now)
        should_stream = active or ALWAYS
        if should_stream and streamer.proc is None:
            streamer.start()
        elif not should_stream and streamer.proc is not None:
            streamer.stop()
            nxt = next_session_start(now)
            log(f"Outside session. Next start: {nxt:%Y-%m-%d %H:%M} MMT" if nxt else "Outside session.")
        if streamer.proc is not None:
            if streamer.proc.poll() is not None:
                log(f"ffmpeg exited (code {streamer.proc.returncode}); "
                    f"restarting in {streamer.backoff}s")
                streamer.proc = None
                time.sleep(streamer.backoff)
                streamer.backoff = min(streamer.backoff * 2, 120)
                continue
            start_t = time.time()
            try:
                streamer.run_frame(slate=not active)
            except RuntimeError:
                log("ffmpeg pipe broken; will restart")
                streamer.stop()
                time.sleep(streamer.backoff)
                streamer.backoff = min(streamer.backoff * 2, 120)
                continue
            elapsed = time.time() - start_t
            time.sleep(max(0.0, frame_interval - elapsed))
        else:
            time.sleep(20)  # idle check cadence outside sessions
    if chat_bot:
        chat_bot.stop()
    streamer.stop()
    log("Bye.")


if __name__ == "__main__":
    main()
