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
st.title("🎙️ 자비스")

# 2. 끊김 제로: 완성된 MP3 전체를 Base64로 브라우저에 통째로 심어 재생
async def _save_tts_file(text, voice, filepath):
    communicate = edge_tts.Communicate(text, voice, rate="+5%", pitch="+2Hz")
    await communicate.save(filepath)

def generate_audio_base64(text, voice="ko-KR-InJoonNeural"):
    try:
        clean_text = re.sub(r'[*#_~`\[\]\(\)"\']', '', text)
        clean_text = clean_text.replace("\n", " ").strip()
        if not clean_text:
            return None

        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp_file:
            tmp_path = tmp_file.name

        asyncio.run(_save_tts_file(clean_text, voice, tmp_path))

        with open(tmp_
