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
    components.html(audio_html, height=55
