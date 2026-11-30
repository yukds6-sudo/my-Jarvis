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

# 3. 존댓말을 자연스러운 반말로 자동 교정하는 안전장치
def force_banmal(text):
    replacements = [
        ("안녕하세요!", "안녕!"),
        ("안녕하세요", "안녕"),
        ("반갑습니다!", "반가워!"),
        ("반갑습니다", "반가워"),
        ("입니다!", "야!"),
        ("입니다.", "야."),
        ("입니다", "야"),
        ("습니다!", "어!"),
        ("습니다.", "어."),
        ("습니다", "어"),
        ("있으신가요?", "있어?"),
        ("있나요?", "있어?"),
        ("인가요?", "이야?"),
        ("할까요?", "할까?"),
        ("주세요!", "줘!"),
        ("주세요.", "줘."),
        ("주세요", "줘"),
        ("해요!", "해!"),
        ("해요.", "해."),
        ("에요!", "야!"),
        ("에요.", "야."),
        ("예요!", "야!"),
        ("예요.", "야."),
    ]
    result = text
    for old, new in replacements:
        result = result.replace(old, new)
    return result

# 4. 순수 한국어 전용 음성 인식 (12초 단위 자동 분할)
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

            if duration_sec <= 12.0:
                audio_file.seek(0)
                with sr.AudioFile(audio_file) as source:
                    audio_data = recognizer.record(source)
                    return recognizer.recognize_google(
                        audio_data, language="ko-KR"
                    )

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
                        part = recognizer.recognize_google(
                            audio_data, language="ko-KR"
                        )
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
                return recognizer.recognize_google(
                    audio_data, language="ko-KR"
                )
        except Exception:
