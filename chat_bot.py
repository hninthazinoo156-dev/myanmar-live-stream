#!/usr/bin/env python3
"""Myanmar Live — YouTube Live chat auto-reply bot.

Rule-based Burmese replies via YouTube Data API v3. Runs in a background
thread started by main.py and only acts during stream sessions.

Auth (env only, never logged / hardcoded):
  YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN
If any is missing the bot stays off and the streamer works as before.

Optional env:
  CHAT_POLL_SECONDS        minimum seconds between chat polls (default 30;
                           the API pollingIntervalMillis is always respected
                           as a lower bound too)
  CHAT_MAX_REPLIES_PER_DAY daily reply budget incl. welcome/info (default 80)

Quota notes: liveChatMessages.list costs ~5 units, insert ~50 units.
Default daily quota is 10,000 units, so polling every 30s over ~6h of
sessions (~3,600 units) plus 80 replies (~4,000 units) stays inside it.
On quotaExceeded the bot stops replying; streaming is unaffected.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from datetime import datetime, timezone

TOKEN_URL = "https://oauth2.googleapis.com/token"
API_BASE = "https://www.googleapis.com/youtube/v3"
API_LIVE = "https://api.thaistock2d.com/live"

WELCOME = ("မင်္ဂလာပါ 🙏 Myanmar Live မှ ကြိုဆိုပါတယ်။ "
           "ထွက်ဂဏန်း 12:01 နဲ့ 4:30 ပါ။ မေးချင်တာ chat မှာ မေးလို့ရပါတယ်။")
INFO = ("ℹ️ ထွက်ဂဏန်း အချိန် 12:01 / 4:30 (မြန်မာစံတော်ချိန်)။ "
        "ဒီ Live က အချက်အလက် ပြသရန်သာ ဖြစ်ပြီး အာမခံချက် မရှိပါ။")

DEFAULT_REPLIES = [
    "ဟုတ်ကဲ့ပါ 🙏 ကြည့်ရှုပေးတဲ့အတွက် ကျေးဇူးတင်ပါတယ်။",
    "မင်္ဂလာပါ၊ Live ကို ဆက်ကြည့်ပေးပါနော် 🙏",
    "ဟုတ်ပါတယ်၊ ထွက်ဂဏန်း 12:01 နဲ့ 4:30 မှာ စောင့်ကြည့်ပေးပါ။",
    "ကျေးဇူးပါ 🙏 မေးချင်တာရှိရင် chat မှာ မေးလို့ရပါတယ်။",
]


def _has(text, *words):
    return any(w in text for w in words)


def choose_reply(text, live_twod=None, rotation=0):
    """Return a rule-based reply for one chat message (pure, testable)."""
    t = (text or "").strip().lower()
    if not t:
        return None

    # Betting / price / agent questions: decline, info only.
    if _has(t, "လောင်း", "ထိုးမယ်", "ထိုးချင်", "ဘယ်မှာထိုး", "ဒိုင်",
            "betting", "how to bet", "bet ", "agent", "ဈေးဘယ်လောက်"):
        return ("ဒီ Live က ထွက်ဂဏန်း အချက်အလက် ပြသရန်သာ ဖြစ်ပါတယ်။ "
                "လောင်းကစား လက်ခံခြင်း မရှိပါ 🙏")

    # Key / prediction requests: statistics only, no guarantee.
    if _has(t, "ကီး", "key", "ခန့်မှန်း", "predict", "အပိုင်", "ပေါက်မယ့်",
            "ဘာဂဏန်း", "ဂဏန်းပေး", "ဂဏန်းလေး", "tip"):
        return ("တကယ်ပေါက်မယ့် ဂဏန်းကို ဘယ်သူမှ ကြိုမသိနိုင်ပါဘူး။ "
                "စာရင်းအင်းသာ ကြည့်လို့ရပြီး အာမခံချက် လုံးဝ မရှိပါ 🙏")

    # Results / times / current live number.
    if _has(t, "ထွက်ဂဏန်း", "ရလဒ်", "result", "ဘယ်ချိန်", "အချိန်",
            "live ဂဏန်း", "အခုဂဏန်း", "ဂဏန်းဘယ်လောက်", "set", "value",
            "ထွက်ပြီလား", "ထွက်သေးလား"):
        if live_twod and live_twod != "--":
            return (f"အခု Live ဂဏန်း {live_twod} ပါ။ "
                    "တရားဝင် ထွက်ဂဏန်း 12:01 နဲ့ 4:30 ပါ 🙏")
        return "တရားဝင် ထွက်ဂဏန်း 12:01 နဲ့ 4:30 (မြန်မာစံတော်ချိန်) ပါ 🙏"

    # App questions.
    if _has(t, "app", "application", "အက်ပ်", "download", "ဒေါင်း", "apk"):
        return ("Myanmar Live app မှာ Live ဂဏန်း၊ မှတ်တမ်း၊ ခန့်မှန်း ကီး "
                "နဲ့ chat ပါပါတယ်။ App link ကို channel မှာ တင်ပေးပါမယ် 🙏")

    # Subscribe requests.
    if _has(t, "subscribe", "sub လုပ်", "subလုပ်", "follow", "စာရင်းသွင်း"):
        return "Subscribe လုပ်ပေးတဲ့အတွက် ကျေးဇူးအများကြီး တင်ပါတယ် 🙏🔔"

    # Thanks.
    if _has(t, "ကျေးဇူး", "thanks", "thank you", "thx"):
        return "ရပါတယ်၊ ကြည့်ရှုပေးတဲ့အတွက် ကျေးဇူးတင်ပါတယ် 🙏"

    # Greetings.
    if _has(t, "မင်္ဂလာပါ", "ဟိုင်း", "hello", "hey") or re.search(r"\bhi\b", t):
        return ("မင်္ဂလာပါ 🙏 Myanmar Live မှ ကြိုဆိုပါတယ်။ "
                "ထွက်ဂဏန်း 12:01 နဲ့ 4:30 ပါ။")

    return DEFAULT_REPLIES[rotation % len(DEFAULT_REPLIES)]


class QuotaExceeded(Exception):
    pass


class YouTubeClient:
    def __init__(self, client_id, client_secret, refresh_token, log):
        self._client_id = client_id
        self._client_secret = client_secret
        self._refresh_token = refresh_token
        self._log = log
        self._access_token = None
        self._token_expiry = 0.0

    def _token(self):
        if self._access_token and time.time() < self._token_expiry - 60:
            return self._access_token
        body = urllib.parse.urlencode({
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "refresh_token": self._refresh_token,
            "grant_type": "refresh_token",
        }).encode()
        req = urllib.request.Request(TOKEN_URL, data=body, method="POST")
        with urllib.request.urlopen(req, timeout=15) as r:
            payload = json.loads(r.read().decode("utf-8"))
        self._access_token = payload["access_token"]
        self._token_expiry = time.time() + int(payload.get("expires_in", 3600))
        return self._access_token

    def _call(self, method, path, params=None, body=None):
        url = f"{API_BASE}/{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": f"Bearer {self._token()}",
            "Content-Type": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                raw = r.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                err = json.loads(e.read().decode("utf-8")).get("error", {})
                reasons = [x.get("reason", "") for x in err.get("errors", [])]
                detail = ",".join(reasons)
            except Exception:
                pass
            if e.code == 403 and "quota" in detail.lower():
                raise QuotaExceeded(detail)
            raise RuntimeError(f"YouTube API {method} {path} HTTP {e.code} {detail}")

    def active_broadcast(self):
        """Return (live_chat_id, channel_id, broadcast_id) or None."""
        data = self._call("GET", "liveBroadcasts", {
            "part": "snippet,status",
            "broadcastStatus": "active",
            "mine": "true",
        })
        for item in data.get("items", []):
            snippet = item.get("snippet", {})
            chat_id = snippet.get("liveChatId")
            if chat_id:
                return chat_id, snippet.get("channelId", ""), item.get("id", "")
        return None

    def list_messages(self, chat_id, page_token=None):
        params = {"liveChatId": chat_id, "part": "snippet,authorDetails",
                  "maxResults": "200"}
        if page_token:
            params["pageToken"] = page_token
        return self._call("GET", "liveChat/messages", params)

    def send_message(self, chat_id, text):
        self._call("POST", "liveChat/messages", {"part": "snippet"}, body={
            "snippet": {
                "liveChatId": chat_id,
                "type": "textMessageEvent",
                "textMessageDetails": {"messageText": text[:190]},
            }
        })


class ChatBot(threading.Thread):
    def __init__(self, client, log, is_active):
        super().__init__(daemon=True, name="chat-bot")
        self.client = client
        self.log = log
        self.is_active = is_active
        self.stop_event = threading.Event()
        self.started_at = datetime.now(timezone.utc)
        self.poll_seconds = max(10, int(os.environ.get("CHAT_POLL_SECONDS", "30")))
        self.max_replies_day = max(0, int(os.environ.get("CHAT_MAX_REPLIES_PER_DAY", "80")))
        self._reset_session_state()
        self._reply_times = deque()       # timestamps, overall rate limit
        self._user_last_reply = {}        # channel_id -> timestamp
        self._replies_today = 0
        self._replies_day = None
        self._rotation = 0
        self._live_cache = (0.0, None)    # (fetched_at, twod)
        self._quota_dead = False

    def _reset_session_state(self):
        self.chat_id = None
        self.channel_id = ""
        self.broadcast_id = None
        self.page_token = None
        self.seen_ids = set()
        self.seeded = False
        self.welcomed = False
        self.last_info_at = 0.0
        self.next_broadcast_check = 0.0

    def stop(self):
        self.stop_event.set()

    # ------------------------------------------------------------ helpers
    def _live_twod(self):
        fetched, twod = self._live_cache
        if time.time() - fetched < 30:
            return twod
        try:
            req = urllib.request.Request(API_LIVE,
                                         headers={"User-Agent": "MyanmarLiveStream/1.0"})
            with urllib.request.urlopen(req, timeout=10) as r:
                payload = json.loads(r.read().decode("utf-8"))
            twod = str((payload.get("live") or {}).get("twod") or "--")
        except Exception:
            twod = None
        self._live_cache = (time.time(), twod)
        return twod

    def _can_send(self, user_id=None):
        today = datetime.now(timezone.utc).date()
        if self._replies_day != today:
            self._replies_day = today
            self._replies_today = 0
        if self._quota_dead or self._replies_today >= self.max_replies_day:
            return False
        now = time.time()
        while self._reply_times and now - self._reply_times[0] >= 60:
            self._reply_times.popleft()
        if len(self._reply_times) >= 6:  # max ~6 replies/min overall
            return False
        if user_id and now - self._user_last_reply.get(user_id, 0) < 60:
            return False  # max 1 reply per user per 60s
        return True

    def _send(self, text, user_id=None):
        if not self._can_send(user_id):
            return False
        try:
            self.client.send_message(self.chat_id, text)
        except QuotaExceeded:
            self._quota_dead = True
            self.log("Chat bot: YouTube quota exceeded; replies stopped "
                     "(streaming continues).")
            return False
        now = time.time()
        self._reply_times.append(now)
        self._replies_today += 1
        if user_id:
            self._user_last_reply[user_id] = now
        return True

    # ------------------------------------------------------------ main loop
    def run(self):
        self.log("Chat bot thread up (acts only during stream sessions).")
        while not self.stop_event.is_set():
            try:
                if not self.is_active():
                    if self.chat_id:
                        self._reset_session_state()
                    self.stop_event.wait(20)
                    continue
                if self._quota_dead:
                    self.stop_event.wait(300)
                    continue
                if not self.chat_id:
                    if time.time() < self.next_broadcast_check:
                        self.stop_event.wait(10)
                        continue
                    found = self.client.active_broadcast()
                    if not found:
                        self.next_broadcast_check = time.time() + 120
                        continue
                    self.chat_id, self.channel_id, self.broadcast_id = found
                    self.log("Chat bot: active live broadcast found; joining chat.")
                self._poll_once()
            except QuotaExceeded:
                self._quota_dead = True
                self.log("Chat bot: YouTube quota exceeded; replies stopped "
                         "(streaming continues).")
            except Exception as e:  # never take the streamer down
                self.log(f"Chat bot error ({type(e).__name__}: {e}); retrying in 60s.")
                self.stop_event.wait(60)

    def _poll_once(self):
        data = self.client.list_messages(self.chat_id, self.page_token)
        self.page_token = data.get("nextPageToken") or self.page_token
        interval_ms = int(data.get("pollingIntervalMillis") or 5000)

        if not self.welcomed:
            if self._send(WELCOME):
                self.welcomed = True
                self.last_info_at = time.time()

        for item in data.get("items", []):
            msg_id = item.get("id")
            if not msg_id or msg_id in self.seen_ids:
                continue
            self.seen_ids.add(msg_id)
            if not self.seeded:
                continue  # backlog from before the bot joined: never reply
            snippet = item.get("snippet", {})
            author = item.get("authorDetails", {})
            author_id = author.get("channelId", "")
            if author.get("isChatOwner") or (author_id and author_id == self.channel_id):
                continue  # own channel messages
            published = snippet.get("publishedAt", "")
            try:
                when = datetime.fromisoformat(published.replace("Z", "+00:00"))
                if when < self.started_at:
                    continue  # older than bot start
            except Exception:
                pass
            text = (snippet.get("textMessageDetails") or {}).get("messageText", "")
            if not text:
                continue
            reply = choose_reply(text, live_twod=self._live_twod(),
                                 rotation=self._rotation)
            self._rotation += 1
            if reply:
                name = author.get("displayName", "").strip()
                prefix = f"@{name} " if name else ""
                self._send(prefix + reply, user_id=author_id or None)

        self.seeded = True
        if len(self.seen_ids) > 5000:  # bound memory; page token prevents replays
            self.seen_ids = set(list(self.seen_ids)[-2000:])

        if self.welcomed and time.time() - self.last_info_at >= 1800:
            if self._send(INFO):
                self.last_info_at = time.time()

        wait = max(self.poll_seconds, interval_ms / 1000.0)
        self.stop_event.wait(wait)


def start_chat_bot(log, is_active):
    """Start the bot thread if OAuth env vars are set; else log and return None."""
    names = ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"]
    values = {n: os.environ.get(n, "").strip() for n in names}
    missing = [n for n, v in values.items() if not v]
    if missing:
        log(f"Chat bot off: {', '.join(missing)} not set "
            "(streamer works as before).")
        return None
    client = YouTubeClient(values["YOUTUBE_CLIENT_ID"],
                           values["YOUTUBE_CLIENT_SECRET"],
                           values["YOUTUBE_REFRESH_TOKEN"], log)
    bot = ChatBot(client, log, is_active)
    bot.start()
    return bot


SAMPLES = [
    "မင်္ဂလာပါ",
    "hello",
    "hi",
    "ထွက်ဂဏန်း ဘယ်ချိန်လဲ",
    "အခုဂဏန်း ဘယ်လောက်လဲ",
    "ကီး ပေးပါ",
    "အပိုင်ဂဏန်း ရှိလား",
    "app ဘယ်မှာ download လုပ်ရမလဲ",
    "subscribe လုပ်ထားပါတယ်",
    "ကျေးဇူးတင်ပါတယ်",
    "ဘယ်မှာ လောင်းရမလဲ",
    "ဒိုင် ရှိလား",
    "ဒီနေ့ ရာသီဥတု ကောင်းတယ်",
]


if __name__ == "__main__":
    import sys
    if "--test-rules" in sys.argv:
        for i, sample in enumerate(SAMPLES):
            print(f"{sample!r} -> {choose_reply(sample, live_twod='37', rotation=i)}")
    else:
        bot = start_chat_bot(print, lambda: False)
        if bot is None:
            print("Dry run: chat bot stays off without OAuth env vars. OK.")
        else:
            bot.stop()
            print("Dry run: env vars present; bot thread started and stopped. OK.")
