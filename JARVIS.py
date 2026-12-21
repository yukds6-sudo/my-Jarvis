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
CHAT_HISTORY_FILE = "chat_history.json"
OWNER_PW = st.secrets.get("OWNER_PW", "yuk101455")
OWNER_KEY = "나 (성현 - 반말 모드)"
WELCOME_MSG = "반가워요!"

FAMILY_PW = {
    "엄마 (어머님 - 다정한 존댓말)": st.secrets.get("0816", "mom1234"),
    "아빠 (아버님 - 든든한 존댓말)": st.secrets.get("1014", "dad1234"),
    "큰형 (큰형님 - 정중한 존댓말)": st.secrets.get("0716", "big1234"),
    "작은형 (작은형님 - 친근한 존댓말)": st.secrets.get("0112", "small1234"),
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
# 2. 유틸리티 함수 (역할별 깔끔하게 분리)
# ==========================================
def load_chat_history():
    if os.path.exists(CHAT_HISTORY_FILE):
        try:
            with open(CHAT_HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and len(data) > 0:
                return data
        except Exception:
            pass
    return [{"role": "assistant", "content": WELCOME_MSG}]


def save_chat_history(messages):
    try:
        with open(CHAT_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(messages[-50:], f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def reset_chat(save_if_owner=False):
    st.session_state.messages = [{"role": "assistant", "content": WELCOME_MSG}]
    st.session_state.action = None
    st.session_state.tts_text = None
    st.session_state.tts_need_play = False
    st.session_state.last_audio = None
    if save_if_owner and st.session_state.is_owner:
        save_chat_history(st.session_state.messages)


def add_msg(role, content):
    st.session_state.messages.append({"role": role, "content": content})
    if st.session_state.is_owner:
        save_chat_history(st.session_state.messages)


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
    is_female = "여자" in st.session_state.get("voice_name", "")
    is_low = "중저음" in st.session_state.get("voice_name", "")
    js_female = "true" if is_female else "false"
    pitch = "1.08" if is_female else ("0.72" if is_low else "0.82")
    rate = "1.05"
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
                    picked = ko.find(v => /sunhi|heami|yuna|female|여성|여자/i.test(v.name)) || ko[0];
                }} else {{
                    picked = ko.find(v => /injoon|hyunsu|bongjin|gookmin|jimin|male|남성|남자/i.test(v.name))
                          || (ko.length > 1 ? ko[1] : ko[0]);
                }}
                if (picked) u.voice = picked;
                const gotRealMale = picked && /injoon|hyunsu|bongjin|gookmin|male|남성|남자/i.test(picked.name
