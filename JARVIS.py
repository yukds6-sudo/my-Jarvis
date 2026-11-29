import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
import edge_tts
import asyncio
import speech_recognition as sr
import os
import tempfile
import re
import base64
from datetime import datetime
from PIL import Image, ImageDraw

# 1. 로고 파일 불러오기 및 오른쪽 아래 마크 자동 제거
def get_clean_logo():
    for fname in ["logo.jpg", "logo.png", "logo.jpeg"]:
        if os.path.exists(fname):
            img = Image.open(fname).convert("RGB")
            w, h = img.size
            draw = ImageDraw.Draw(img)
            draw.rectangle([int(w * 0.80), int(h * 0.80), w, h], fill=(0, 0, 0))
            return img
    return "🎙️"

jarvis_logo = get_clean_logo()

st.set_page_config(page_title="자비스", page_icon=jarvis_logo)

# 마이크 버튼 크기를 큼직하게 키우는 스타일(CSS) 적용
st.markdown("""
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
    </style>
""", unsafe_allow_html=True)

st.title("🎙️ 자비스")

# 2. 확실한 중저음 남자 목소리 생성 함수 (Hyunsu + pitch -8Hz)
async def _save_tts_file(text, voice, filepath):
    communicate = edge_tts.Communicate(text, voice, rate="+3%", pitch="-8Hz")
    await communicate.save(filepath)

def generate_audio_base64(text, voice="ko-KR-HyunsuNeural"):
    try:
        clean_text = re.sub(r'[*#_~`\[\]\(\)"\']', '', text)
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
    audio_html = f"""
        <audio controls autoplay style="width: 100%; height: 40px;">
            <source src="data:audio/mp3;base64,{b64_audio}" type="audio/mp3">
        </audio>
    """
    components.html(audio_html, height=55)

# 3. 대화 기록 및 오디오 상태 초기화 (100% 중저음 남자 목소리)
current_voice = "ko-KR-HyunsuNeural"
welcome_msg = "어 왔어? 나 네 단짝 친구 자비스야! 오늘 뭐 재밌는 거 물어볼래?"

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": welcome_msg}
    ]

if "last_audio_id" not in st.session_state:
    st.session_state.last_audio_id = None

if "latest_b64_audio" not in st.session_state:
    st.session_state.
