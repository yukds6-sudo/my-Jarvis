import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
import edge_tts
import asyncio
import speech_recognition as sr
import os
import io
import wave
import tempfile
import re
import base64
from datetime import datetime
from PIL import Image, ImageDraw

# 1. 로고 불러오기 및 오른쪽 아래 마크 자동 제거
def get_clean_logo():
    for fname in ["logo.jpg", "logo.png", "logo.jpeg"]:
        if os.path.exists(fname):
            img = Image.open(fname).convert("RGB")
            w, h = img.size
            draw = ImageDraw.Draw(img)
            draw.rectangle([int(w * 0.80), int(h * 0.80), w, h], fill=(0, 0, 0))
            return img
    return None

jarvis_logo = get_clean_logo()
page_icon_val = jarvis_logo if jarvis_logo is not None else "🎙️"

st.set_page_config(page_title="자비스", page_icon=page_icon_val)

# 강제 영어 번역 차단 스크립트
components.html(
    """
    <script>
    const doc = window.parent.document.documentElement;
    doc.setAttribute('lang', 'ko');
    doc.setAttribute('translate', 'no');
    doc.classList.add('notranslate');
    </script>
    """,
    height=0,
)

# 마이크 버튼 크기 확대 및 시작하기 버튼 디자인 CSS
st.markdown(
    """
    <style>
    [data-testid="stAudioInput"] {
        padding: 10px 0px;
    }
    [data-testid="stAudioInput"] > div {
        min-height: 75px !important;
        border-radius: 16px !important;
        border: 2px solid #FF4B2B !important;
        padding: 8px 16px !important;
    }
    [data-testid="stAudioInput"] button {
        width: 54px !important;
        height: 54px !important;
        transform: scale(1.15);
    }
    [data-testid="stAudioInput"] button svg {
        width: 30px !important;
        height: 30px !important;
    }
    div.stButton > button[kind="primary"] {
        background: linear-gradient(90deg, #FF6B00, #FF2E2E) !important;
        color: white !important;
        border: none !important;
        border-radius: 30px !important;
        padding: 14px 20px !important;
        font-size: 20px !important;
        font-weight: bold !important;
        white-space: nowrap !important;
        min-width: 180px !important;
        box-shadow: 0 4px 15px rgba(255, 75, 43, 0.35) !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# 2. 중저음 남자 목소리 생성 함수 (현수 + pitch -8Hz)
async def _save_tts_file(text, voice, filepath):
    communicate = edge_tts.Communicate(text, voice, rate="+3%", pitch="-8Hz")
    await communicate.save(filepath)

def generate_audio_base64(text, voice="ko-KR-HyunsuNeural"):
    try:
        clean_text = re.sub(r'[*#_~`\[\]\(\)"\']', "", text)
        clean_text = clean_text.replace("\n", " ").strip()
        if not clean_text:
            return None

        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp_file:
            tmp_path = tmp_file.name

        asyncio.run(_save_tts_file(clean_text, voice, tmp_path))

        with open(tmp_path, "rb") as f:
            audio_bytes = f.read()

        os.remove(tmp_path)
        return base64.b64encode(audio_bytes).decode("utf-8")
    except Exception:
        return None

def play_smooth_audio(b64_audio):
    if not b64_audio:
        return
    audio_html = (
        '<audio controls autoplay style="width: 100%; height: 40px;">'
        f'<source src="data:audio/mp3;base64,{b64_audio}" type="audio/mp3">'
        "</audio>"
    )
    components.html(audio_html, height=55)

# 3. 순수 한국어 전용 음성 인식 (긴 음성은 12초씩 자동 분할하여 100% 한국어로 인식)
def recognize_korean_only(audio_file):
    recognizer = sr.Recognizer()
    recognizer.pause_threshold = 3.0
    recognizer.dynamic_energy_threshold = True

    try:
        raw_bytes = audio_file.getvalue()
        with wave.open(io.BytesIO(raw_bytes), "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            framerate = wf.getframerate()
            total_frames = wf.getnframes()
            duration_sec = total_frames / float(framerate)

            # 12초 이하면 한 번에 정확히 인식
            if duration_sec <= 12.0:
                audio_file.seek(0)
                with sr.AudioFile(audio_file) as source:
                    audio_data = recognizer.record(source)
                    return recognizer.recognize_google(audio_data, language="ko-KR")

            # 12초보다 길면 12초 단위로 잘라서 끊김 없이 이어 붙이기
            chunk_frames = int(framerate * 12)
            full_texts = []
            for start in range(0, total_frames, chunk_frames):
                wf.setpos(start)
                frames = wf.readframes(chunk_frames)
                buf = io.BytesIO()
                with wave.open(buf, "wb") as out_wf:
                    out_wf.setnchannels(n_channels)
                    out_wf.setsampwidth(sampwidth)
                    out_wf.setframerate(framerate)
                    out_wf.writeframes(frames)
                buf.seek(0)
                try:
                    with sr.AudioFile(buf) as source:
                        audio_data = recognizer.record(source)
                        part = recognizer.recognize_google(audio_data, language="ko-KR")
                        if part:
                            full_texts.append(part)
                except Exception:
                    continue

            return " ".join(full_texts).strip() if full_texts else None
    except Exception:
        try:
            audio_file.seek(0)
            with sr.AudioFile(audio_file) as source:
                audio_data = recognizer.record(source)
                return recognizer.recognize_google(audio_data, language="ko-KR")
        except Exception:
            return None

# 4. 상태 초기화
current_voice = "ko-KR-HyunsuNeural"
welcome_msg = (
    "어 왔어? 반가워! 나 네 단짝 친구 자비스야! "
    "오늘 뭐 재밌는 거 물어볼래?"
)

if "started" not in st.session_state:
    st.session_state.started = False

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": welcome_msg}
    ]

if "last_audio_id" not in st.session_state:
    st.session_state.last_audio_id = None

if "latest_b64_audio" not in st.session_state:
    st.session_state.latest_b64_audio = None

# ==========================================
# [화면 1] 시작 화면
# ==========================================
if not st.session_state.started:
    st.markdown("<br>", unsafe_allow_html=True)

    if jarvis_logo is not None:
        col_l, col_m, col_r = st.columns([1.2, 1, 1.2])
        with col_m:
            st.image(jarvis_logo, use_container_width=True)

    st.markdown(
        """
        <div class="notranslate" translate="no" style="text-align: center; padding: 10px 0 25px 0;">
            <h1 style="margin-bottom: 10px;">반가워요! 자비스입니다</h1>
            <p style="font-size: 18px; color: #888888; margin: 0;">
                궁금한 게 있으면 언제든 말로 편하게 물어보세요!
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    btn_l, btn_m, btn_r = st.columns([0.5, 2.5, 0.5])
    with btn_m:
        if st.button("시작하기", type="primary", use_container_width=True):
            st.session_state.started = True
            st.session_state.latest_b64_audio = generate_audio_base64(
                welcome_msg, current_voice
            )
            st.rerun()

# ==========================================
# [화면 2] 자비스 대화 화면
# ==========================================
else:
    st.title("자비스")

    with st.sidebar:
        st.header("자비스 설정")
        st.caption("목소리: 중저음 남자 성우 (현수)")
        st.caption("성격: 초등학생 찐친 반말 모드")
        st.divider()

        chat_lines = []
        for m in st.session_state.messages:
            who = "자비스" if m["role"] == "assistant" else "나"
            chat_lines.append(f"[{who}]\n{m['content']}")
        chat_history_text = "\n\n".join(chat_lines)

        today_str = datetime.now().strftime("%Y%m%d_%H%M")
        st.download_button(
            label="대화 기록 저장 (.txt)",
            data=chat_history_text.encode("utf-8"),
            file_name=f"jarvis_chat_{today_str}.txt",
            mime="text/plain",
            use_container_width=True,
        )

        if st.button("대화 기록 지우기 (새 대화)", use_container_width=True):
            st.session_state.messages = [
                {"role": "assistant", "content": welcome_msg}
            ]
            st.session_state.latest_b64_audio = None
            st.rerun()

        if st.button("처음 인사 화면으로 돌아가기", use_container_width=True):
            st.session_state.started = False
            st.rerun()

    API_KEY = st.secrets["GROQ_API_KEY"]
    client = OpenAI(
        base_url="https://api.groq.com/openai/v1",
        api_key=API_KEY,
    )

    for msg in st.session_state.messages:
        if msg["role"] == "assistant":
            avatar = jarvis_logo if jarvis_logo is not None else "🤖"
        else:
            avatar = "🧑"
        with st.chat_message(msg["role"], avatar=avatar):
            st.write(msg["content"])

    st.caption("아래 커다란 마이크 버튼을 누르고 긴
