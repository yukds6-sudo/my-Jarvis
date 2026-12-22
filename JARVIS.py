import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
import speech_recognition as sr
import os, io, re, urllib.parse, time, json, urllib.request
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw

# ==========================================
# 1. 기본 설정 및 상수
# ==========================================
OWNER_PW = st.secrets.get("OWNER_PW", "yuk101455")
OWNER_KEY = "나 (성현 - 반말 모드)"
WELCOME_MSG = "반가워요!"

FAMILY_PW = {
    "엄마 (어머님 - 다정한 존댓말)": st.secrets.get("MOM_PW", "0816"),
    "아빠 (아버님 - 든든한 존댓말)": st.secrets.get("DAD_PW", "1014"),
    "큰형 (큰형님 - 정중한 존댓말)": st.secrets.get("BIG_BRO_PW", "0716"),
    "작은형 (작은형님 - 친근한 존댓말)": st.secrets.get("SMALL_BRO_PW", "0112"),
}

HISTORY_FILES = {
    OWNER_KEY: "chat_history_owner.json",
    "친구 (편한 반말 모드)": "chat_history_friend.json",
    "엄마 (어머님 - 다정한 존댓말)": "chat_history_mom.json",
    "아빠 (아버님 - 든든한 존댓말)": "chat_history_dad.json",
    "큰형 (큰형님 - 정중한 존댓말)": "chat_history_big_bro.json",
    "작은형 (작은형님 - 친근한 존댓말)": "chat_history_small_bro.json",
}

VOICE_MAP = {
    "남자 (활기찬 목소리)": "ko-KR-InJoonNeural",
    "남자 (중저음 목소리)": "ko-KR-HyunsuNeural",
    "여자 (다정한 목소리)": "ko-KR-SunHiNeural",
}

GUEST_SPEAKERS = {
    "친구 (편한 반말 모드)": "지금 대화 상대는 성현님의 친한 '친구'야. 친근하고 유쾌한 반말로 편하게 대답해.",
    "엄마 (어머님 - 다정한 존댓말)": "지금 대화 상대는 성현님의 '어머니'야. 절대 반말하지 말고, 매우 다정하고 공손한 존댓말로 '어머니'라고 호칭하며 따뜻하게 대답해.",
    "아빠 (아버님 - 든든한 존댓말)": "지금 대화 상대는 성현님의 '아버지'야. 절대 반말하지 말고, 예의 바르고 든든한 존댓말로 '아버님'이라고 호칭하며 깔끔하게 대답해.",
    "큰형 (큰형님 - 정중한 존댓말)": "지금 대화 상대는 성현님의 '큰형'이야. 절대 반말하지 말고, 믿음직하고 정중한 존댓말로 '큰형님'이라고 호칭하며 친절하게 대답해.",
    "작은형 (작은형님 - 친근한 존댓말)": "지금 대화 상대는 성현님의 '작은형'이야. 절대 반말하지 말고, 예의를 지키면서도 친근한 존댓말로 '작은형님'이라고 호칭하며 대답해.",
}

SPEAKER_RULES = {
    OWNER_KEY: "지금 대화 상대는 너를 만든 주인 '성현'이야. 친한 베프처럼 반말로 편하게 대답해.",
    **GUEST_SPEAKERS,
}

SPEAKER_VOICE_MAP = {
    OWNER_KEY: "남자 (활기찬 목소리)",
    "친구 (편한 반말 모드)": "남자 (활기찬 목소리)",
    "엄마 (어머님 - 다정한 존댓말)": "여자 (다정한 목소리)",
    "아빠 (아버님 - 든든한 존댓말)": "남자 (중저음 목소리)",
    "큰형 (큰형님 - 정중한 존댓말)": "남자 (중저음 목소리)",
    "작은형 (작은형님 - 친근한 존댓말)": "남자 (중저음 목소리)",
}

PHONE_URI = (
    "url(\"data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23ffffff'>"
    "<path d='M6.62 10.79a15.05 15.05 0 006.59 6.59l2.2-2.2a1 1 0 011.01-.24"
    "c1.12.37 2.33.57 3.58.57a1 1 0 011 1V20a1 1 0 01-1 1C10.07 21 3 13.93 3 5"
    "a1 1 0 011-1h3.5a1 1 0 011 1c0 1.25.2 2.46.57 3.58a1 1 0 01-.25 1.01l-2.2 2.2z'/>"
    "</svg>\")"
)


# ==========================================
# 2. 유틸리티 함수 (사용자별 대화 기록 완전 분리)
# ==========================================
def get_history_file(speaker_name):
    return HISTORY_FILES.get(speaker_name, "chat_history_guest.json")


