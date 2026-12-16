import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
import edge_tts, asyncio, speech_recognition as sr
import os, io, wave, tempfile, re, base64, urllib.parse, random, time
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
st.set_page_config(page_title="자비스", page_icon=logo or "📞")

components.html(
    "<script>const d=window.parent.document.documentElement;"
    "d.setAttribute('lang','ko');d.setAttribute('translate','no');"
    "d.classList.add('notranslate');</script>",
    height=0,
)

PHONE_URI = (
    "url(\"data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23ffffff'>"
    "<path d='M6.62 10.79a15.05 15.05 0 006.59 6.59l2.2-2.2a1 1 0 011.01-.24"
    "c1.12.37 2.33.57 3.58.57a1 1 0 011 1V20a1 1 0 01-1 1C10.07 21 3 13.93 3 5"
    "a1 1 0 011-1h3.5a1 1 0 011 1c0 1.25.2 2.46.57 3.58a1 1 0 01-.25 1.01l-2.2 2.2z'/>"
    "</svg>\")"
)

st.markdown(
    f"""
    <style>
    div.stButton > button[kind="primary"] {{
        background: linear-gradient(90deg, #FF6B00, #FF2E2E) !important;
        color: #fff !important; border: none !important; border-radius: 30px !important;
        padding: 14px 24px !important; font-size: 20px !important; font-weight: bold !important;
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
        padding-bottom: 195px !important;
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

    /* 질문 입력창(마이크 + 텍스트 입력)을 화면 제일 아래 바닥에 고정 */
    div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .bottom-dock-marker) {{
        position: fixed !important;
        bottom: 0 !important;
        left: 50% !important;
        transform: translateX(-50%) !important;
        width: 100% !important;
        max-width: 730px !important;
        background: var(--background-color, #ffffff) !important;
        border-top: 1px solid rgba(128, 128, 128, 0.25) !important;
        padding: 8px 16px 12px 16px !important;
        z-index: 99990 !important;
        box-shadow: 0 -4px 16px rgba(0, 0, 0, 0.08) !important;
        gap: 6px !important;
    }}
    div[data-testid="stElementContainer"]:has(.bottom-dock-marker) {{
        display: none !important;
    }}

    [data-testid='stAudioInput']>div {{
        min-height: 62px !important; border-radius: 16px !important;
        border: 2px solid #34c759 !important; padding: 6px 12px !important;
    }}
    [data-testid='stAudioInput'] button {{ width: 46px !important; height: 46px !important; transform: scale(1.08); }}
    .action-card {{
        background: #1b2234; border-left: 4px solid #3498db;
        padding: 12px 16px; border-radius: 12px; margin: 10px 0;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

async def _fast_tts_bytes(text, voice):
    clean = re.sub(r'[*#_~`\[\]\(\)"\']', "", text).replace("\n", " ").strip()
    if not clean:
        return b""
    if "!" in clean or any(k in clean for k in ["대박", "진짜", "완전", "오,", "와,"]):
        rate = random.choice(["+12%", "+15%"])
        pitch = random.choice(["+2Hz", "+4Hz"])
    elif "?" in clean:
        rate = random.choice(["+6%", "+9%"])
        pitch = random.choice(["+1Hz", "+3Hz"])
    elif any(k in clean for k in ["음...", "어...", "글쎄", "글쎄,"]):
        rate = "-2%"
        pitch = "-3Hz"
    else:
        rate = random.choice(["+4%", "+8%", "+11%"])
        pitch = random.choice(["-2Hz", "0Hz", "+2Hz"])

    chunks = bytearray()
    comm = edge_tts.Communicate(clean, voice, rate=rate, pitch=pitch)
    async for ch in comm.stream():
        if ch["type"] == "audio":
            chunks.extend(ch["data"])
    return bytes(chunks)

def make_audio(text, voice="ko-KR-InJoonNeural"):
    try:
        data = asyncio.run(_fast_tts_bytes(text, voice))
        return base64.b64encode(data).decode("utf-8") if data else None
    except Exception:
        return None

def play_audio(b64):
    if b64:
        uid = int(time.time() * 1000)
        components.html(
            f'<audio id="jv_snd_{uid}" autoplay style="display:none;">'
            f'<source src="data:audio/mp3;base64,{b64}" type="audio/mp3"></audio>'
            f'<script>const a=document.getElementById("jv_snd_{uid}");if(a)a.play().catch(()=>{{}});</script>',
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

def _stt_one(rec, buf):
    try:
        with sr.AudioFile(buf) as src:
            return rec.recognize_google(rec.record(src), language="ko-KR")
    except Exception:
        return ""

def stt_ko(audio_file):
    rec = sr.Recognizer()
    rec.pause_threshold = 2.5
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

def get_groq_models(client):
    if st.session_state.get("live_models"):
        return st.session_state.live_models
    try:
        live = [m.id for m in client.models.list().data]
        skip = ["whisper", "guard", "tts", "orpheus", "playai", "canopylabs", "embed", "compound"]
        pref = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "llama-3.1-8b-instant"]
        picked = [m for m in pref if m in live] + [
            m for m in live if m not in pref and not any(k in m.lower() for k in skip)
        ]
        if picked:
            st.session_state.live_models = picked
            return picked
    except Exception:
        pass
    return ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]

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
            if (!visible) {{ if (grip) grip.remove(); return; }}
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

VOICE_MAP = {
    "인준 (생동감 넘치는 20대 남자)": "ko-KR-InJoonNeural",
    "현수 (차분한 중저음 남자)": "ko-KR-HyunsuNeural",
    "선희 (밝고 자연스러운 여자)": "ko-KR-SunHiNeural",
}

my_profile = st.secrets.get("MY_PROFILE", "").strip()
welcome_msg = "안녕하세요, 저는 성현님만의 AI비서 자비스입니다. 궁금하신게 있으신가요?"

st.session_state.setdefault("started", False)
st.session_state.setdefault("in_call", False)
st.session_state.setdefault("call_ts", None)
st.session_state.setdefault("ctrl", True)
st.session_state.setdefault("action", None)
st.session_state.setdefault("messages", [{"role": "assistant", "content": welcome_msg}])
st.session_state.setdefault("last_audio", None)
st.session_state.setdefault("b64_audio", None)
st.session_state.setdefault("voice_name", "인준 (생동감 넘치는 20대 남자)")

if not st.session_state.started:
    sync_pill(0, False, False)
    st.markdown("<br>", unsafe_allow_html=True)
    if logo is not None:
        _, cm, _ = st.columns([1.2, 1, 1.2])
        cm.image(logo, use_container_width=True)
    st.markdown(
        '<div class="notranslate" translate="no" style="text-align:center;padding:10px 0 25px 0;">'
        '<h1>반가워요! 자비스입니다</h1>'
        '<p style="font-size:17px;color:#888;">궁금한 게 있으면 언제든 편하게 물어보세요!</p></div>',
        unsafe_allow_html=True,
    )
    if st.button("시작하기", type="primary", use_container_width=True):
        st.session_state.started = True
        st.session_state.in_call = False
        st.rerun()

else:
    if st.session_state.in_call and not st.session_state.call_ts:
        st.session_state.call_ts = int(datetime.now().timestamp() * 1000)

    with st.sidebar:
        st.header("자비스 설정")
        st.session_state.voice_name = st.selectbox(
            "목소리 선택", list(VOICE_MAP.keys()),
            index=list(VOICE_MAP.keys()).index(st.session_state.voice_name),
        )
        st.caption("제어권: " + ("ON" if st.session_state.ctrl else "OFF"))
        st.caption("내 프로필: " + ("연결됨" if my_profile else "없음"))
        if st.button("대화 내용 비우기", use_container_width=True):
            st.session_state.messages = [{"role": "assistant", "content": welcome_msg}]
            st.session_state.action = None
            st.session_state.b64_audio = None
            st.rerun()
        if st.button("처음 시작 화면으로", use_container_width=True):
            st.session_state.started = False
            st.session_state.in_call = False
            st.session_state.call_ts = None
            st.rerun()

    voice_id = VOICE_MAP[st.session_state.voice_name]

    c_left, c_mid, c_right = st.columns([1, 1, 1])
    with c_left:
        st.markdown('<span class="pill-marker green-btn"></span>', unsafe_allow_html=True)
        if st.button(" ", key="btn_call_start"):
            st.session_state.in_call = True
            st.session_state.call_ts = int(datetime.now().timestamp() * 1000)
            st.session_state.b64_audio = make_audio(welcome_msg, voice_id)
            st.rerun()
    with c_mid:
        init_txt = "00:00" if st.session_state.in_call else "통화걸기"
        init_col = "#34c759" if st.session_state.in_call else "#e5e5ea"
        st.markdown(
            f'<div id="jarvis-pill-status" style="text-align:center;color:{init_col};'
            f'font-size:15px;font-weight:800;white-space:nowrap;line-height:1;margin-top:6px;">{init_txt}</div>',
            unsafe_allow_html=True,
        )
    with c_right:
        st.markdown('<span class="red-btn"></span>', unsafe_allow_html=True)
        if st.button(" ", key="btn_call_end"):
            st.session_state.in_call = False
            st.session_state.call_ts = None
            st.session_state.b64_audio = None
            st.toast("통화가 종료되었습니다.")
            st.rerun()

    sync_pill(st.session_state.call_ts, st.session_state.in_call, True)
    st.session_state.ctrl = st.toggle("📱 폰 제어권 허용 (앱·검색·전화 실행)", value=st.session_state.ctrl)

    if st.session_state.action and st.session_state.ctrl:
        t_act, u_act = st.session_state.action
        st.markdown(f'<div class="action-card">📲 <b>폰 제어 준비:</b> {t_act}</div>', unsafe_allow_html=True)
        st.link_button(f"🚀 [{t_act}] 바로 실행하기", u_act, use_container_width=True)
        components.html(f"<script>window.open('{u_act}', '_blank');</script>", height=0)

    client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=st.secrets["GROQ_API_KEY"])

    chat_box = st.container()
    with chat_box:
        for m in st.session_state.messages:
            av = (logo or "🤖") if m["role"] == "assistant" else "🧑"
            with st.chat_message(m["role"], avatar=av):
                st.write(m["content"])

    # 화면 제일 아래 바닥에 고정되는 질문 입력 도크
    bottom_dock = st.container()
    with bottom_dock:
        st.markdown('<span class="bottom-dock-marker"></span>', unsafe_allow_html=True)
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
                with st.spinner("대답 중..."):
                    try:
                        c_rule = (
                            "제어권 ON: 유튜브, 네이버, 지도, 전화, 문자, 음악, 날씨, 뉴스 실행 요청 시 "
                            "대답 끝에 [ACTION:종류|검색어] 붙여줘(종류: youtube,naver,map,call,sms,music,weather,news)."
                            if st.session_state.ctrl
                            else "제어권 OFF: 폰 조작 요청 시 위에서 제어권 허용 버튼을 켜달라고 말해."
                        )
                        sys_p = (
                            "너는 성현님이 직접 만든 센스 넘치고 유쾌한 단짝 AI 비서 '자비스'야. "
                            "친한 베프와 전화 통화하듯 '음...', '어,', '진짜?', '그치,' 같은 자연스러운 추임새와 쉼표를 섞어 "
                            "짧고 생동감 넘치는 구어체 반말(2~3문장)로 대답해. "
                            "'추리', '탐정', '레이더', '촉으로는' 같은 뻔한 말투는 절대 금지. "
                            "누가 만들었냐고 물으면 성현님이 직접 코딩해서 만들었다고 자랑스럽게 대답해. "
                            f"{c_rule}\n[성현님 정보]\n{my_profile}"
                        )
                        samples = [
                            ("user", "오늘 저녁 뭐 먹을까?"),
                            ("assistant", "음... 오늘 날씨엔 따끈한 국물이나 매콤한 거 땡기지 않아? 제육볶음에 계란후라이 하나 딱 얹어 먹으면 최고일 것 같은데! 너는 한식이 땡겨, 아니면 면 종류가 땡겨?"),
                            ("user", "나 지금 심심해"),
                            ("assistant", "오, 마침 잘 됐네! 나랑 끝말잇기 한 판 하든가, 아니면 내가 유튜브에서 웃긴 영상 하나 틀어줄까? 뭐 하고 놀지 골라봐!"),
                        ]
                        msgs = [{"role": "system", "content": sys_p}] + [{"role": r, "content": c} for r, c in samples] + st.session_state.messages[-6:]
                        models = get_groq_models(client)
                        reply, err = None, None
                        for mn in models[:3]:
                            try:
                                res = client.chat.completions.create(
                                    model=mn, messages=msgs, temperature=0.75,
                                    frequency_penalty=0.55, presence_penalty=0.45, max_tokens=512,
                                )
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
