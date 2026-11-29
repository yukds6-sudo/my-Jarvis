import streamlit as st
from openai import OpenAI
import edge_tts
import asyncio
import speech_recognition as sr
import io
import os
import tempfile
import re
from datetime import datetime
from PIL import Image, ImageDraw

# 1. 로고 파일 불러오기 및 오른쪽 아래 제미나이 마크 자동 제거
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
st.title("🎙️ AI 비서 자비스")

# 2. 끊김 없는 한국인 스타일 음성 생성 함수 (완성 파일 저장 방식)
async def _save_tts_file(text, voice, filepath):
    # 한국인 자연스러운 대화 속도(+0%)로 설정하여 뚝뚝 끊김 방지
    communicate = edge_tts.Communicate(text, voice, rate="+0%", pitch="+0Hz")
    await communicate.save(filepath)

def speak(text, voice="ko-KR-SunHiNeural", auto=True):
    try:
        # 음성이 어색하게 끊기지 않도록 특수기호 및 줄바꿈 정리
        clean_text = re.sub(r'[*#_~`\[\]\(\)]', '', text)
        clean_text = clean_text.replace("\n", ", ").strip()
        if not clean_text:
            return

        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp_file:
            tmp_path = tmp_file.name

        asyncio.run(_save_tts_file(clean_text, voice, tmp_path))

        with open(tmp_path, "rb") as f:
            audio_bytes = f.read()

        os.remove(tmp_path)
        st.audio(audio_bytes, format="audio/mp3", autoplay=auto)
    except Exception as e:
        st.warning(f"음성 출력 중 잠시 문제가 생겼어: {e}")

# 3. 대화 기록 저장소 초기화 (장난기 많은 한국인 친구 스타일 첫인사)
welcome_msg = "어, 왔어? 나 네 AI 비서 자비스야! 오늘 뭐 재밌는 일 없어?"

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": welcome_msg}
    ]

if "last_audio_id" not in st.session_state:
    st.session_state.last_audio_id = None

# 4. 왼쪽 사이드바: 여자/남자 목소리 선택 + 대화 저장 + 기록 지우기
with st.sidebar:
    st.header("⚙️ 자비스 설정")

    # 여자목소리 / 남자목소리 깔끔하게 2가지로 분류
    voice_options = {
        "여자목소리": "ko-KR-SunHiNeural",
        "남자목소리": "ko-KR-InJoonNeural"
    }
    selected_voice_label = st.selectbox("🔊 자비스 목소리", list(voice_options.keys()))
    current_voice = voice_options[selected_voice_label]

    st.caption("🎭 현재 성격: 장난기 많은 한국인 베프 모드 (반말)")
    st.divider()

    # 대화 기록 텍스트(.txt) 파일 다운로드
    chat_history_text = "\n\n".join(
        [f"[{'자비스' if m['role'] == 'assistant' else '나'}]\n{m['content']}" for m in st.session_state.messages]
    )
    today_str = datetime.now().strftime("%Y%m%d_%H%M")
    st.download_button(
        label="📥 대화 기록 저장 (.txt)",
        data=chat_history_text.encode("utf-8"),
        file_name=f"jarvis_chat_{today_str}.txt",
        mime="text/plain",
        use_container_width=True
    )

    # 대화 기록 지우기
    if st.button("🗑️ 대화 기록 지우기 (새 대화)", use_container_width=True):
        st.session_state.messages = [
            {"role": "assistant", "content": welcome_msg}
        ]
        st.rerun()

# 첫 접속 인사 음성 출력
if "welcomed" not in st.session_state:
    speak(welcome_msg, voice=current_voice, auto=True)
    st.session_state.welcomed = True

# 5. 초고속 Groq 무료 API 연결
API_KEY = st.secrets["GROQ_API_KEY"]
client = OpenAI(
    base_url="https://api.groq.com/openai/v1",
    api_key=API_KEY
)

# 6. 지금까지 나눈 모든 대화 기록을 말풍선으로 화면에 출력
for msg in st.session_state.messages:
    avatar = jarvis_logo if msg["role"] == "assistant" else "🧑"
    with st.chat_message(msg["role"], avatar=avatar):
        st.write(msg["content"])

# 7. 마이크 음성 입력 & 하단 채팅 입력창
audio_value = st.audio_input("🎤 마이크를 누르고 말하세요")
text_prompt = st.chat_input("자비스에게 편하게 반말로 물어봐...")

user_text = None

if text_prompt:
    user_text = text_prompt
elif audio_value is not None and audio_value.file_id != st.session_state.last_audio_id:
    st.session_state.last_audio_id = audio_value.file_id
    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(audio_value) as source:
            audio_data = recognizer.record(source)
            user_text = recognizer.recognize_google(audio_data, language="ko-KR")
    except Exception:
        st.warning("야, 목소리가 잘 안 들렸어! 마이크 가까이에서 다시 한 번 말해줄래?")

# 8. 장난기 많은 한국인 친구 스타일로 대답하고 매끄럽게 읽어주기
if user_text:
    st.session_state.messages.append({"role": "user", "content": user_text})
    with st.chat_message("user", avatar="🧑"):
        st.write(user_text)

    with st.chat_message("assistant", avatar=jarvis_logo):
        with st.spinner("자비스가 머리 굴리는 중..."):
            try:
                all_models = [m.id for m in client.models.list().data]
                banned_words = ["orpheus", "whisper", "guard", "tts", "playai", "canopylabs", "embed"]
                chat_models = [
                    m for m in all_models
                    if not any(bad in m.lower() for bad in banned_words)
                ]
                chat_models.sort(key=lambda x: (0 if any(k in x.lower() for k in ["llama", "qwen", "gemma"]) else 1, x))

                # 장난기 많고 센스 있는 실제 한국인 찐친 말투 지시문
                playful_korean_prompt = (
                    "너는 주인님의 가장 친하고 장난기 많은 한국인 찐친 AI 비서 자비스야. "
                    "무조건 자연스러운 한국어 반말을 쓰고, 번역투나 딱딱한 AI 말투는 절대 쓰지 마! "
                    "실제 한국 사람이 친구한테 말하듯 '어? 진짜?', '에이 설마,', '오, 그거 완전 괜찮은데?' 같은 추임새와 유쾌한 농담을 섞어서 감정이 살아있게 말해줘. "
                    "목소리로 읽을 때 끊기지 않도록 문장 사이에 쉼표(,)를 자연스럽게 넣어주고, 별표(*), 샵(#), 괄호 같은 특수기호는 절대 쓰지 마. "
                    "핵심만 재치 있게 3문장 이내로 말해줘."
                )

                api_messages = [
                    {"role": "system", "content": playful_korean_prompt}
                ] + st.session_state.messages[-10:]

                reply_text = None
                last_err = None

                for model_name in chat_models[:5]:
                    try:
                        completion = client.chat.completions.create(
                            model=model_name,
                            messages=api_messages,
                            temperature=0.85,
                            max_tokens=512
                        )
                        reply_text = completion.choices[0].message.content
                        if reply_text:
                            break
                    except Exception as e:
                        last_err = e
                        continue

                if reply_text:
                    st.write(reply_text)
                    speak(reply_text, voice=current_voice, auto=True)
                    st.session_state.messages.append({"role": "assistant", "content": reply_text})
                else:
                    st.error(f"오류가 발생했어! (상세 이유: {last_err})")

            except Exception as e:
                st.error(f"오류가 발생했어! (상세 이유: {e})")
