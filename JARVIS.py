import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
import edge_tts, asyncio, speech_recognition as sr
import os, io, wave, tempfile, re, base64, urllib.parse, random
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

    div[data-testid="stHorizontalBlock"]:has(.pill-marker) {{
        position: fixed !important;
        top: 56px;
        left: 50%;
        transform: translateX(-50%);
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        justify-content: space-between !important;
        align-items: center !important;
        width: 268px !important;
        max-width: 268px !important;
        height: 84px !important;
        margin: 0 !important;
        background: #0b0c10 !important;
        border: 2px solid #2c2f3a !important;
        border-radius: 999px !important;
        padding: 10px 12px 0 12px !important;
        gap: 0 !important;
        z-index: 999990 !important;
        box-shadow: 0 12px 28px rgba(0, 0, 0, 0.55) !important;
    }}
    div[data-testid="stAppViewBlockContainer"]:has(.pill-marker) {{
        padding-top: 115px !important;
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

# 문장 뉘앙스(질문/감탄/망설임/짧은 추임새)에 따라 박자와 음높이를 불규칙하게 조절하는 인간형 TTS
def _pick_prosody(seg):
    s = seg.strip()
    if any(k in s for k in ["음...", "어...", "글쎄", "잠깐", "음,", "어,"]):
        return "-9%", "-11Hz"
    if s.endswith("!") or any(k in s for k in ["와", "대박", "진짜", "완전", "오!", "헐"]):
        r = random.choice(["+11%", "+14%", "+16%"])
        p = random.choice(["-3Hz", "-4Hz"])
        return r, p
    if s.endswith("?"):
        r = random.choice(["+4%", "+7%"])
        p = random.choice(["-4Hz", "-5Hz"])
        return r, p
    if len(s) <= 8:
        return random.choice(["+8%", "+12%"]), "-6Hz"
    return random.choice(["-2%", "+2%", "+6%", "+9%"]), random.choice(["-7Hz", "-8Hz", "-9Hz"])

async def _human_tts_bytes(text, voice):
    # 문장 부호(..., !, ?, ,) 기준으로 호흡 단위를 불규칙하게 분할
    raw_parts = re.split(r'(?<=[.!?…])\s+|(?<=,)\s+', text.strip())
    parts = [p.strip() for p in raw_parts if re.sub(r'[^\w가-힣]', '', p)]
    if not parts:
        parts = [text.strip()]

    audio_chunks = bytearray()
    for part in parts:
        clean = re.sub(r'[*#_~`\[\]\(\)"\']', "", part).strip()
        if not clean:
            continue
        rate, pitch = _pick_prosody(clean)
        comm = edge_tts.Communicate(clean, voice, rate=rate, pitch=pitch)
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                audio_chunks.extend(chunk["data"])
    return bytes(audio_chunks)

def make_audio(text, voice="ko-KR-HyunsuNeural"):
    try:
        if not text or not text.strip():
            return None
        data = asyncio.run(_human_tts_bytes(text, voice))
        if not data:
            return None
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

def sync_pill_drag_and_timer(start_ms, in_call, visible):
    js_call = "true" if in_call else "false"
    js_vis = "true" if visible else "false"
    components.html(
        f"""
        <script>
        (function() {{
            const doc = window.parent.document;
            const win = window.parent;
            const visible = {js_vis};
            const inCall = {js_call};
            const startTs = {start_ms or 0};

            const oldBubble = doc.getElementById('jarvis-float-bubble');
            if (oldBubble) oldBubble.remove();

            let grip = doc.getElementById('jarvis-top-grip');
            if (!visible) {{
                if (grip) grip.remove();
                return;
            }}

            const getPill = () => doc.querySelector('div[data-testid="stHorizontalBlock"]:has(.pill-marker)');

            if (!grip) {{
                grip = doc.createElement('div');
                grip.id = 'jarvis-top-grip';
                grip.textContent = '=';
                grip.title = '꾹 눌러서 통화 바 이동';
                grip.style.cssText = [
                    'position:fixed',
                    'width:64px',
                    'height:22px',
                    'line-height:18px',
                    'text-align:center',
                    'color:#b0b0b8',
                    'font-size:20px',
                    'font-weight:900',
                    'cursor:grab',
                    'user-select:none',
                    'touch-action:none',
                    'z-index:999999'
                ].join(';');
                doc.body.appendChild(grip);

                let dragging = false, ox = 0, oy = 0;
                const startDrag = (cx, cy) => {{
                    const p = getPill();
                    if (!p) return;
                    dragging = true;
                    grip.style.cursor = 'grabbing';
                    const r = p.getBoundingClientRect();
                    ox = cx - r.left;
                    oy = cy - r.top;
                    p.style.transform = 'none';
                    p.style.left = r.left + 'px';
                    p.style.top = r.top + 'px';
                }};
                const moveDrag = (cx, cy) => {{
                    if (!dragging) return;
                    const p = getPill();
                    if (!p) return;
                    const maxX = win.innerWidth - p.offsetWidth;
                    const maxY = win.innerHeight - p.offsetHeight;
                    const nx = Math.max(4, Math.min(maxX - 4, cx - ox));
                    const ny = Math.max(4, Math.min(maxY - 4, cy - oy));
                    p.style.left = nx + 'px';
                    p.style.top = ny + 'px';
                    win._jarvisPillPos = {{ left: nx + 'px', top: ny + 'px' }};
                    syncGripPos();
                }};
                const endDrag = () => {{
                    if (dragging) {{
                        dragging = false;
                        grip.style.cursor = 'grab';
                    }}
                }};

                grip.addEventListener('mousedown', e => {{
                    e.preventDefault();
                    startDrag(e.clientX, e.clientY);
                }});
                doc.addEventListener('mousemove', e => moveDrag(e.clientX, e.clientY));
                doc.addEventListener('mouseup', endDrag);

                grip.addEventListener('touchstart', e => {{
                    if (e.touches[0]) startDrag(e.touches[0].clientX, e.touches[0].clientY);
                }}, {{passive: true}});
                doc.addEventListener('touchmove', e => {{
                    if (e.touches[0]) moveDrag(e.touches[0].clientX, e.touches[0].clientY);
                }}, {{passive: true}});
                doc.addEventListener('touchend', endDrag);
            }}

            function syncGripPos() {{
                const p = getPill();
                if (!p || !grip) return;
                if (win._jarvisPillPos) {{
                    p.style.transform = 'none';
                    p.style.left = win._jarvisPillPos.left;
                    p.style.top = win._jarvisPillPos.top;
                }}
                const r = p.getBoundingClientRect();
                grip.style.left = (r.left + r.width / 2 - 32) + 'px';
                grip.style.top = (r.top + 1) + 'px';
            }}

            syncGripPos();
            setTimeout(syncGripPos, 150);

            if (win._jarvisTimerId) clearInterval(win._jarvisTimerId);
            const updateTimer = () => {{
                syncGripPos();
                const el = doc.getElementById('jarvis-pill-status');
                if (!el) return;
                if (!inCall) {{
                    el.textContent = '통화걸기';
                    el.style.color = '#e5e5ea';
                    return;
                }}
                const d = Math.max(0, Math.floor((Date.now() - startTs) / 1000));
                const m = String(Math.floor(d / 60)).padStart(2, '0');
                const c = String(d % 60).padStart(2, '0');
                el.textContent = m + ':' + c;
                el.style.color = '#34c759';
            }};
            updateTimer();
            win._jarvisTimerId = setInterval(updateTimer, 500);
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

if not st.session_state.started:
    sync_pill_drag_and_timer(0, False, False)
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

    _, bm, _
