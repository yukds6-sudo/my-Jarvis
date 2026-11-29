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
st.title("🎙️ AI 비서 자비스")

# 2. 끊김 없는 한국인 스타일 음성 생성 함수
async def _save_tts_file(text, voice, filepath):
    communicate = edge_tts.Communicate(text, voice, rate="+0%", pitch="+0Hz")
    await communicate.save(filepath)

def speak(text, voice="ko-KR-SunHiNeural", auto=True):
    try:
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
        st.warning(f"목소리 나오는 데 잠깐 문제가 생겼어: {e}")

# 3. 대화 기록 저장소 초기화
welcome_msg = "안녕! 난 네 단짝 AI 친구 자비스야! 오늘 궁금한 거 있으면 뭐든지 물어봐!"

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": welcome_msg}
    ]

if "last_audio_id" not in st.session_state:
    st.session_state.last_audio_id = None

# 4. 왼쪽 사이드바: 여자/남자 목소리 선택 + 대화 저장 + 기록 지우기
with st.sidebar:
    st.header("⚙️ 자비스 설정")

    voice_options = {
        "여자목소리": "ko-KR-SunHiNeural",
        "남자목소리": "ko-KR-InJoonNeural"
    }
    selected_voice_label = st.selectbox("🔊 자비스 목소리", list(voice_options.keys()))
    current_voice = voice_options[selected_voice_label]

    st.caption("🎭 현재 성격: 초등학생 눈높이 장난꾸러기 친구 (바른 맞춤법)")
    st.divider()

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
text_prompt = st.chat_input("자비스에게 쉬운 말로 물어봐...")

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

# 8. 한국어 맞춤법이 가장 뛰어난 대형 모델 우선 연결
if user_text:
    st.session_state.messages.append({"role": "user", "content": user_text})
    with st.chat_message("user", avatar="🧑"):
        st.write(user_text)

    with st.chat_message("assistant", avatar=jarvis_logo):
        with st.spinner("자비스가 쉽게 설명하려고 생각 중이야..."):
            try:
                all_models = [m.id for m in client.models.list().data]
                banned_words = ["orpheus", "whisper", "guard", "tts", "playai", "canopylabs", "embed"]
                
                # 한국어 맞춤법 실력이 검증된 대형 모델을 최우선 순위로 배치
                high_accuracy_korean = [
                    "llama-3.3-70b-versatile",
                    "meta-llama/llama-4-maverick-17b-128e-instruct",
                    "meta-llama/llama-4-scout-17b-16e-instruct",
                    "qwen/qwen3-32b",
                    "qwen-qwq-32b"
                ]
                
                ordered_models = [m for m in high_accuracy_korean if m in all_models]
                remaining_models = [
                    m for m in all_models
                    if m not in ordered_models and not any(bad in m.lower() for bad in banned_words)
                ]
                chat_models = ordered_models + remaining_models

                # 쉬운 초등학생 말투 + 완벽한 한국어 맞춤법·띄어쓰기 지시문
                accurate_kid_prompt = (
                    "너는 초등학생 친구와 대화하는 장난기 많고 친절한 AI 단짝 친구 자비스야. "
                    "가장 중요한 규칙: 한국어 맞춤법, 받침, 띄어쓰기를 100% 정확하게 표준어로만 써야 해! '되/돼', '안/않', '어떻게/어떡해' 같은 맞춤법을 절대 틀리지 말고 외계어나 오타를 내지 마. "
                    "어려운 한자어나 영어 단어는 쓰지 말고, 초등학생 3학년도 듣자마자 바로 알아들을 수 있는 쉬운 단어와 재미있는 비유로 설명해줘. "
                    "다정한 반말을 쓰되, '우와, 그거 진짜 신기하지?', '쉽게 말해서 이건 말이야,'처럼 밝고 장난스러운 말투를 섞어줘. "
                    "목소리로 읽을 때 끊기지 않게 쉼표(,)를 자연스럽게 넣어주고, 별표(*), 샵(#), 괄호 같은 특수기호는 쓰지 마. "
                    "핵심만 3문장 이내로 아주 쉽게 말해줘."
                )

                api_messages = [
                    {"role": "system", "content": accurate_kid_prompt}
                ] + st.session_state.messages[-10:]

                reply_text = None
                last_err = None

                for model_name in chat_models[:5]:
                    try:
                        completion = client.chat.completions.create(
                            model=model_name,
                            messages=api_messages,
                            temperature=0.4,  # 맞춤법 오타를 막기 위해 정확도 중심으로 조정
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
                    st.error(f"오류가 났어! (이유: {last_err})")

            except Exception as e:
                st.error(f"오류가 났어! (이유: {e})")
