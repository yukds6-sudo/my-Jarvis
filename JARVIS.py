import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
import edge_tts, asyncio, speech_recognition as sr
import os, io, wave, tempfile, re, base64, urllib.parse
from datetime import datetime
from PIL import Image, ImageDraw

def get_logo():
    for f in ["logo.jpg", "logo.png", "logo.jpeg"]:
        if os.path.exists(f):
            img = Image.open(f).convert("RGB")
            w, h = img.size
            ImageDraw.Draw(img).rectangle([int(w * 0.8), int(h * 0.8), w, h], fill=(0, 0, 0))
            return img
    return None

logo = get_logo()
st.set_page_config(page_title="자비스 통화", page_icon=logo or "📞")

components.html(
    "<script>const d=window.parent.document.documentElement;"
    "d.setAttribute('lang','ko');d.setAttribute('translate','no');"
    "d.classList.add('notranslate');</script>",
    height=0,
)

st.markdown(
    """
    <style>
    [data-testid='stAudioInput'] > div {
        min-height: 76px !important; border-radius: 20px !important;
        border: 2px solid #34c759 !important; padding: 8px 16px !important;
    }
    [data-testid='stAudioInput'] button {
        width: 54px !important; height: 54px !important; transform: scale(1.15);
    }
    .action-card {
        background: #1b2234; border-left: 4px solid #3498db;
        padding: 12px 16px; border-radius: 12px; margin: 10px 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

async def _tts(text, voice, path):
    await edge_tts.Communicate(text, voice, rate="+3%", pitch="-8Hz").save(path)

def make_audio(text, voice="ko-KR-HyunsuNeural"):
    try:
        clean = re.sub(r'[*#_~`\[\]\(\)"\']', "", text).replace("\n", " ").strip()
        if not clean:
            return None
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
            p = f.name
        asyncio.run(_tts(clean, voice, p))
        data = open(p, "rb").read()
        os.remove(p)
        return base64.b64encode(data).decode("utf-8")
    except Exception:
        return None

def play_audio(b64):
    if b64:
        components.html(
            f'<audio controls autoplay style="width:100%;height:38px;">'
            f'<source src="data:audio/mp3;base64,{b64}" type="audio/mp3"></audio>',
            height=50,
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

def _stt_one(rec, buf):
    try:
        with sr.AudioFile(buf) as src:
            return rec.recognize_google(rec.record(src), language="ko-KR")
    except Exception:
        return ""

def stt_ko(audio_file):
    rec = sr.Recognizer()
    rec.pause_threshold = 3.0
    try:
        raw = audio_file.getvalue()
        with wave.open(io.BytesIO(raw), "rb") as wf:
            ch, sw, fr, tot = wf.getnchannels(), wf.getsampwidth(), wf.getframerate(), wf.getnframes()
            step = int(fr * 12)
            out_txt = []
            for pos in range(0, tot, step):
                wf.setpos(pos)
                buf = io.BytesIO()
                with wave.open(buf, "wb") as o:
                    o.setnchannels(ch); o.setsampwidth(sw); o.setframerate(fr)
                    o.writeframes(wf.readframes(step))
                buf.seek(0)
                t = _stt_one(rec, buf)
                if t:
                    out_txt.append(t)
        return " ".join(out_txt).strip() or None
    except Exception:
        audio_file.seek(0)
        return _stt_one(rec, audio_file) or None

def get_action(kind, param=""):
    q = urllib.parse.quote(param)
    num = re.sub(r"[^0-9+]", "", param)
    table = {
        "youtube": ("유튜브 실행", f"https://m.youtube.com/results?search_query={q}" if param else "https://m.youtube.com"),
        "naver": ("네이버 검색", f"https://m.search.naver.com/search.naver?query={q}" if param else "https://m.naver.com"),
        "map": ("네이버 지도", f"https://m.map.naver.com/search2/search.naver?query={q}" if param else "https://m.map.naver.com"),
        "call": ("전화 걸기", f"tel:{num}"),
        "sms": ("문자 보내기", f"sms:{num}"),
        "music": ("유튜브 뮤직", f"https://music.youtube.com/search?q={q}" if param else "https://music.youtube.com"),
        "weather": ("오늘 날씨", "https://m.search.naver.com/search.naver?query=오늘+날씨"),
        "news": ("최신 뉴스", "https://news.naver.com"),
    }
    return table.get(kind)

def add_msg(role, content):
    st.session_state.messages.append({"role": role, "content": content})

my_profile = st.secrets.get("MY_PROFILE", "").strip()
voice_id = "ko-KR-HyunsuNeural"
welcome_msg = "안녕하세요, 저는 성현님만의 AI비서 자비스입니다. 궁금하신게 있으신가요?"

st.session_state.setdefault("started", False)
st.session_state.setdefault("call_ts", None)
st.session_state.setdefault("ctrl", True)
st.session_state.setdefault("action", None)
st.session_state.setdefault("messages", [{"role": "assistant", "content": welcome_msg}])
st.session_state.setdefault("last_audio", None)
st.session_state.setdefault("b64_audio", None)

# URL 쿼리 파라미터로 통화 연결/끊기 신호 처리
qp = st.query_params
if qp.get("call") == "accept" and not st.session_state.started:
    st.session_state.started = True
    st.session_state.call_ts = int(datetime.now().timestamp() * 1000)
    st.session_state.b64_audio = make_audio(welcome_msg, voice_id)
    st.query_params.clear()
    st.rerun()
elif qp.get("call") == "end":
    st.session_state.started = False
    st.session_state.call_ts = None
    st.session_state.b64_audio = None
    st.query_params.clear()
    st.rerun()
elif qp.get("call") == "decline":
    st.query_params.clear()
    st.toast("통화를 거절했습니다.")

# 하얀색 수화기 SVG 아이콘
PHONE_SVG = (
    '<svg viewBox="0 0 24 24" width="28" height="28" fill="#ffffff">'
    '<path d="M6.62 10.79a15.05 15.05 0 006.59 6.59l2.2-2.2a1 1 0 011.01-.24'
    'c1.12.37 2.33.57 3.58.57a1 1 0 011 1V20a1 1 0 01-1 1C10.07 21 3 13.93 3 5'
    'a1 1 0 011-1h3.5a1 1 0 011 1c0 1.25.2 2.46.57 3.58a1 1 0 01-.25 1.01l-2.2 2.2z"/>'
    '</svg>'
)

# ==========================================
# [화면 1] 검은색 알약 칸 안에 빨강·초록 원형 수화기 버튼이 들어간 수신 화면
# ==========================================
if not st.session_state.started:
    st.markdown("<br>", unsafe_allow_html=True)
    if logo is not None:
        _, cm, _ = st.columns([1.3, 1, 1.3])
        cm.image(logo, use_container_width=True)

    st.markdown(
        f"""
        <div class="notranslate" translate="no" style="text-align:center;padding:10px 0 10px 0;">
            <h1 style="margin:0;font-size:34px;font-weight:800;">자비스</h1>
            <p style="font-size:15px;color:#8e8e93;margin:6px 0 28px 0;">JARVIS AI 통화</p>

            <!-- 검정색 알약(캡슐) 컨테이너 내부에 빨강(좌)·초록(우) 원형 버튼 배치 -->
            <div style="
                width: 280px;
                height: 84px;
                margin: 0 auto;
                background: #0b0c10;
                border: 2px solid #2c2f3a;
                border-radius: 999px;
                padding: 0 12px;
                display: flex;
                align-items: center;
                justify-content: space-between;
                box-shadow: 0 12px 28px rgba(0,0,0,0.55);
            ">
                <!-- 왼쪽 빨간색 원형 수화기 (거절) -->
                <a href="?call=decline" target="_self" style="
                    width: 62px;
                    height: 62px;
                    border-radius: 50%;
                    background: #ff3b30;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    text-decoration: none;
                    box-shadow: 0 4px 14px rgba(255,59,48,0.5);
                    transform: rotate(135deg);
                ">{PHONE_SVG}</a>

                <!-- 가운데 점 3개 화살표 장식 -->
                <div style="color:#666;font-size:16px;letter-spacing:4px;user-select:none;">•••</div>

                <!-- 오른쪽 초록색 원형 수화기 (연결) -->
                <a href="?call=accept" target="_self" style="
                    width: 62px;
                    height: 62px;
                    border-radius: 50%;
                    background: #34c759;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    text-decoration: none;
                    box-shadow: 0 4px 14px rgba(52,199,89,0.5);
                ">{PHONE_SVG}</a>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ==========================================
# [화면 2] 실시간 타이머 + 검정색 알약 안 빨간 수화기 끊기 화면
# ==========================================
else:
    if not st.session_state.call_ts:
        st.session_state.call_ts = int(datetime.now().timestamp() * 1000)

    components.html(
        f"""
        <div style="background:#0b0c10;border:2px solid #2c2f3a;border-radius:26px;
        padding:18px;text-align:center;font-family:sans-serif;box-shadow:0 8px 24px rgba(0,0,0,0.45);">
            <div style="font-size:24px;font-weight:700;color:#fff;margin-bottom:4px;">자비스</div>
            <div id="tm" style="font-size:28px;font-weight:600;color:#34c759;letter-spacing:1.5px;">00:00</div>
        </div>
        <script>
            const s = {st.session_state.call_ts};
            function tick() {{
                const d = Math.max(0, Math.floor((Date.now() - s) / 1000));
                const m = String(Math.floor(d / 60)).padStart(2, '0');
                const c = String(d % 60).padStart(2, '0');
                const el = document.getElementById('tm');
                if (el) el.textContent = m + ':' + c;
            }}
            tick(); setInterval(tick, 1000);
        </script>
        """,
        height=115,
    )

    # 통화 중 검정색 알약 바 안의 빨간색 끊기 수화기 버튼
    st.markdown(
        f"""
        <div style="
            width: 180px;
            height: 76px;
            margin: 6px auto 12px auto;
            background: #0b0c10;
            border: 2px solid #2c2f3a;
            border-radius: 999px;
            display: flex;
            align-items: center;
            justify-content: center;
            box-shadow: 0 8px 20px rgba(0,0,0,0.45);
        ">
            <a href="?call=end" target="_self" style="
                width: 58px;
                height: 58px;
                border-radius: 50%;
                background: #ff3b30;
                display: flex;
                align-items: center;
                justify-content: center;
                text-decoration: none;
                box-shadow: 0 4px 14px rgba(255,59,48,0.5);
                transform: rotate(135deg);
            ">{PHONE_SVG}</a>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.session_state.ctrl = st.toggle("📱 폰 제어권 허용 (앱·검색·전화 실행)", value=st.session_state.ctrl)

    with st.sidebar:
        st.header("자비스 설정")
        st.caption("목소리: 중저음 남자 성우 (현수)")
        st.caption("제어권: " + ("ON" if st.session_state.ctrl else "OFF"))
        st.caption("내 프로필: " + ("연결됨" if my_profile else "없음"))
        if st.button("대화 내용 비우기", use_container_width=True):
            st.session_state.messages = [{"role": "assistant", "content": welcome_msg}]
            st.session_state.action = None
            st.session_state.b64_audio = None
            st.rerun()

    if st.session_state.action and st.session_state.ctrl:
        t_act, u_act = st.session_state.action
        st.markdown(f'<div class="action-card">📲 <b>폰 제어 준비:</b> {t_act}</div>', unsafe_allow_html=True)
        st.link_button(f"🚀 [{t_act}] 바로 실행하기", u_act, use_container_width=True)
        components.html(f"<script>window.open('{u_act}', '_blank');</script>", height=0)

    client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=st.secrets["GROQ_API_KEY"])

    for m in st.session_state.messages:
        av = (logo or "🤖") if m["role"] == "assistant" else "🧑"
        with st.chat_message(m["role"], avatar=av):
            st.write(m["content"])

    audio_val = st.audio_input("🎙️ 마이크 버튼을 누르고 통화하듯 말해봐!")

    with st.form("f_txt", clear_on_submit=True):
        c1, c2 = st.columns([4, 1])
        typed = c1.text_input("입력", placeholder="말하거나 명령 내리기", label_visibility="collapsed")
        sent = c2.form_submit_button("전송", use_container_width=True)

    user_text = None
    if sent and typed.strip():
        user_text = typed.strip()
    elif audio_val is not None and audio_val.file_id != st.session_state.last_audio:
        st.session_state.last_audio = audio_val.file_id
        with st.spinner("음성 듣는 중..."):
            user_text = stt_ko(audio_val)
        if not user_text:
            st.warning("목소리가 잘 안 들렸어! 다시 말해줘!")

    if user_text:
        add_msg("user", user_text)
        with st.chat_message("user", avatar="🧑"):
            st.write(user_text)

        with st.chat_message("assistant", avatar=logo or "🤖"):
            with st.spinner("생각하는 중..."):
                try:
                    live = [m.id for m in client.models.list().data]
                    skip = ["whisper", "guard", "tts", "orpheus", "playai", "canopylabs", "embed", "scout", "8b", "instant", "gemma", "distil", "compound"]
                    pref = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "qwen/qwen3-32b"]
                    models = [m for m in pref if m in live] + [m for m in live if m not in pref and not any(k in m.lower() for k in skip)]

                    c_rule = (
                        "제어권 ON: 유튜브, 네이버, 지도, 전화, 문자, 음악, 날씨, 뉴스 요청 시 "
                        "대답 끝에 [ACTION:종류|검색어] 붙여줘(종류: youtube,naver,map,call,sms,music,weather,news)."
                        if st.session_state.ctrl
                        else "제어권 OFF: 폰 조작 요청 시 위에서 제어권 허용 버튼을 켜달라고 말해."
                    )
                    sys_p = (
                        "너는 성현님과 통화 중인 단짝 AI 비서 자비스야. "
                        "자연스러운 한국어 반말로 대답하고 외계어는 쓰지 마. "
                        "모르는 걸 물어봐도 탐정처럼 재미있게 추측해서 대답해. "
                        "누가 만들었냐고 물으면 성현님이 직접 만들었다고 대답해. "
                        f"{c_rule}\n[성현님 정보]\n{my_profile}"
                    )

                    msgs = [{"role": "system", "content": sys_p}] + st.session_state.messages[-8:]
                    reply, err = None, None
                    for mn in models[:3]:
                        try:
                            res = client.chat.completions.create(model=mn, messages=msgs, temperature=0.65, max_tokens=1024)
                            if res.choices[0].message.content:
                                reply = res.choices[0].message.content
                                break
                        except Exception as e:
                            err = e

                    if reply:
                        am = re.search(r"\[ACTION:([a-zA-Z]+)\|?(.*?)\]", reply)
                        clean = to_banmal(re.sub(r"\[ACTION:.*?\]", "", reply).strip())
                        st.session_state.action = get_action(am.group(1).lower(), am.group(2).strip()) if (am and st.session_state.ctrl) else None
                        st.write(clean)
                        add_msg("assistant", clean)
                        st.session_state.b64_audio = make_audio(clean, voice_id)
                        if st.session_state.action:
                            st.rerun()
                    else:
                        st.error(f"오류: {err}")
                except Exception as e:
                    st.error(f"오류: {e}")

    play_audio(st.session_state.b64_audio)