def load_chat_history(speaker_name):
    fname = get_history_file(speaker_name)
    if os.path.exists(fname):
        try:
            with open(fname, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and len(data) > 0:
                return data
        except Exception:
            pass
    return [{"role": "assistant", "content": WELCOME_MSG}]


def save_chat_history(speaker_name, messages):
    fname = get_history_file(speaker_name)
    try:
        with open(fname, "w", encoding="utf-8") as f:
            json.dump(messages[-50:], f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def reset_chat(speaker_name):
    st.session_state.messages = [{"role": "assistant", "content": WELCOME_MSG}]
    st.session_state.action = None
    st.session_state.tts_text = None
    st.session_state.tts_need_play = False
    st.session_state.last_audio = None
    save_chat_history(speaker_name, st.session_state.messages)


def add_msg(role, content):
    st.session_state.messages.append({"role": role, "content": content})
    save_chat_history(st.session_state.speaker_name, st.session_state.messages)


def get_logo():
    for f in ["logo.jpg", "logo.png", "logo.jpeg"]:
        if os.path.exists(f):
            img = Image.open(f).convert("RGB")
            w, h = img.size
            ImageDraw.Draw(img).rectangle([int(w * 0.8), int(h * 0.8), w, h], fill=(0, 0, 0))
            return img
    return None


def get_real_weather():
    now_ts = time.time()
    cached = st.session_state.get("weather_cache")
    if cached and (now_ts - cached["ts"] < 300):
        return cached["text"]
    try:
        req1 = urllib.request.Request(
            "https://wttr.in/Yongin?format=j1",
            headers={"User-Agent": "curl/7.68.0"},
        )
        with urllib.request.urlopen(req1, timeout=6) as res:
            d = json.loads(res.read().decode("utf-8"))
        cur, w = d["current_condition"][0], d["weather"][0]
        desc = cur["lang_ko"][0]["value"] if cur.get("lang_ko") else cur["weatherDesc"][0]["value"]
        txt = f"용인시 수지구 동천동 | 현재 {cur['temp_C']}°C (체감 {cur['FeelsLikeC']}°C) | {desc} | 최저 {w['mintempC']}°C / 최고 {w['maxtempC']}°C"
        st.session_state["weather_cache"] = {"ts": now_ts, "text": txt}
        return txt
    except Exception:
        pass
    try:
        url2 = (
            "https://api.open-meteo.com/v1/forecast"
            "?latitude=37.338&longitude=127.099"
            "&current=temperature_2m,apparent_temperature,weather_code"
            "&daily=temperature_2m_max,temperature_2m_min&timezone=Asia%2FSeoul"
        )
        wmap = {
            0: "맑음", 1: "대체로 맑음", 2: "구름 조금", 3: "흐림",
            45: "안개", 48: "짙은 안개", 51: "가벼운 이슬비", 53: "이슬비",
            61: "약한 비", 63: "비", 65: "강한 비",
            71: "약한 눈", 73: "눈", 75: "강한 눈", 95: "천둥번개",
        }
        req2 = urllib.request.Request(url2, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req2, timeout=8) as res:
            data = json.loads(res.read().decode("utf-8"))
        cur, daily = data["current"], data["daily"]
        cond = wmap.get(cur.get("weather_code", 0), "흐림")
        txt = f"용인시 수지구 동천동 | 현재 {cur['temperature_2m']}°C (체감 {cur['apparent_temperature']}°C) | {cond} | 최저 {daily['temperature_2m_min'][0]}°C / 최고 {daily['temperature_2m_max'][0]}°C"
        st.session_state["weather_cache"] = {"ts": now_ts, "text": txt}
        return txt
    except Exception as e:
        return f"날씨 연결 지연 ({type(e).__name__})"


def get_kst_now():
    return datetime.now(timezone(timedelta(hours=9))).strftime("%Y년 %m월 %d일 %H시 %M분")


def clean_for_tts(text):
    clean = re.sub(r'[*#_~`\[\]\(\)"\']', "", text).replace("\n", " ").strip()
    return clean if clean else None


def play_audio(tts_text):
    if not tts_text:
        return
    safe_txt = json.dumps(tts_text, ensure_ascii=False)
    voice_name = st.session_state.get("voice_name", "")
    is_female = "여자" in voice_name
    is_low = "중저음" in voice_name
    js_female = "true" if is_female else "false"
    pitch = "1.08" if is_female else ("0.58" if is_low else "0.66")
    rate = "1.02"
    components.html(
        f"""
        <script>
        (function() {{
            const synth = window.parent.speechSynthesis;
            if (!synth) return;
            const speakNow = () => {{
                synth.cancel();
                const u = new SpeechSynthesisUtterance({safe_txt});
                u.lang = 'ko-KR';
                const voices = synth.getVoices() || [];
                const ko = voices.filter(v => v.lang && v.lang.toLowerCase().includes('ko'));
                const isFemale = {js_female};
                let picked = null;
                if (isFemale) {{
                    picked = ko.find(v => /sunhi|heami|yuna|jiyoon|seoyeon|female|여성|여자/i.test(v.name)) || ko[0];
                }} else {{
                    picked = ko.find(v => /injoon|hyunsu|bongjin|gookmin|jimin|male|남성|남자|minho/i.test(v.name));
                    if (!picked && ko.length > 1) {{
                        picked = ko.find(v => !/sunhi|heami|yuna|female|여성|여자/i.test(v.name)) || ko[ko.length - 1];
                    }} else if (!picked) {{
                        picked = ko[0];
                    }}
                }}
                if (picked) u.voice = picked;
                const gotRealMale = picked && /injoon|hyunsu|bongjin|gookmin|male|남성|남자|minho/i.test(picked.name);
                u.pitch = (!isFemale && gotRealMale) ? 0.95 : {pitch};
                u.rate = {rate};
                synth.speak(u);
            }};
            if ((synth.getVoices() || []).length === 0) {{
                synth.addEventListener('voiceschanged', speakNow, {{ once: true }});
                setTimeout(speakNow, 250);
            }} else {{
                speakNow();
            }}
        }})();
        </script>
        """,
        height=0,
    )


def to_banmal(text):
    pairs = [
        ("안녕하세요!", "안녕!"), ("안녕하세요", "안녕"),
        ("반갑습니다!", "반가워!"), ("반갑습니다", "반가워"),
        ("입니다!", "야!"), ("입니다.", "야."), ("입니다", "야"),
        ("습니다!", "어!"), ("습니다.", "어."), ("습니다", "어"),
        ("있으신가요?", "있어?"), ("있나요?", "있어?"),
        ("인가요?", "이야?"), ("할까요?", "할까?"),
        ("주세요!", "줘!"), ("주세요.", "줘."), ("주세요", "줘"),
        ("해요!", "해!"), ("해요.", "해."),
        ("에요!", "야!"), ("에요.", "야."),
        ("예요!", "야!"), ("예요.", "야."),
    ]
    for a, b in pairs:
        text = text.replace(a, b)
    return text


def stt_ko(audio_file):
    rec = sr.Recognizer()
    rec.pause_threshold = 0.8
    try:
        with sr.AudioFile(io.BytesIO(audio_file.getvalue())) as src:
            txt = rec.recognize_google(rec.record(src), language="ko-KR")
        return txt.strip() if txt else None
    except Exception:
        return None


def get_action(kind, param=""):
    q = urllib.parse.quote(param)
    num = re.sub(r"[^0-9+]", "", param)
    table = {
        "youtube": ("유튜브 추천 영상", f"https://m.youtube.com/results?search_query={q}" if param else "https://m.youtube.com"),
        "naver": ("네이버 검색", f"https://m.search.naver.com/search.naver?query={q}" if param else "https://m.naver.com"),
        "map": ("동천동·주변 지도", f"https://m.map.naver.com/search2/search.naver?query={q}" if param else "https://m.map.naver.com"),
        "call": ("전화 걸기", f"tel:{num}"),
        "sms": ("문자 보내기", f"sms:{num}"),
        "music": ("유튜브 뮤직 추천", f"https://music.youtube.com/search?q={q}" if param else "https://music.youtube.com"),
        "weather": ("동천동 날씨 보기", f"https://m.search.naver.com/search.naver?query={q or '동천동+날씨'}"),
        "news": ("최신 뉴스 보기", "https://news.naver.com"),
    }
    return table.get(kind)


def parse_action(reply, allow_phone_ctrl):
    am = re.search(r"\[ACTION:([a-zA-Z]+)\|?(.*?)\]", reply)
    clean = re.sub(r"\[ACTION:.*?\]", "", reply).strip()
    if not am:
        return clean, None
    kind = am.group(1).lower()
    param = am.group(2).strip()
    safe_kinds = {"youtube", "naver", "map", "music", "weather", "news"}
    if kind in safe_kinds or allow_phone_ctrl:
        return clean, get_action(kind, param)
    return clean, None


def build_system_prompt(speaker_name, is_owner, allow_ctrl, my_profile):
    speaker_rule = SPEAKER_RULES[speaker_name]
    real_weather = get_real_weather()
    kst_now = get_kst_now()
    c_rule = (
        "전화/문자 요청 시에도 대답 끝에 [ACTION:call|번호] 또는 [ACTION:sms|번호]를 붙여라."
        if allow_ctrl
        else "전화/문자 등 직접 폰 조작 요청 시 먼저 통화를 시작하고 제어권 허용 버튼을 켜달라고 안내해라."
    )
    mood_rule = (
        "[기분·상황 맞춤 원클릭 액션 규칙]\n"
        "사용자가 감정이나 상황을 말하면 진심으로 공감해 주면서, 대답 맨 끝에 아래 태그 중 딱 1개를 자동으로 붙여라:\n"
        "- 우울/스트레스/화남/기분 안 좋음 -> [ACTION:music|기분전환 신나는 노래]\n"
        "- 피곤/지침/졸림/잠 안 옴 -> [ACTION:music|편안한 힐링 수면 음악]\n"
        "- 배고픔/야식/밥/맛집 고민 -> [ACTION:map|동천동 맛집]\n"
        "- 심심함/놀거리/볼거리 고민 -> [ACTION:youtube|재밌는 쇼츠 레전드]\n"
        "- 추움/더움/외출 전/비 올까 -> [ACTION:weather|동천동 날씨]\n"
        "- 그 외 유튜브/네이버/지도/음악/뉴스 요청 시 -> 알맞은 [ACTION:종류|검색어]"
    )
    profile_block = (
        f"[주인(성현님) 프로필]\n{my_profile}"
        if (is_owner and my_profile)
        else f"[주의] 지금 대화 상대는 성현님이 아니라 '{speaker_name}'이다. 절대 상대를 성현님으로 착각하지 마라."
    )
    return (
        f"너는 성현님이 만든 AI 비서 '자비스'다. {speaker_rule}\n"
        f"[핵심 원칙] 사용자의 질문 의도와 중점을 정확히 파악해 핵심만 명확하게 1~2문장으로 답하라. "
        f"질문과 상관없는 날씨·시간·프로필 이야기는 절대 먼저 꺼내지 마라. "
        f"문장은 반드시 자연스럽게 끝맺어라.\n"
        f"[참고 정보] 현재 시각: {kst_now} / 날씨: {real_weather}\n"
        f"{mood_rule}\n{c_rule}\n{profile_block}"
    )


def get_groq_models(client):
    if st.session_state.get("live_models"):
        return st.session_state.live_models
    try:
        live = [m.id for m in client.models.list().data]
        skip = ["whisper", "guard", "tts", "orpheus", "playai", "canopylabs", "embed", "compound"]
        pref = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "llama-3.1-8b-instant"]
        picked = [m for m in pref if m in live] + [m for m in live if m not in pref and not any(k in m.lower() for k in skip)]
        if picked:
            st.session_state.live_models = picked
            return picked
    except Exception:
        pass
    return ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]


