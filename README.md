# Myanmar Live — YouTube Live Streaming

2D Live screen ကို YouTube မှာ အချိန်အတိအကျ auto လွှင့်ပေးတဲ့ server program ပါ။
ဖုန်းကနေ Railway မှာ တင်ထားလိုက်ရင် ဖုန်းပိတ်ထားလည်း Live က သူ့အချိန်နဲ့သူ စပြီး ပိတ်ပါမယ်။

## အချိန်ဇယား (တနင်္လာ–သောကြာ၊ မြန်မာစံတော်ချိန်)
- မနက်ပိုင်း: **09:15** Live စတင် → 12:01 ထွက်ဂဏန်း → **12:10** Live ပိတ်
- ညနေပိုင်း: **13:45** Live စတင် → 16:30 ထွက်ဂဏန်း → **16:40** Live ပိတ်
- Session ကြားချိန်တွေမှာ stream ရပ်ထားပါတယ် (bandwidth သက်သာအောင်)။
  `ALWAYS_STREAM=1` ထားရင် "နောက် Live အချိန်" screen ကို ဆက်လွှင့်နေပါမယ်။

Screen ပေါ်မှာ: ဂဏန်းအကြီး၊ SET / Value၊ ယနေ့ ထွက်ဂဏန်း ၄ ကြိမ်
(11:00 / 12:01 / 15:00 / 16:30)၊ နောက်ထွက်ချိန် countdown၊ ကြယ်လေးတွေ မိတ်တုတ်မှိတ်နေပါမယ်။
ဒေတာကို ၁၀ စက္ကန့်တစ်ခါ update လုပ်ပါတယ်။

## Railway မှာ တင်နည်း (ဖုန်းနဲ့)

### ၁။ GitHub repo ဆောက်ပါ
- github.com မှာ repo အသစ် ဆောက်ပါ — နာမည် `myanmar-live-stream`၊ Public
- ဒီ folder ထဲက file တွေ (main.py, Dockerfile, railway.json, requirements.txt) တင်ပါ
  — Spark ကို တင်ခိုင်းလို့လည်း ရပါတယ် (Allow နှိပ်ရပါမယ်)

### ၂။ Railway project ဆောက်ပါ
- railway.app → **New Project** → **Deploy from GitHub repo** → `myanmar-live-stream` ရွေးပါ
- Railway က Dockerfile ကို အလိုအလျောက် build လုပ်ပါမယ်

### ၃။ Stream key ထည့်ပါ
- YouTube Studio → **Create → Go live** → **Stream** tab → **Stream key** ကို copy လုပ်ပါ
- Railway → service → **Variables** → `YOUTUBE_STREAM_KEY` = copy လုပ်ထားတဲ့ key paste ပါ
- ⚠️ **Stream key ကို chat မှာ လုံးဝ မပို့ပါနဲ့။** Railway Variables ထဲမှာပဲ ထည့်ပါ။
  Key ပေါက်သွားရင် သူများက ကိုယ့် channel မှာ Live လွှင့်လို့ရသွားပါမယ်။
- လိုရင် `ALWAYS_STREAM` = `0` (ပုံမှန်) ထားပါ

### ၄။ YouTube ဘက်မှာ Live စီစဉ်ပါ
- Go live → **Stream** မှာ Title / Description ထည့်ပါ (အောက်က copy-paste သုံးပါ)
- ပထမဆုံးအကြိမ် Live ဖွင့်ရင် ၂၄ နာရီအထိ စောင့်ရနိုင်ပါတယ်
- Server ကနေ လွှင့်တာမို့ Subscriber ၅၀ မလိုပါ

## Title / Hashtag (copy-paste)
ရက်စွဲကို နေ့တိုင်း ပြောင်းထည့်ပါ။ အပြည့်အစုံကို
`workspace/proactivity/myanmar-live-youtube-pack.md` မှာ ကြည့်ပါ။

- မနက်: `🔴 2D Live မနက်ပိုင်း တိုက်ရိုက် | 29.12.2026 | 12:01 ထွက်ဂဏန်း`
- ညနေ: `🔴 2D Live ညနေပိုင်း တိုက်ရိုက် | 29.12.2026 | 4:30 ထွက်ဂဏန်း`
- Description အောက်မှာ: `#2DLive #Myanmar2D #2Dတိုက်ရိုက် #MyanmarLive #2DResult #မြန်မာ2D`
- ⚠️ "အပိုင်ဂဏန်း" "သေချာပေါက်တယ်" လို အာမခံစကားနဲ့ လောင်းကစား link လုံးဝ မထည့်ပါနဲ့ —
  Channel strike ထိနိုင်ပါတယ်။ အချက်အလက် ပြတဲ့ Live အဖြစ်ပဲ ထားပါ။

## ကုန်ကျစရိတ် (အမှန်အတိုင်း)
- Streaming က CPU နဲ့ bandwidth သုံးပါတယ် (720p, တစ်ရက် ~၆ နာရီ ≈ 7 GB လောက်)။
- Railway free/trial credit က ကုန်သွားနိုင်ပါတယ် — ဆက်လွှင့်ချင်ရင်
  Hobby plan (~$5/လ) လိုနိုင်ပါတယ်။
- Session ကြားမှာ stream ရပ်ထားတာက ကုန်ကျစရိတ် သက်သာစေပါတယ်။

## ပြဿနာရှိရင်
- Railway → service → **Logs** ကြည့်ပါ။ `YOUTUBE_STREAM_KEY env var is not set`
  ဆိုရင် Variables မှာ key မထည့်ရသေးတာပါ။
