import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
import edge_tts, asyncio, speech_recognition as sr
import os, io, wave, tempfile, re, base64, urllib.parse
from datetime import datetime
from PIL import Image, ImageDraw

def get_clean_logo():
    for fname in ["logo.jpg", "logo.png", "logo.jpeg"]:
        if os.path.exists(fname):
            img = Image.open(fname).convert("RGB")
            w, h = img.size
            draw = ImageDraw.Draw(img)
            draw.rectangle([int(w * 0.8), int(h * 0.8), w, h], fill=(0, 0, 0))
            return img
    return None

jarvis_logo = get_clean_logo()
st.set_page_config(page_title="자비스 통화", page_icon=jarvis_logo or "📞")

components.html(
    "<script>"
    "const d=window.parent.document.documentElement;"
    "d.setAttribute('lang','ko');d.setAttribute('translate','no');"
    "d.classList.add('notranslate');"
    "</script>",
    height=0,
)

# 아이폰 스타일 가로로 긴 알약(캡슐) 바 + 빨강/초록 원형 수화기 버튼 CSS
st.markdown(
    """
    <style>
    /* 아이폰 가로형 알약(캡슐) 컨테이너 */
    .iphone-pill-box {
        max-width: 310px;
        height: 82px;
        margin: 10px auto 0 auto;
        background: rgba(38, 42, 52, 0.92);
        border: 1px solid rgba(255, 255, 255, 0.14);
        border-radius: 999px;
        padding: 8px 10px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.45);
    }
    /* 알약 내부 컬럼 정렬 보정 */
    div[data-testid="stHorizontalBlock"].pill-row {
        max-width: 300px !important;
        margin: -74px auto 12px auto !important;
        padding: 0 12px !important;
        align-items: center !important;
    }
    /* 빨간색 동그란 거절/끊기 수화기 버튼 */
    .red-phone-btn div.stButton > button {
        width: 64px !important;
        height: 64px !important;
        border-radius: 50% !important;
        background: #ff3b30 !important;
        color: #ffffff !important;
        border: none !important;
        padding: 0 !important;
        margin: 0 auto !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        font-size: 26px !important;
        box-shadow: 0 4px 14px rgba(255, 59, 48, 0.45) !important;
        transform: rotate(135deg);
        transition: transform 0.15s ease !important;
    }
    .red-phone-btn div.stButton > button:hover {
        transform: rotate(135deg) scale(1.07) !important;
    }
    /* 초록색 동그란 통화 수락 수화기 버튼 */
    .green-phone-btn div.stButton > button {
        width: 64px !important;
        height: 64px !important;
        border-radius: 50% !important;
        background: #34c759 !important;
        color: #ffffff !important;
        border: none !important;
        padding: 0 !important;
        margin: 0 auto !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        font-size: 26px !important;
        box-shadow: 0 4px 14px rgba(52, 199, 89, 0.45) !important;
        transition: transform 0.15s ease !important;
    }
    .green-phone-btn div.stButton > button:hover {
        transform: scale(1.07) !important;
    }
    /* 마이크 입력창 스타일 */
    [data-testid='stAudioInput']{padding:8px 0}
    [data-testid='stAudioInput']>div{
        min-height:76px!important;
        border-radius:20px!important;
        border:2px solid #34c759!important;
        padding:8px 16px!important;
    }
    [data-testid='stAudioInput'] button{width:54px!important;height:54px!important;transform:scale(1.15)}
    [data-testid='stAudioInput'] button svg{width:30px!important;height:30px!important}
    .action-card {
        background: #1b2234;
        border-left: 4px solid #3498db;
        padding: 12px 16px;
        border-radius: 12px;
        margin: 10px 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

async def _save_tts(text, voice, path):
    await edge_tts.Communicate(text, voice, rate="+3%", pitch="-8Hz").save(path)

def make_audio(text, voice="ko-KR-HyunsuNeural"):
    try:
        clean = re.sub(r'[*#_~`\[\]\(\)"\']', "", text).replace("\n", " ").strip()
        if not clean:
            return None
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
            path = f.name
        asyncio.run(_save_tts(clean, voice, path))
        data = open(path, "rb").read()
        os.remove(path)
        return base64.b64encode(data).decode("utf-8")
    except Exception:
        return None

def play_audio(b64):
    if b64:
        html = f'<audio controls autoplay style="width:100%;height:38px;"><source src="data:audio/mp3;base64,{b64}" type="audio/mp3"></audio>'
        components.html(html, height=50)

def force_banmal(text):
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

def _stt_part(rec, buf):
    try:
        with sr.AudioFile(buf) as src:
            return rec.recognize_google(rec.record(src), language="ko-KR")
    except Exception:
        return ""

def recognize_korean(audio_file):
    rec = sr.Recognizer()
    rec.pause_threshold = 3.0
    rec.dynamic_energy_threshold = True
    try:
        raw = audio_file.getvalue()
        with wave.open(io.BytesIO(raw), "rb") as wf:
            ch, sw, fr, tot = wf.getnchannels(), wf.getsampwidth(), wf.getframerate(), wf.getnframes()
            step = int(fr * 12)
            parts = []
            for pos in range(0, tot, step):
                wf.setpos(pos)
                buf = io.BytesIO()
                with wave.open(buf, "wb") as out:
                    out.setnchannels(ch); out.setsampwidth(sw); out.setframerate(fr)
                    out.writeframes(wf.readframes(step))
                buf.seek(0)
                t = _stt_part(rec, buf)
                if t:
                    parts.append(t)
        return " ".join(parts).strip() or None
    except Exception:
        audio_file.seek(0)
        return _stt_part(rec, audio_file) or None

def build_phone_action(action_type, param=""):
    q = urllib.parse.quote(param)
    actions = {
        "youtube": ("유튜브 실행 / 검색", f"https://m.youtube.com/results?search_query={q}" if param else "https://m.youtube.com"),
        "naver": ("네이버 검색 열기", f"https://m.search.naver.com/search.naver?query={q}" if param else "https://m.naver.com"),
        "map": ("네이버 지도 / 길찾기", f"https://m.map.naver.com/search2/search.naver?query={q}" if param else "https://m.map.naver.com"),
        "call": ("전화 다이얼 열기", f"tel:{re.sub(r'[^0-9+]', '', param)}"),
        "sms": ("문자 메시지 앱 열기", f"sms:{re.sub(r'[^0-9+]', '', param)}"),
        "music": ("유튜브 뮤직 실행", f"https://music.youtube.com/search?q={q}" if param else "https://music.youtube.com"),
        "weather": ("오늘 날씨 확인", "https://m.search.naver.com/search.naver?query=오늘+날씨"),
        "news": ("최신 뉴스 보기", "https://news.naver.com"),
    }
    return actions.get(action_type)

my_profile = st.secrets.get("MY_PROFILE", "").strip()
voice_id = "ko-KR-HyunsuNeural"
welcome_msg = "안녕하세요, 저는 성현님만의 AI비서 자비스입니다. 궁금하신게 있으신가요?"

st.session_state.setdefault("started", False)
st.session_state.setdefault("call_start_ts", None)
st.session_state.setdefault("phone_control", True)
st.session_state.setdefault("pending_action", None)
st.session_state.setdefault("messages", [{"role": "assistant", "content": welcome_msg}])
st.session_state.setdefault("last_audio_id", None)
st.session_state.setdefault("latest_b64_audio", None)

# ==========================================
# [화면 1] 아이폰 전화 수신 화면 (가로 알약 바 안의 빨강·초록 수화기)
# ==========================================
if not st.session_state.started:
    st.markdown("<br>", unsafe_allow_html=True)
    if jarvis_logo is not None:
        _, cm, _ = st.columns([1.3, 1, 1.3])
        with cm:
            st.image(jarvis_logo, use_container_width=True)

    st.markdown(
        '<div class="notranslate" translate="no" style="text-align:center;padding:10px 0 28px 0;">'
        '<h1 style="margin:0;font-size:34px;letter-spacing:-0.5px;">자비스</h1>'
        '<p style="font-size:15px;color:#8e8e93;margin-top:6px;">JARVIS AI 통화</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    # 가로가 길고 세로가 짧은 원(알약) 배경 바 + 왼쪽 빨강 수화기 / 오른쪽 초록 수화기
    st.markdown('<div class="iphone-pill-box"></div>', unsafe_allow_html=True)
    _, pill_wrap, _ = st.columns([0.2, 3, 0.2])
    with pill_wrap:
        c_red, c_gap, c_green = st.columns([1, 1.3, 1])
        with c_red:
            st.markdown('<div class="red-phone-btn">', unsafe_allow_html=True)
            if st.button("📞", key="btn_decline"):
                st.toast("통화를 거절했습니다.")
            st.markdown('</div>', unsafe_allow_html=True)
        with c_green:
            st.markdown('<div class="green-phone-btn">', unsafe_allow_html=True)
            if st.button("📞", key="btn_accept"):
                st.session_state.started = True
                st.session_state.call_start_ts = int(datetime.now().timestamp() * 1000)
                st.session_state.latest_b64_audio = make_audio(welcome_msg, voice_id)
                st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

# ==========================================
# [화면 2] 실시간 타이머 + 빨간 수화기 끊기 통화 화면
# ==========================================
else:
    if not st.session_state.call_start_ts:
        st.session_state.call_start_ts = int(datetime.now().timestamp() * 1000)

    start_ms = st.session_state.call_start_ts

    # 1초마다 실시간으로 흐르는 통화 시간 타이머
    components.html(
        f"""
        <div style="
            background: linear-gradient(145deg, #16181f, #222631);
            border: 1px solid rgba(255,255,255,0.1);
            border-radius: 26px;
            padding: 18px 16px;
            text-align: center;
            font-family: -apple-system, BlinkMacSystemFont, sans-serif;
            box-shadow: 0 8px 24px rgba(0,0,0,0.35);
        ">
            <div style="font-size: 24px; font-weight: 700; color: #ffffff; margin-bottom: 4px;">자비스</div>
            <div id="live-timer" style="
                font-size: 28px;
                font-weight: 600;
                color: #34c759;
                letter-spacing: 1.5px;
                font-variant-numeric: tabular-nums;
            ">00:00</div>
        </div>
        <script>
            const startTs = {start_ms};
            function updateCallTimer() {{
                const diff = Math.max(0, Math.floor((Date.now() - startTs) / 1000));
                const mins = String(Math.floor(diff / 60)).padStart(2, '0');
                const secs = String(diff % 60).padStart(2, '0');
                const el = document.getElementById('live-timer');
                if (el) el.textContent = mins + ':' + secs;
            }}
            updateCallTimer();
            setInterval(updateCallTimer, 1000);
        </script>
        """,
        height=115,
    )

    # 통화 중 빨간색 동그란 수화기(끊기) 버튼 + 제어권 스위치
    _, hang_col, _ = st.columns([1.3, 1, 1.3])
    with hang_col:
        st.markdown('<div class="red-phone-btn">', unsafe_allow_html=True)
        if st.button("📞", key="btn_hangup"):
            st.session_state.started = False
            st.session_state.call_start_ts = None
            st.session_state.latest_b64_audio = None
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

    st.session_state.phone_control = st.toggle(
        "📱 폰 제어권 허용 (켜면 자비스가 앱·검색·전화 실행)",
        value=st.session_state.phone_control,
    )

    with st.sidebar:
        st.header("자비스 통화 설정")
        st.caption("목소리: 중저음 남자 성우 (현수)")
        st.caption("제어권 상태: " + ("허용됨 (ON)" if st.session_state.phone_control else "차단됨 (OFF)"))
        st.caption("내 프로필 기억: " + ("연결 완료!" if my_profile else "비어 있음"))
        st.divider()
        txt_log = "\n\n".join(
            f"[{'자비스' if m['role']=='assistant' else '성현님'}]\n{m['content']}"
            for m in st.session_state.messages
        )
        st.download_button(
            "통화 기록 저장 (.txt)",
            data=txt_log.encode("utf-8"),
            file_name=f"jarvis_call_{datetime.now().strftime('%Y%m%d_%H%M')}.txt",
            mime="text/plain",
            use_container_width=True,
        )
        if st.button("대화 내용 비우기", use_container_width=True):
            st.session_state.messages = [{"role": "assistant", "content": welcome_msg}]
            st.session_state.pending_action = None
            st.session_state.latest_b64_audio = None
            st.rerun()

    if st.session_state.pending_action and st.session_state.phone_control:
        act_title, act_url = st.session_state.pending_action
        st.markdown(f'<div class="action-card">📲 <b>자비스 폰 제어 실행 준비:</b> {act_title}</div>', unsafe_allow_html=True)
        st.link_button(f"🚀 지금 바로 [{act_title}] 실행하기", act_url, use_container_width=True)
        components.html(f"<script>window.open('{act_url}', '_blank');</script>", height=0)

    client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=st.secrets["GROQ_API_KEY"])

    for m in st.session_state.messages:
        av = (jarvis_logo or "🤖") if m["role"] == "assistant" else "🧑"
        with st.chat_message(m["role"], avatar=av):
            st.write(m["content"])

    audio_val = st.audio_input("🎙️ 마이크 버튼을 누르고 통화하듯 말해봐!")

    with st.form("txt_form", clear_on_submit=True):
        c1, c2 = st.columns([4, 1])
        typed = c1.text_input("메시지", placeholder="자비스에게 말하거나 폰 명령 내리기 (예: 유튜브 열어줘)", label_visibility="collapsed")
        sent = c2.form_submit_button("전송", use_container_width=True)

    user_text = None
    if sent and typed.strip():
        user_text = typed.strip()
    elif audio_val is not None and audio_val.file_id != st.session_state.last_audio_id:
        st.session_state.last_audio_id = audio_val.file_id
        with st.spinner("음성 듣는 중..."):
            user_text = recognize_korean(audio_val)
        if not user_text:
            st.warning("목소리가 잘 안 들렸어! 가까이서 다시 말해줘!")

    if user_text:
        st.session_state.messages.append({"role": "user", "content": user_text})
        with st.chat_message("user", avatar="🧑"):
            st.write(user_text)

        with st.chat_message("assistant", avatar=jarvis_logo or "🤖"):
            with st.spinner("자비스가 생각하고 조작하는 중..."):
                try:
                    live = [m.id for m in client.models.list().data]
                    skip = ["whisper", "guard", "tts", "orpheus", "playai", "canopylabs", "embed", "scout", "8b", "instant", "gemma", "distil", "compound"]
                    pref = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "qwen/qwen3-32b", "meta-llama/llama-4-maverick-17b-128e-instruct"]
                    models = [m for m in pref if m in live] + [m for m in live if m not in pref and not any(k in m.lower() for k in skip)]

                    control_rule = (
                        "현재 성현님이 너에게 스마트폰 제어권을 허용했어! "
                        "만약 성현님이 유튜브, 네이버 검색, 지도/길찾기, 전화 걸기, 문자 보내기, 음악 재생, 날씨, 뉴스 실행을 요청하면, "
                        "대답 맨 마지막 줄에 반드시 [ACTION:종류|검색어또는번호] 형식을 정확히 한 줄 붙여줘. "
                        "종류는 youtube, naver, map, call, sms, music, weather, news 중 하나만 써야 해. "
                        "단순 대화일 때는 [ACTION:...] 태그를 절대 붙이지 마."
                        if st.session_state.phone_control
                        else "현재 성현님이 스마트폰 제어권을 잠금(OFF) 상태로 두었어. 만약 폰 조작을 시키면 '지금 제어권 버튼이 꺼져 있어서 내가 폰을 건드릴 수 없어! 위에서 제어권 허용 버튼을 켜줘!'라고 안내해."
                    )

                    sys_prompt = (
                        "너는 지금 성현님과 실시간 전화 통화 중인 단짝 AI 비서 '자비스'야. "
                        "규칙1(전화 통화 말투): 실제 친구랑 전화 통화하듯이