def ask_jarvis(client, sys_p, history):
    msgs = [{"role": "system", "content": sys_p}] + history[-12:]
    candidates = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"] + get_groq_models(client)[:2]
    last_err = None
    for mn in dict.fromkeys(candidates):
        try:
            res = client.chat.completions.create(
                model=mn,
                messages=msgs,
                temperature=0.45,
                max_tokens=512,
                timeout=15,
            )
            if res.choices and res.choices[0].message.content:
                return res.choices[0].message.content, None
        except Exception as e:
            last_err = e
    return None, last_err


def sync_pill(start_ms, in_call, visible):
    js_call = "true" if in_call else "false"
    js_vis = "true" if visible else "false"
    components.html(
        f"""
        <script>
        (function() {{
            const doc = window.parent.document, win = window.parent;
            const visible = {js_vis}, inCall = {js_call}, startTs = {start_ms or 0};
            let grip = doc.getElementById('jarvis-top-grip');
            if (!visible) {{
                if (grip) grip.remove();
                if (win._jarvisTimerId) clearInterval(win._jarvisTimerId);
                return;
            }}
            const getPill = () => doc.querySelector('div[data-testid="stHorizontalBlock"]:has(.pill-marker)');
            if (!grip) {{
                grip = doc.createElement('div');
                grip.id = 'jarvis-top-grip';
                grip.textContent = '=';
                grip.style.cssText = 'position:fixed;width:64px;height:22px;line-height:18px;text-align:center;color:#b0b0b8;font-size:20px;font-weight:900;cursor:grab;user-select:none;touch-action:none;z-index:999999';
                doc.body.appendChild(grip);
                let drag = false, ox = 0, oy = 0;
                const sDrag = (cx, cy) => {{
                    const p = getPill(); if (!p) return;
                    drag = true; const r = p.getBoundingClientRect();
                    ox = cx - r.left; oy = cy - r.top;
                    p.style.transform = 'none'; p.style.left = r.left + 'px'; p.style.top = r.top + 'px';
                }};
                const mDrag = (cx, cy) => {{
                    if (!drag) return; const p = getPill(); if (!p) return;
                    const nx = Math.max(4, Math.min(win.innerWidth - p.offsetWidth - 4, cx - ox));
                    const ny = Math.max(4, Math.min(win.innerHeight - p.offsetHeight - 4, cy - oy));
                    p.style.left = nx + 'px'; p.style.top = ny + 'px';
                    win._jarvisPillPos = {{ left: nx + 'px', top: ny + 'px' }};
                    syncPos();
                }};
                grip.addEventListener('mousedown', e => {{ e.preventDefault(); sDrag(e.clientX, e.clientY); }});
                doc.addEventListener('mousemove', e => mDrag(e.clientX, e.clientY));
                doc.addEventListener('mouseup', () => drag = false);
                grip.addEventListener('touchstart', e => {{ if (e.touches[0]) sDrag(e.touches[0].clientX, e.touches[0].clientY); }}, {{passive: true}});
                doc.addEventListener('touchmove', e => {{ if (e.touches[0]) mDrag(e.touches[0].clientX, e.touches[0].clientY); }}, {{passive: true}});
                doc.addEventListener('touchend', () => drag = false);
            }}
            function syncPos() {{
                const p = getPill(); if (!p || !grip) return;
                if (win._jarvisPillPos) {{ p.style.transform = 'none'; p.style.left = win._jarvisPillPos.left; p.style.top = win._jarvisPillPos.top; }}
                const r = p.getBoundingClientRect();
                grip.style.left = (r.left + r.width / 2 - 32) + 'px';
                grip.style.top = (r.top + 1) + 'px';
            }}
            syncPos();
            if (win._jarvisTimerId) clearInterval(win._jarvisTimerId);
            const tick = () => {{
                syncPos();
                const el = doc.getElementById('jarvis-pill-status');
                if (!el) return;
                if (!inCall) {{ el.textContent = '통화걸기'; el.style.color = '#e5e5ea'; return; }}
                const d = Math.max(0, Math.floor((Date.now() - startTs) / 1000));
                el.textContent = String(Math.floor(d / 60)).padStart(2, '0') + ':' + String(d % 60).padStart(2, '0');
                el.style.color = '#34c759';
            }};
            tick(); win._jarvisTimerId = setInterval(tick, 500);
        }})();
        </script>
        """,
        height=0,
    )