- Live မတက်ရင် YouTube Studio Go live မှာ stream ကို **Go Live** နှိပ်ဖို့
  လိုမလို စစ်ပါ (auto-start ဖွင့်ထားရင် အလိုအလျောက် စပါတယ်)။
- Program က crash ဖြစ်ရင် သူ့အလိုလို ပြန်စပါတယ်။

## Live chat auto-reply bot (ရွေးချယ်ခွင့်)

Live chat မှာ comment တွေကို မြန်မာလို auto ပြန်ဖြေပေးတဲ့ bot ပါပါတယ်
(နှုတ်ဆက်တာ၊ ထွက်ချိန်/ဂဏန်း မေးတာ၊ app မေးတာ စသဖြင့်)။
"အပိုင်ဂဏန်း" မေးရင် အာမခံမရှိဟု ဖြေပြီး လောင်းကစား မေးရင် ငြင်းပါတယ်။
အောက်က တန်ဖိုး ၃ ခု မထည့်ထားရင် bot ပိတ်နေပြီး streamer က ပုံမှန်အတိုင်း အလုပ်လုပ်ပါတယ်။

### Google Cloud မှာ ပြင်ဆင်နည်း (ဖုန်းနဲ့)
1. [console.cloud.google.com](https://console.cloud.google.com) မှာ project အသစ် ဆောက်ပါ
   (နာမည် ဥပမာ `myanmar-live`)
2. **APIs & Services → Library** မှာ **YouTube Data API v3** ကို ရှာပြီး **Enable** လုပ်ပါ
3. **APIs & Services → OAuth consent screen**: User type **External** ရွေးပါ၊
   app နာမည်/email ဖြည့်ပါ၊ **Test users** မှာ ကိုယ့် Gmail ထည့်ပါ
4. **APIs & Services → Credentials → Create credentials → OAuth client ID**:
   Application type **Web application** ရွေးပါ၊
   Authorized redirect URIs မှာ `https://developers.google.com/oauthplayground` ထည့်ပါ
5. ရလာတဲ့ **Client ID** နဲ့ **Client secret** ကို မှတ်ထားပါ
   (⚠️ chat မှာ လုံးဝ မပို့ပါနဲ့)

### Refresh token ယူနည်း (OAuth Playground)
1. [developers.google.com/oauthplayground](https://developers.google.com/oauthplayground) ဖွင့်ပါ
2. ညာဘက်အပေါ် ⚙️ မှာ **Use your own OAuth credentials** ကို အမှန်ခြစ်ပြီး
   Client ID / Client secret ထည့်ပါ
3. ဘယ်ဘက်မှာ scope အဖြစ်
   `https://www.googleapis.com/auth/youtube.force-ssl` ထည့်ပြီး
   **Authorize APIs** နှိပ်ကာ ကိုယ့် channel account နဲ့ ဝင်ပြီး ခွင့်ပြုပါ
4. **Exchange authorization code for tokens** နှိပ်ပြီး ရလာတဲ့
   **Refresh token** ကို မှတ်ထားပါ (⚠️ chat မှာ လုံးဝ မပို့ပါနဲ့)

### Railway မှာ ထည့်ပါ
Railway → service → **Variables** မှာ အောက်က ၃ ခု ထည့်ပါ —
`YOUTUBE_CLIENT_ID`၊ `YOUTUBE_CLIENT_SECRET`၊ `YOUTUBE_REFRESH_TOKEN`။
ထည့်ပြီးရင် redeploy ဖြစ်ပြီး နောက် Live session မှာ bot စတင် အလုပ်လုပ်ပါမယ်။

### ⚠️ Refresh token သက်တမ်း
OAuth consent screen က **Testing** အခြေအနေမှာ ရှိနေရင် refresh token က
**၇ ရက်ပဲ** ခံပြီး သက်တမ်းကုန်သွားပါမယ်။ ဆက်သုံးချင်ရင်
OAuth consent screen မှာ **Publish app** နှိပ်ပြီး **In production** ပြောင်းပါ
(ကိုယ့် channel တစ်ခုတည်းအတွက်မို့ Google verification မလိုဘဲ သုံးလို့ရပါတယ်)။
Bot အဖြေ ရပ်သွားရင် token သက်တမ်းကုန်တာ ဖြစ်နိုင်လို့ အပေါ်က အဆင့်တွေ
ပြန်လုပ်ပြီး token အသစ် ထည့်ပါ။

### Quota (အမှန်အတိုင်း)
- YouTube Data API free quota က တစ်ရက် **10,000 units** ပါ။
- Chat ဖတ်တာ တစ်ခါ ~5 units၊ အဖြေပို့တာ တစ်ခါ ~50 units ကုန်ပါတယ်။
- Bot က ၃၀ စက္ကန့်တစ်ခါ ဖတ်ပြီး တစ်ရက် အဖြေ အများဆုံး ၈၀ ခု
  (ကြိုဆိုစာ/အသိပေးစာ အပါအဝင်) ပဲ ပို့အောင် ကန့်သတ်ထားလို့
  ပုံမှန် quota အတွင်း ဝင်ပါတယ်။ လူအရမ်းများလာရင် Google Cloud မှာ
  quota တိုးတောင်းလို့ ရပါတယ်။
- Quota ကုန်သွားရင် bot အဖြေရပ်သွားပေမဲ့ Live stream က ဆက်တက်နေပါမယ်။
