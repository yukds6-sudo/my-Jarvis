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
            ImageDraw.Draw(img).rectangle(
                [int(w * 0.8), int(h * 0.8), w, h], fill=(0, 0, 0)
            )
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

WHITE_PHONE_URI = (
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
        color: #ffffff !important;
        border: none !important;
        border-radius: 30px !important;
        padding: 14px 24px !important;
        font-size: 20px !important;
        font-weight: bold !important;
        min-width: 180px !important;
    }}

    /* 검은색 알약 통화 바 (가운데 위 = 드래그 손잡이 포함) */
    div[data-testid="stHorizontalBlock"]:has(.pill-marker) {{
        position: relative !important;
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        justify-content: space-between !important;
        align-items: center !important;
        width: 264px !important;
        max-width: 264px !important;
        height: 82px !important;
        margin: 6px auto 14px auto !important;
        background: #0b0c10 !important;
        border: 2px solid #2c2f3a !important;
        border-radius: 999px !important;
        padding: 8px 11px 0 11px !important;
        gap: 0 !important;
        z-index: 99990 !important;
        box-shadow: 0 10px 24px rgba(0, 0, 0, 0.5) !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.pill-marker) > div[data-testid="stColumn"] {{
        width: auto !important;
        min-width: 0 !important;
        flex: 0 0 auto !important;
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: center !important;
        height: 100% !important;
        padding: 0 !important;
        margin: 0 !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.pill-marker) div[data-testid="stVerticalBlock"] {{
        gap: 0 !important;
        align-items: center !important;
        justify-content: center !important;
    }}
    div[data-testid="stElementContainer"]:has(.pill-marker),
    div[data-testid="stElementContainer"]:has(.red-btn) {{
        display: none !important;
        height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.pill-marker) div.stButton {{
        margin: 0 !important;
        padding: 0 !important;
        line-height: 0 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }}

    /* 초록색 원형 버튼 + 정중앙 하얀 수화기 */
    div[data-testid="stColumn"]:has(.green-btn) div.stButton > button {{
        width: 54px !important;
        height: 54px !important;
        min-width: 54px !important;
        min-height: 54px !important;
        border-radius: 50% !important;
        background-color: #34c759 !important;
        background-image: {WHITE_PHONE_URI} !important;
        background-repeat: no-repeat !important;
        background-position: center center !important;
        background-size: 25px 25px !important;
        color: transparent !important;
        border: none !important;
        padding: 0 !important;
        margin: 0 !important;
        line-height: 0 !important;
        box-shadow: 0 4px 12px rgba(52, 199, 89, 0.5) !important;
    }}

    /* 빨간색 원형 버튼 + 정중앙 하얀 수화기 */
    div[data-testid="stColumn"]:has(.red-btn) div.stButton > button {{
        width: 54px !important;
        height: 54px !important;
        min-width: 54px !important;
        min-height: 54px !important;
        border-radius: 50% !important;
        background-color: #ff3b30 !important;
        background-image: {WHITE_PHONE_URI} !important;
        background-repeat: no-repeat !important;
        background-position: center center !important;
        background-size: 25px 25px !important;
        color: transparent !important;
        border: none !important;
        padding: 0 !important;
        margin: 0 !important;
        line-height: 0 !important;
        box-shadow: 0 4px 12px rgba(255, 59, 48, 0.5) !important;
        transform: rotate(135deg);
    }}

    [data-testid='stAudioInput']>div {{
        min-height: 74px !important;
        border-radius: 18px !important;
        border: 2px solid #34c759 !important;
        padding: 8px 14px !important;
    }}
    [data-testid='stAudioInput'] button {{
        width: 52px !important;
        height: 52px !important;
        transform: scale(1.12);
    }}
    .action-card {{
        background: #1b2234;
        border-left: 4px solid #3498db;
        padding: 12px 16px;
        border-radius: 12px;
        margin: 10px 0;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

async def _tts(text, voice, path):
    await edge_tts.Communicate(
        text, voice, rate="+3%", pitch="-8Hz"
    ).save(path)

def make_audio(text, voice="ko-KR-HyunsuNeural"):
    try:
        clean = re.sub(r'[*#_~`\[\]\(\)"\']', "", text)
        clean = clean.replace("\n", " ").strip()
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
            '<audio controls autoplay style="width:100%;height:38px;">'
            f'<source src="data:audio/mp3;base64,{b64}" type="audio/mp3">'
            "</audio>",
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
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            fr = wf.getframerate()
            tot = wf.getnframes()
            step = int(fr * 12)
            out_txt = []
            for pos in range(0, tot, step):
                wf.setpos(pos)
                buf = io.BytesIO()
                with wave.open(buf, "wb") as o:
                    o.setnchannels(ch)
                    o.setsampwidth(sw)
                    o.setframerate(fr)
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
    yt = f"https://m.youtube.com/results?search_query={q}" if param else "https://m.youtube.com"
    nv = f"https://m.search.naver.com/search.naver?query={q}" if param else "https://m.naver.com"
    mp = f"https://m.map.naver.com/search2/search.naver?query={q}" if param else "https://m.map.naver.com"
    mu = f"https://music.youtube.com/search?q={q}" if param else "https://music.youtube.com"
    table = {
        "youtube": ("유튜브 실행", yt),
        "naver": ("네이버 검색", nv),
        "map": ("네이버 지도", mp),
        "call": ("전화 걸기", f"tel:{num}"),
        "sms": ("문자 보내기", f"sms:{num}"),
        "music": ("유튜브 뮤직", mu),
        "weather": ("오늘 날씨", "https://m.search.naver.com/search.naver?query=오늘+날씨"),
        "news": ("최신 뉴스", "https://news.naver.com"),
    }
    return table.get(kind)

def add_msg(role, content):
    st.session_state.messages.append({"role": role, "content": content})

# 검은색 통화 바 상단 '=' 드래그 핸들 + 하단 동그란 타이머 위젯
def render_call_widgets(start_ms, active):
    js_active = "true" if active else "false"
    components.html(
        f"""
        <script>
        (function() {{
            const doc = window.parent.document;

            // 1. 검은색 통화 바 가운데 위에 '=' 드래그 손잡이 부착 및 이동 활성화
            const pill = doc.querySelector('div[data-testid="stHorizontalBlock"]:has(.pill-marker)');
            if (pill && !doc.getElementById('jarvis-pill-grip')) {{
                const grip = doc.createElement('div');
                grip.id = 'jarvis-pill-grip';
                grip.textContent = '=';
                grip.title = '꾹 눌러서 이동';
                grip.style.cssText = [
                    'position:absolute',
                    'top:2px',
                    'left:50%',
                    'transform:translateX(-50%)',
                    'width:56px',
                    'height:18px',
                    'line-height:14px',
                    'text-align:center',
                    'color:#98989f',
                    'font-size:18px',
                    'font-weight:900',
                    'letter-spacing:1px',
                    'cursor:grab',
                    'user-select:none',
                    'touch-action:none',
                    'z-index:10'
                ].join(';');
                pill.appendChild(grip);

                let pDrag = false, px = 0, py = 0;
                const pStart = (cx, cy) => {{
                    pDrag = true;
                    grip.style.cursor = 'grabbing';
                    const r = pill.getBoundingClientRect();
                    px = cx - r.left;
                    py = cy - r.top;
                    pill.style.position = 'fixed';
                    pill.style.margin = '0';
                    pill.style.left = r.left + 'px';
                    pill.style.top = r.top + 'px';
                    pill.style.zIndex = '999998';
                }};
                const pMove = (cx, cy) => {{
                    if (!pDrag) return;
                    const maxX = window.parent.innerWidth - pill.offsetWidth;
                    const maxY = window.parent.innerHeight - pill.offsetHeight;
                    const nx = Math.max(4, Math.min(maxX - 4, cx - px));
                    const ny = Math.max(4, Math.min(maxY - 4, cy - py));
                    pill.style.left = nx + 'px';
                    pill.style.top = ny + 'px';
                }};
                const pEnd = () => {{
                    if (pDrag) {{
                        pDrag = false;
                        grip.style.cursor = 'grab';
                    }}
                }};

                grip.addEventListener('mousedown', e => {{
                    e.preventDefault();
                    pStart(e.clientX, e.clientY);
                }});
                doc.addEventListener('mousemove', e => pMove(e.clientX, e.clientY));
                doc.addEventListener('mouseup', pEnd);

                grip.addEventListener('touchstart', e => {{
                    if (e.touches[0]) pStart(e.touches[0].clientX, e.touches[0].clientY);
                }}, {{passive: true}});
                doc.addEventListener('touchmove', e => {{
                    if (e.touches[0]) pMove(e.touches[0].clientX, e.touches[0].clientY);
                }}, {{passive: true}});
                doc.addEventListener('touchend', pEnd);
            }}

            // 2. 하단 동그란 실시간 통화 시간 버블 (드래그 가능)
            const old = doc.getElementById('jarvis-float-bubble');
            const isActive = {js_active};
            if (!isActive) {{
                if (old) old.remove();
                return;
            }}
            let box = old;
            if (!box) {{
                box = doc.createElement('div');
                box.id = 'jarvis-float-bubble';
                box.style.cssText = [
                    'position:fixed',
                    'bottom:84px',
                    'right:18px',
                    'width:84px',
                    'height:84px',
                    'border-radius:50%',
                    'background:radial-gradient(circle at 30% 30%, #1d2432, #0b0c10)',
                    'border:2px solid #34c759',
                    'box-shadow:0 8px 22px rgba(0,0,0,0.55)',
                    'z-index:999999',
                    'display:flex',
                    'flex-direction:column',
                    'align-items:center',
                    'justify-content:center',
                    'color:#ffffff',
                    'font-family:sans-serif',
                    'cursor:grab',
                    'user-select:none',
                    'touch-action:none'
                ].join(';');
                box.innerHTML =
                    '<div style="font-size:10px;color:#34c759;font-weight:800;letter-spacing:0.5px;">● 통화중</div>' +
                    '<div id="jarvis-float-tm" style="font-size:17px;font-weight:700;margin-top:2px;font-variant-numeric:tabular-nums;">00:00</div>';
                doc.body.appendChild(box);

                let dragging = false, ox = 0, oy = 0;
                const startDrag = (cx, cy) => {{
                    dragging = true;
                    const r = box.getBoundingClientRect();
                    ox = cx - r.left;
                    oy = cy - r.top;
                    box.style.right = 'auto';
                    box.style.bottom = 'auto';
                    box.style.left = r.left + 'px';
                    box.style.top = r.top + 'px';
                }};
                const moveDrag = (cx, cy) => {{
                    if (!dragging) return;
                    const maxX = window.parent.innerWidth - box.offsetWidth;
                    const maxY = window.parent.innerHeight - box.offsetHeight;
                    const nx = Math.max(4, Math.min(maxX - 4, cx - ox));
                    const ny = Math.max(4, Math.min(maxY - 4, cy - oy));
                    box.style.left = nx + 'px';
                    box.style.top = ny + 'px';
                }};
                const endDrag = () => {{ dragging = false; }};

                box.addEventListener('mousedown', e => startDrag(e.clientX, e.clientY));
                doc.addEventListener('mousemove', e => moveDrag(e.clientX, e.clientY));
                doc.addEventListener('mouseup', endDrag);

                box.addEventListener('touchstart', e => {{
                    if (e.touches[0]) startDrag(e.touches[0].clientX, e.touches[0].clientY);
                }}, {{passive: true}});
                doc.addEventListener('touchmove', e => {{
                    if (e.touches[0]) moveDrag(e.touches[0].clientX, e.touches[0].clientY);
                }}, {{passive: true}});
                doc.addEventListener('touchend', endDrag);
            }}
            if (window.parent._jarvisTimerId) {{
                clearInterval(window.parent._jarvisTimerId);
            }}
            const s = {start_ms or 0};
            const update = () => {{
                const el = doc.getElementById('jarvis-float-tm');
                if (!el) return;
                const d = Math.max(0, Math.floor((Date.now() - s) / 1000));
                const m = String(Math.floor(d / 60)).padStart(2, '0');
                const c = String(d % 60).padStart(2, '0');
                el.textContent = m + ':' + c;
            }};
            update();
            window.parent._jarvisTimerId = setInterval(update, 1000);
        }})();
        </script>
        """,
        height=0,
    )

my_profile = st.secrets.get("MY_PROFILE", "").strip()
voice_id = "ko-KR-HyunsuNeural"
welcome_msg = (
    "안녕하세요, 저는 성현님만의 "
    "AI비서 자비스입니다. "
    "궁금하신게 있으신가요?"
)

st.session_state.setdefault("started", False)
st.session_state.setdefault("in_call", False)
st.session_state.setdefault("call_ts", None)
st.session_state.setdefault("ctrl", True)
st.session_state.setdefault("action", None)
st.session_state.setdefault("messages", [{"role": "assistant", "content": welcome_msg}])
st.session_state.setdefault("last_audio", None)
st.session_state.setdefault("b64_audio", None)

# ==========================================
# [화면 1] 깔끔한 '시작하기' 첫 화면
# ==========================================
if not st.session_state.started:
    render_call_widgets(0, False)
    st.markdown("<br>", unsafe_allow_html=True)
    if logo is not None:
        _, cm, _ = st.columns([1.2, 1, 1.2])
        cm.image(logo, use_container_width=True)

    st.markdown(
        '<div class="notranslate" translate="no" '
        'style="text-align:center;padding:10px 0 25px 0;">'
        '<h1>반가워요! 자비스입니다</h1>'
        '<p style="font-size:17px;color:#888;">'
        '궁금한 게 있으면 언제든 편하게 물어보세요!</p></div>',
        unsafe_allow_html=True,
    )

    _, bm, _ = st.columns([0.5, 2.5, 0.5])
    with bm:
        if st.button("시작하기", type="primary", use_container_width=True):
            st.session_state.started = True
            st.session_state.in_call = False
            st.rerun()

# ==========================================
# [화면 2] 자비스 내부 화면 (상단 '=' 드래그 통화 바 + 하단 원형 타이머)
# ==========================================
else:
    if st.session_state.in_call and not st.session_state.call_ts:
        st.session_state.call_ts = int(datetime.now().timestamp() * 1000)

    c_left, c_mid, c_right = st.columns([1, 1, 1])
    with c_left:
        st.markdown('<span class="pill-marker green-btn"></span>', unsafe_allow_html=True)
        if st.button(" ", key="btn_call_start"):
            st.session_state.in_call = True
            st.session_state.call_ts = int(datetime.now().timestamp() * 1000)
            st.session_state.b64_audio = make_audio(welcome_msg, voice_id)
            st.rerun()
    with c_mid:
        st.markdown(
            '<div style="text-align:center;color:#e5e5ea;font-size:13px;'
            'font-weight:bold;white-space:nowrap;line-height:1;margin-top:6px;">'
            f'{"통화중" if st.session_state.in_call else "통화걸기"}</div>',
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

    render_call_widgets(st.session_state.call_ts, st.session_state.in_call)

    st.session_state.ctrl = st.toggle(
        "📱 폰 제어권 허용 (앱·검색·전화 실행)",
        value=st.session_state.ctrl,
    )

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
        if st.button("처음 시작 화면으로", use_container_width=True):
            st.session_state.started = False
            st.session_state.in_call = False
            st.session_state.call_ts = None
            st.rerun()

    if st.session_state.action and st.session_state.ctrl:
        t_act, u_act = st.session_state.action
        st.markdown(
            f'<div class="action-card">📲 <b>폰 제어 준비:</b> {t_act}</div>',
            unsafe_allow_html=True,
        )
        st.link_button(
            f"🚀 [{t_act}] 바로 실행하기", u_act, use_container_width=True
        )
        components.html(f"<script>window.open('{u_act}', '_blank');</script>", height=0)

    client = OpenAI(
        base_url="https://api.groq.com/openai/v1",
        api_key=st.secrets["GROQ_API_KEY"],
    )

    for m in st.session_state.messages:
        av = (logo or "🤖") if m["role"] == "assistant" else "🧑"
        with st.chat_message(m["role"], avatar=av):
            st.write(m["content"])

    audio_val = st.audio_input("🎙️ 마이크 버튼을 누르고 통화하듯 말해봐!")

    with st.form("f_txt", clear_on_submit=True):
        c1, c2 = st.columns([4, 1])
        typed = c1.text_input(
            "입력", placeholder="말하거나 명령 내리기", label_visibility="collapsed"
        )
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
                    skip = [
                        "whisper", "guard", "tts", "orpheus", "playai",
                        "canopylabs", "embed", "scout", "8b", "instant",
                        "gemma", "distil", "compound",
                    ]
                    pref = [
                        "llama-3.3-70b-versatile",
                        "openai/gpt-oss-120b",
                        "qwen/qwen3-32b",
                    ]
                    models = [m for m in pref if m in live] + [
                        m for m in live
                        if m not in pref and not any(k in m.lower() for k in skip)
                    ]

                    if st.session_state.ctrl:
                        c_rule = (
                            "제어권 ON 상태야. "
                            "유튜브, 네이버, 지도, 전화, 문자, 음악, 날씨, 뉴스 실행 요청 시 "
                            "대답 맨 끝에 [ACTION:종류|검색어] 형식을 붙여줘. "
                            "종류는 youtube, naver, map, call, sms, music, weather, news 중 하나야."
                        )
                    else:
                        c_rule = (
                            "제어권 OFF 상태야. "
                            "폰 조작을 요청하면 위에서 제어권 허용 버튼을 켜달라고 안내해."
                        )

                    sys_p = (
                        "너는 성현님과 실시간 전화 통화 중인 단짝 AI 비서 자비스야. "
                        "자연스러운 한국어 반말로 대답하고 외계어는 쓰지 마. "
                        "모르는 걸 물어봐도 탐정처럼 재미있게 추측해서 대답해. "
                        "누가 만들었냐고 물으면 성현님이 직접 만들었다고 대답해. "
                        f"{c_rule}\n"
                        f"[성현님 정보]\n{my_profile}"
                    )

                    msgs = (
                        [{"role": "system", "content": sys_p}]
                        + st.session_state.messages[-8:]
                    )
                    reply, err = None, None
                    for mn in models[:3]:
                        try:
                            res = client.chat.completions.create(
                                model=mn,
                                messages=msgs,
                                temperature=0.65,
                                max_tokens=1024,
                            )
                            if res.choices[0].message.content:
                                reply = res.choices[0].message.content
                                break
                        except Exception as e:
                            err = e

                    if reply:
                        am = re.search(
                            r"\[ACTION:([a-zA-Z]+)\|?(.*?)\]", reply
                        )
                        clean = to_banmal(
                            re.sub(r"\[ACTION:.*?\]", "", reply).strip()
                        )
                        if am and st.session_state.ctrl:
                            st.session_state.action = get_action(
                                am.group(1).lower(), am.group(2).strip()
                            )
                        else:
                            st.session_state.action = None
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