# ==========================================
# 3. 페이지 초기 설정 및 스타일
# ==========================================
logo = get_logo()
st.set_page_config(page_title="자비스", page_icon=logo or "🤖")

components.html(
    "<script>const d=window.parent.document.documentElement;"
    "d.setAttribute('lang','ko');d.setAttribute('translate','no');"
    "d.classList.add('notranslate');</script>",
    height=0,
)

st.markdown(
    f"""
    <style>
    div.stButton > button[kind="primary"] {{
        background: linear-gradient(90deg, #FF6B00, #FF2E2E) !important;
        color: #fff !important; border: none !important; border-radius: 30px !important;
        padding: 12px 24px !important; font-size: 18px !important; font-weight: bold !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.pill-marker) {{
        position: fixed !important; top: 56px; left: 50%; transform: translateX(-50%);
        display: flex !important; flex-direction: row !important; flex-wrap: nowrap !important;
        justify-content: space-between !important; align-items: center !important;
        width: 268px !important; max-width: 268px !important; height: 84px !important;
        margin: 0 !important; background: #0b0c10 !important; border: 2px solid #2c2f3a !important;
        border-radius: 999px !important; padding: 10px 12px 0 12px !important; gap: 0 !important;
        z-index: 999990 !important; box-shadow: 0 12px 28px rgba(0,0,0,0.55) !important;
    }}
    div[data-testid="stAppViewBlockContainer"]:has(.pill-marker) {{
        padding-top: 115px !important;
        padding-bottom: 205px !important;
    }}
    div[data-testid="stAppViewBlockContainer"]:not(:has(.pill-marker)) {{
        padding-top: 28px !important;
        padding-bottom: 205px !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.pill-marker) > div[data-testid="stColumn"] {{
        width: auto !important; min-width: 0 !important; flex: 0 0 auto !important;
        display: flex !important; flex-direction: column !important; align-items: center !important;
        justify-content: center !important; height: 100% !important; padding: 0 !important; margin: 0 !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.pill-marker) div[data-testid="stVerticalBlock"] {{
        gap: 0 !important; align-items: center !important; justify-content: center !important;
    }}
    div[data-testid="stElementContainer"]:has(.pill-marker),
    div[data-testid="stElementContainer"]:has(.red-btn) {{ display: none !important; }}
    div[data-testid="stHorizontalBlock"]:has(.pill-marker) div.stButton {{
        margin: 0 !important; padding: 0 !important; line-height: 0 !important;
    }}
    div[data-testid="stColumn"]:has(.green-btn) div.stButton > button {{
        width: 54px !important; height: 54px !important; min-width: 54px !important;
        border-radius: 50% !important; background-color: #34c759 !important;
        background-image: {PHONE_URI} !important; background-repeat: no-repeat !important;
        background-position: center center !important; background-size: 25px 25px !important;
        color: transparent !important; border: none !important; padding: 0 !important; margin: 0 !important;
    }}
    div[data-testid="stColumn"]:has(.red-btn) div.stButton > button {{
        width: 54px !important; height: 54px !important; min-width: 54px !important;
        border-radius: 50% !important; background-color: #ff3b30 !important;
        background-image: {PHONE_URI} !important; background-repeat: no-repeat !important;
        background-position: center center !important; background-size: 25px 25px !important;
        color: transparent !important; border: none !important; padding: 0 !important; margin: 0 !important;
        transform: rotate(135deg);
    }}
    div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .bottom-dock-marker) {{
        position: fixed !important; bottom: 0 !important; left: 50% !important;
        transform: translateX(-50%) !important; width: 100% !important; max-width: 730px !important;
        background: var(--background-color, #ffffff) !important;
        border-top: 1px solid rgba(128, 128, 128, 0.25) !important;
        padding: 8px 16px 12px 16px !important; z-index: 99990 !important;
        box-shadow: 0 -4px 16px rgba(0, 0, 0, 0.08) !important; gap: 6px !important;
    }}
    div[data-testid="stElementContainer"]:has(.bottom-dock-marker) {{ display: none !important; }}
    [data-testid='stAudioInput']>div {{
        min-height: 58px !important; border-radius: 16px !important;
        border: 2px solid #34c759 !important; padding: 4px 10px !important;
    }}
    [data-testid='stAudioInput'] button {{ width: 44px !important; height: 44px !important; transform: scale(1.05); }}
    .action-card {{
        background: #1b2234; border-left: 4px solid #3498db;
        padding: 12px 16px; border-radius: 12px; margin: 10px 0; color: #ffffff;
    }}
    .owner-badge {{
        background: linear-gradient(90deg, #1b2234, #2b3554);
        border: 1px solid #3498db; color: #e5efff;
        padding: 6px 12px; border-radius: 999px; font-size: 13px; font-weight: 700;
        display: inline-block; margin-bottom: 8px;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

my_profile = st.secrets.get("MY_PROFILE", "").strip()

st.session_state.setdefault("started", False)
st.session_state.setdefault("show_pw_box", False)
st.session_state.setdefault("is_owner", False)
st.session_state.setdefault("in_call", False)
st.session_state.setdefault("call_ts", None)
st.session_state.setdefault("ctrl", True)
st.session_state.setdefault("action", None)
st.session_state.setdefault("messages", [{"role": "assistant", "content": WELCOME_MSG}])
st.session_state.setdefault("last_audio", None)
st.session_state.setdefault("tts_text", None)
st.session_state.setdefault("tts_need_play", False)
st.session_state.setdefault("speaker_name", "친구 (편한 반말 모드)")
st.session_state.setdefault("voice_name", SPEAKER_VOICE_MAP["친구 (편한 반말 모드)"])


# ==========================================
# 4. 화면 1: 시작 화면 (검은 배경 + 선명한 드롭다운)
# ==========================================
if not st.session_state.started:
    sync_pill(0, False, False)
    st.markdown(
        """
        <style>
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
            background-color: #000000 !important;
            color: #ffffff !important;
        }
        h1, h2, h3, label, .stMarkdown p {
            color: #ffffff !important;
        }
        div.stButton > button[kind="primary"] {
            background: #ffffff !important;
            color: #000000 !important;
            border: 2px solid #ffffff !important;
            border-radius: 30px !important;
            padding: 12px 24px !important;
            font-size: 18px !important;
            font-weight: bold !important;
        }
        div.stButton > button[kind="primary"] * { color: #000000 !important; }
        div.stButton > button[kind="tertiary"] { color: #d0d0d0 !important; }
        div[data-testid="stSelectbox"] div[data-baseweb="select"] > div {
            background-color: #111111 !important;
            color: #ffffff !important;
            border: 1px solid #ffffff !important;
        }
        div[data-testid="stSelectbox"] div[data-baseweb="select"] span,
        div[data-testid="stSelectbox"] div[data-baseweb="select"] input {
            color: #ffffff !important;
        }
        div[data-baseweb="popover"] ul,
        div[data-baseweb="popover"] li,
        div[data-baseweb="popover"] li *,
        ul[role="listbox"],
        ul[role="listbox"] li,
        ul[role="listbox"] li * {
            background-color: #ffffff !important;
            color: #000000 !important;
        }
        div[data-baseweb="popover"] li:hover,
        div[data-baseweb="popover"] li:hover *,
        ul[role="listbox"] li:hover,
        ul[role="listbox"] li:hover * {
            background-color: #e6e6e6 !important;
            color: #000000 !important;
        }
        div[data-testid="stFormSubmitButton"] > button {
            background-color: #ffffff !important;
            color: #000000 !important;
            border: none !important;
            font-weight: bold !important;
        }
        div[data-testid="stFormSubmitButton"] > button * { color: #000000 !important; }
        input[type="password"] {
            background-color: #111111 !important;
            color: #ffffff !important;
            border: 1px solid #ffffff !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("<br>", unsafe_allow_html=True)
    if logo is not None:
        _, cm, _ = st.columns([1.2, 1, 1.2])
        cm.image(logo, use_container_width=True)

    c_hi, c_own = st.columns([2.2, 1])
    with c_hi:
        st.markdown(
            '<div class="notranslate" translate="no" style="text-align:right;padding-top:4px;">'
            '<h1 style="margin:0;color:#ffffff;">반가워요!</h1></div>',
            unsafe_allow_html=True,
        )
    with c_own:
        st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
        if st.button("성현님이신가요?", key="btn_owner_ask", type="tertiary"):
            st.session_state.show_pw_box = not st.session_state.show_pw_box

    if st.session_state.show_pw_box:
        with st.form("owner_pw_form"):
            pw_in = st.text_input("성현님 전용 비밀번호", type="password", placeholder="비밀번호 입력")
            if st.form_submit_button("전용 자비스 입장", use_container_width=True):
                if pw_in == OWNER_PW:
                    st.session_state.is_owner = True
                    st.session_state.speaker_name = OWNER_KEY
                    st.session_state.voice_name = SPEAKER_VOICE_MAP[OWNER_KEY]
                    st.session_state.messages = load_chat_history(OWNER_KEY)
                    st.session_state.action = None
                    st.session_state.tts_text = None
                    st.session_state.tts_need_play = False
                    st.session_state.started = True
                    st.session_state.in_call = False
                    st.session_state.show_pw_box = False
                    st.rerun()
                else:
                    st.error("비밀번호가 틀렸어요!")

    st.markdown("<br>", unsafe_allow_html=True)
    guest_choice = st.selectbox(
        "사용자를 선택하세요 (입장 후 변경 불가)",
        list(GUEST_SPEAKERS.keys()),
        index=0,
    )

    guest_pw = ""
    if guest_choice in FAMILY_PW:
        guest_pw = st.text_input(
            f"{guest_choice.split(' ')[0]} 전용 비밀번호",
            type="password",
            placeholder="비밀번호 입력",
            key="guest_pw_input",
        )

    if st.button("시작하기", type="primary", use_container_width=True):
        if guest_choice in FAMILY_PW and guest_pw != FAMILY_PW[guest_choice]:
            st.error("비밀번호가 틀렸어요!")
        else:
            st.session_state.is_owner = False
            st.session_state.speaker_name = guest_choice
            st.session_state.voice_name = SPEAKER_VOICE_MAP[guest_choice]
            st.session_state.messages = load_chat_history(guest_choice)
            st.session_state.action = None
            st.session_state.tts_text = None
            st.session_state.tts_need_play = False
            st.session_state.started = True
            st.session_state.in_call = False
            st.rerun()


# ==========================================
# 5. 화면 2: 자비스 대화 화면
# ==========================================
else:
    with st.sidebar:
        st.header("자비스 설정")
        st.info(f"현재 사용자: **{st.session_state.speaker_name}**\n\n*(대화 중에는 변경할 수 없습니다)*")
        st.session_state.voice_name = st.selectbox(
            "목소리 (수동 변경 가능)",
            list(VOICE_MAP.keys()),
            index=list(VOICE_MAP.keys()).index(st.session_state.voice_name),
        )
        st.caption("현재 날씨: " + get_real_weather())
        if st.session_state.in_call:
            st.caption("제어권: " + ("ON" if st.session_state.ctrl else "OFF"))
        st.caption(f"💾 개인 대화 기록 분리 저장 중 ({get_history_file(st.session_state.speaker_name)})")
        if st.button("대화 내용 비우기", use_container_width=True):
            reset_chat(st.session_state.speaker_name)
            st.rerun()
        if st.button("처음 화면으로 나가기", use_container_width=True):
            st.session_state.started = False
            st.session_state.in_call = False
            st.session_state.call_ts = None
            st.session_state.is_owner = False
            st.session_state.action = None
            st.session_state.tts_text = None
            st.session_state.tts_need_play = False
            st.session_state.messages = [{"role": "assistant", "content": WELCOME_MSG}]
            st.rerun()

    is_banmal = st.session_state.speaker_name in (OWNER_KEY, "친구 (편한 반말 모드)")

    if st.session_state.is_owner:
        st.markdown('<span class="owner-badge">🔒 성현님 전용 자비스</span>', unsafe_allow_html=True)

    # 통화 중일 때만 상단 검은색 통화 바 + 폰 제어권 스위치 표시
    if st.session_state.in_call:
        c_left, c_mid, c_right = st.columns([1, 1, 1])
        with c_left:
            st.markdown('<span class="pill-marker green-btn"></span>', unsafe_allow_html=True)
            if st.button(" ", key="btn_call_start"):
                st.session_state.call_ts = int(datetime.now().timestamp() * 1000)
                st.session_state.tts_text = clean_for_tts(WELCOME_MSG)
                st.session_state.tts_need_play = True
                st.rerun()
        with c_mid:
            st.markdown(
                '<div id="jarvis-pill-status" style="text-align:center;color:#34c759;'
                'font-size:15px;font-weight:800;white-space:nowrap;line-height:1;margin-top:6px;">00:00</div>',
                unsafe_allow_html=True,
            )
        with c_right:
            st.markdown('<span class="red-btn"></span>', unsafe_allow_html=True)
            if st.button(" ", key="btn_call_end"):
                st.session_state.in_call = False
                st.session_state.call_ts = None
                st.session_state.tts_text = None
                st.session_state.tts_need_play = False
                st.toast("통화가 종료되었습니다.")
                st.rerun()

        sync_pill(st.session_state.call_ts, True, True)
        st.session_state.ctrl = st.toggle("📱 폰 제어권 허용 (앱·검색·전화 실행)", value=st.session_state.ctrl)
    else:
        sync_pill(0, False, False)

    # 기분·상황 맞춤 원클릭 추천 카드
    if st.session_state.action:
        t_act, u_act = st.session_state.action
        st.markdown(f'<div class="action-card">✨ <b>맞춤 추천:</b> {t_act}</div>', unsafe_allow_html=True)
        st.link_button(f"🚀 [{t_act}] 바로 열기", u_act, use_container_width=True)

    client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=st.secrets["GROQ_API_KEY"])

    chat_box = st.container()
    with chat_box:
        for m in st.session_state.messages:
            av = (logo or "🤖") if m["role"] == "assistant" else "🧑"
            with st.chat_message(m["role"], avatar=av):
                st.write(m["content"])

    bottom_dock = st.container()
    with bottom_dock:
        st.markdown('<span class="bottom-dock-marker"></span>', unsafe_allow_html=True)
        audio_val = st.audio_input("🎙️ 마이크 버튼을 누르고 통화하듯 말해봐!")
        with st.form("f_txt", clear_on_submit=True):
            c1, c2, c3 = st.columns([3.4, 1, 1.3])
            typed = c1.text_input("입력", placeholder="말하거나 명령 내리기", label_visibility="collapsed")
            sent = c2.form_submit_button("전송", use_container_width=True)
            call_label = "🔴 종료" if st.session_state.in_call else "📞 통화"
            call_btn = c3.form_submit_button(call_label, use_container_width=True)

    if call_btn:
        if not st.session_state.in_call:
            st.session_state.in_call = True
            st.session_state.call_ts = int(datetime.now().timestamp() * 1000)
            st.session_state.tts_text = clean_for_tts(WELCOME_MSG)
            st.session_state.tts_need_play = True
            st.toast("통화를 시작합니다!")
        else:
            st.session_state.in_call = False
            st.session_state.call_ts = None
            st.session_state.tts_text = None
            st.session_state.tts_need_play = False
            st.toast("통화가 종료되었습니다.")
        st.rerun()

    user_text = None
    if sent and typed.strip():
        user_text = typed.strip()
    elif audio_val is not None and audio_val.file_id != st.session_state.last_audio:
        st.session_state.last_audio = audio_val.file_id
        with chat_box:
            with st.spinner("듣는 중..."):
                user_text = stt_ko(audio_val)
            if not user_text:
                st.warning("목소리가 잘 안 들렸어! 다시 말해줘!")

    if user_text:
        add_msg("user", user_text)
        with chat_box:
            with st.chat_message("user", avatar="🧑"):
                st.write(user_text)
            with st.chat_message("assistant", avatar=logo or "🤖"):
                box = st.empty()
                box.info("생각 중이야... 잠시만!")
                try:
                    allow_ctrl = bool(st.session_state.in_call and st.session_state.ctrl)
                    sys_p = build_system_prompt(
                        st.session_state.speaker_name,
                        st.session_state.is_owner,
                        allow_ctrl,
                        my_profile,
                    )
                    reply, err = ask_jarvis(client, sys_p, st.session_state.messages)
                    if reply:
                        clean, action = parse_action(reply, allow_ctrl)
                        if is_banmal:
                            clean = to_banmal(clean)
                        if not clean:
                            clean = "음... 다시 한 번 말해줄래?" if is_banmal else "죄송합니다, 다시 말씀해 주시겠어요?"
                        st.session_state.action = action
                        box.write(clean)
                        add_msg("assistant", clean)
                        st.session_state.tts_text = clean_for_tts(clean)
                        st.session_state.tts_need_play = True
                        if st.session_state.action:
                            st.rerun()
                    else:
                        err_msg = f"앗, 대답을 가져오지 못했어! 오류 내용: {err}"
                        box.error(err_msg)
                        add_msg("assistant", err_msg)
                except Exception as e:
                    err_msg = f"오류가 생겼어: {e}"
                    box.error(err_msg)
                    add_msg("assistant", err_msg)

    if st.session_state.get("tts_need_play") and st.session_state.get("tts_text"):
        play_audio(st.session_state.tts_text)
        st.session_state.tts_need_play = False
