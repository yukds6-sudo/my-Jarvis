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

# 진짜 전화 통화 스타일 원형(동그라미) 버튼 & 통화 화면 CSS
st.markdown(
    """
    <style>
    /* 초록색 동그란 통화 연결 버튼 (primary) */
    div.stButton > button[kind="primary"] {
        width: 84px !important;
        height: 84px !important;
        border-radius: 50% !important;
        background: radial-gradient(circle at 30% 30%, #2ecc71, #1e8449) !important;
        color: white !important;
        border: none !important;
        font-size: 34px !important;
        padding: 0 !important;
        margin: 0 auto !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        box-shadow: 0 0 25px rgba(46, 204, 113, 0.55) !important;
        transition: transform 0.15s ease !important;
    }
    div.stButton > button[kind="primary"]:hover {
        transform: scale(1.08) !important;
    }

    /* 빨간색 동그란 통화 끊기 버튼 (secondary 중 첫 번째 메인 버튼) */
    .end-call-wrap div.stButton > button {
        width: 72px !important;
        height: 72px !important;
        border-radius: 50% !important;
        background: radial-gradient(circle at 30% 30%, #ff4b4b, #c0392b) !important;
        color: white !important;
        border: none !important;
        font-size: 28px !important;
        padding: 0 !important;
        margin: 0 auto !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        box-shadow: 0 0 20px rgba(255, 75, 75, 0.5) !important;
    }
    .end-call-wrap div.stButton > button:hover {
        transform: scale(1.08) !important;
    }

    [data-testid='stAudioInput']{padding:8px 0}
    [data-testid='stAudioInput']>div{
        min-height:76px!important;
        border-radius:20px!important;
        border:2px solid #2ecc71!important;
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
# [화면 1] 진짜 전화 수신 화면 (동그란 초록 통화 버튼)
# ==========================================
if not st.session_state.started:
    st.markdown("<br>", unsafe_allow_html=True)
    if jarvis_logo is not None:
        _, cm, _ = st.columns([1.3, 1, 1.3])
        with cm:
            st.image(jarvis_logo, use_container_width=True)

    st.markdown(
        '<div class="notranslate" translate="no" style="text-align:center;padding:12px 0 30px 0;">'
        '<p style="color:#2ecc71;font-size:15px;font-weight:bold;letter-spacing:1px;margin-bottom:6px;">INCOMING AI CALL</p>'
        '<h1 style="margin:0;font-size:34px;">자비스 (JARVIS)</h1>'
        '<p style="font-size:15px;color:#999;margin-top:8px;">성현님 전용 AI 비서 · 음성 통화 요청</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    _, bm, _ = st.columns([1, 1, 1])
    with bm:
        if st.button("📞", type="primary", key="btn_connect_call"):
            st.session_state.started = True
            st.session_state.call_start_ts = int(datetime.now().timestamp() * 1000)
            st.session_state.latest_b64_audio = make_audio(welcome_msg, voice_id)
            st.rerun()

    st.markdown(
        '<p style="text-align:center;color:#2ecc71;font-size:14px;font-weight:bold;margin-top:8px;">연결하기</p>',
        unsafe_allow_html=True,
    )

# ==========================================
# [화면 2] 실시간 타이머 + 동그란 빨간 끊기 버튼 통화 화면
# ==========================================
else:
    if not st.session_state.call_start_ts:
        st.session_state.call_start_ts = int(datetime.now().timestamp() * 1000)

    start_ms = st.session_state.call_start_ts

    # 1초마다 실시간으로 숫자가 올라가는 브라우저 내장 통화 타이머 위젯
    components.html(
        f"""
        <div style="
            background: linear-gradient(145deg, #12151e, #1e2433);
            border: 1px solid #2e374d;
            border-radius: 24px;
            padding: 18px 16px;
            text-align: center;
            font-family: -apple-system, BlinkMacSystemFont, sans-serif;
            box-shadow: 0 8px 24px rgba(0,0,0,0.35);
        ">
            <div style="
                display: inline-block;
                background: rgba(46, 204, 113, 0.18);
                color: #2ecc71;
                padding: 4px 14px;
                border-radius: 20px;
                font-size: 13px;
                font-weight: bold;
                margin-bottom: 6px;
            ">● 통화 중</div>
            <div style="font-size: 24px; font-weight: 800; color: #ffffff; margin: 2px 0;">JARVIS AI</div>
            <div id="live-timer" style="
                font-size: 30px;
                font-weight: 700;
                color: #2ecc71;
                letter-spacing: 2px;
                margin-top: 4px;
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
        height=155,
    )

    # 동그란 빨간 끊기 버튼 & 제어권 토글 스위치 배치
    c_left, c_mid, c_right = st.columns([1.2, 1, 1.2])
    with c_mid:
        st.markdown('<div class="end-call-wrap">', unsafe_allow_html=True)
        if st.button("📵", key="btn_hangup_call"):
            st.session_state.started = False
            st.session_state.call_start_ts = None
            st.session_state.latest_b64_audio = None
            st.rerun()
        st.markdown(
            '<p style="text-align:center;color:#ff4b4b;font-size:13px;font-weight:bold;margin-top:4px;">통화 끊기</p></div>',
            unsafe_allow_html=True,
        )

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
                        "규칙1(전화 통화 말투): 실제 친구랑 전화 통화하듯이 자연스럽고 생생한 한국어 구어체 반말로 대답해. 외계어나 이상한 단어는 절대 금지. "
                        "규칙2(추측과 상상): 모르는 걸 물어봐도 절대 모른다거나 할 수 없다고 하지 말고 탐정처럼 재미있게 추측해서 대답해. "
                        "규칙3(창조주 기억): 누가 만들었냐고 물으면 성현님이 직접 만들었다고 대답해. "
                        f"규칙4(폰 제어권): {control_rule}\n"
                        f"[성현님 정보]\n{my_profile}"
                    )

                    api_msgs = [{"role": "system", "content": sys_prompt}] + st.session_state.messages[-8:]

                    reply, err = None, None
                    for m_name in models[:4]:
                        try:
                            res = client.chat.completions.create(model=m_name, messages=api_msgs, temperature=0.65, max_tokens=1024)
                            raw = res.choices[0].message.content
                            if raw:
                                reply = raw
                                break
                        except Exception as e:
                            err = e

                    if reply:
                        action_match = re.search(r"\[ACTION:([a-zA-Z]+)\|?(.*?)\]", reply)
                        clean_reply = re.sub(r"\[ACTION:.*?\]", "", reply).strip()
                        clean_reply = force_banmal(clean_reply)

                        if action_match and st.session_state.phone_control:
                            act_type = action_match.group(1).lower().strip()
                            act_param = action_match.group(2).strip()
                            built = build_phone_action(act_type, act_param)
                            if built:
                                st.session_state.pending_action = built
                        else:
                            st.session_state.pending_action = None

                        st.write(clean_reply)
                        st.session_state.messages.append({"role": "assistant", "content": clean_reply})
                        st.session_state.latest_b64_audio = make_audio(clean_reply, voice_id)
                        if st.session_state.pending_action:
                            st.rerun()
                    else:
                        st.error(f"오류가 났어! ({err})")
                except Exception as e:
                    st.error(f"오류가 났어! ({e})")

    play_audio(st.session_state.latest_b64_audio)
