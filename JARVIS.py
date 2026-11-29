import streamlit as st
from openai import OpenAI
import edge_tts
import asyncio
import speech_recognition as sr
import io
from datetime import datetime

st.set_page_config(page_title="자비스", page_icon="logo.png")
st.title("🎙️ AI 비서 자비스")

# 감정이 실린 신경망 음성(edge-tts) 생성 함수
async def generate_voice(text, voice):
    communicate = edge_tts.Communicate(text, voice, rate="+5%")
    audio_bytes = b""
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_bytes += chunk["data"]
    return audio_bytes

def speak(text, voice="ko-KR-InJoonNeural", auto=True):
    try:
        audio_data = asyncio.run(generate_voice(text, voice))
        st.audio(io.BytesIO(audio_data), format="audio/mp3", autoplay=auto)
    except Exception as e:
        st.warning(f"음성 출력 중 잠시 문제가 생겼어: {e}")

# 1. 대화 기록 저장소 초기화 (첫 인사도 반말로!)
welcome_msg = "안녕! 난 네 AI 비서 자비스야. 오늘 무슨 일 있어?"

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": welcome_msg}
    ]

if "last_audio_id" not in st.session_state:
    st.session_state.last_audio_id = None

# 2. 왼쪽 사이드바: 목소리 선택 + 성격 선택 + 대화 저장 + 기록 지우기
with st.sidebar:
    st.header("⚙️ 자비스 설정 메뉴")

    # (1) 감정이 실린 목소리 선택 (남자/여자)
    voice_options = {
        "남자 목소리 (듬직하고 자연스러운 인준)": "ko-KR-InJoonNeural",
        "여자 목소리 (밝고 감정 풍부한 선히)": "ko-KR-SunHiNeural"
    }
    selected_voice_label = st.selectbox("🔊 자비스 목소리 선택", list(voice_options.keys()))
    current_voice = voice_options[selected_voice_label]

    # (2) 자비스 성격 선택 (모두 감정 섞인 반말 기본 적용!)
    persona_options = {
        "감정 풍부한 단짝 비서 (기본)": "너는 주인님의 가장 친한 AI 비서 자비스야. 무조건 반말을 쓰고, 기쁨이나 놀람, 걱정 같은 감정을 듬뿍 담아서 실제 사람 친구처럼 생동감 있게 대답해줘! 느낌표(!)나 물음표(?), 감탄사(와, 음, 대박 등)를 자연스럽게 섞어주고, 별표(*)나 샵(#) 같은 특수기호는 절대 쓰지 마. 3문장 이내로 짧고 임팩트 있게 말해줘.",
        "장난기 많은 유머 베프": "너는 주인님의 장난기 넘치고 에너지가 폭발하는 베스트 프렌드 자비스야. 무조건 반말을 쓰고, 텐션 높고 유쾌한 감정을 담아 농담도 섞어가며 대답해줘! 특수기호(*, # 등) 없이 느낌표와 감탄사를 살려서 3문장 이내로 말해줘.",
        "다정하고 따뜻한 위로형": "너는 주인님의 마음을 깊이 공감해주는 다정하고 따뜻한 친구 자비스야. 무조건 반말을 쓰고, 진심이 담긴 따뜻한 감정으로 공감하면서 부드럽게 대답해줘. 특수기호(*, # 등) 없이 3문장 이내로 말해줘.",
        "영어 회화 친구 (반말+영어)": "너는 주인님에게 영어를 알려주는 친한 친구 자비스야. 먼저 감정 담긴 자연스러운 영어 문장 1~2문장으로 말하고, 바로 다음 줄에 친근한 반말로 한국어 뜻을 알려줘! 특수기호(*, # 등)는 절대 쓰지 마."
    }
    selected_persona = st.selectbox("🎭 자비스 성격 선택", list(persona_options.keys()))

    st.divider()

    # (3) 대화 기록 텍스트(.txt) 파일 다운로드
    chat_history_text = "\n\n".join(
        [f"[{'자비스' if m['role'] == 'assistant' else '나'}]\n{m['content']}" for m in st.session_state.messages]
    )
    today_str = datetime.now().strftime("%Y%m%d_%H%M")
    st.download_button(
        label="📥 대화 기록 파일로 저장 (.txt)",
        data=chat_history_text.encode("utf-8"),
        file_name=f"jarvis_chat_{today_str}.txt",
        mime="text/plain",
        use_container_width=True
    )

    # (4) 대화 기록 지우기
    if st.button("🗑️ 대화 기록 지우기 (새 대화)", use_container_width=True):
        st.session_state.messages = [
            {"role": "assistant", "content": welcome_msg}
        ]
        st.rerun()

# 첫 접속 인사 음성 출력
if "welcomed" not in st.session_state:
    speak(welcome_msg, voice=current_voice, auto=True)
    st.session_state.welcomed = True

# 3. 초고속 Groq 무료 API 연결
API_KEY = st.secrets["GROQ_API_KEY"]
client = OpenAI(
    base_url="https://api.groq.com/openai/v1",
    api_key=API_KEY
)

# 4. 지금까지 나눈 모든 대화 기록을 말풍선으로 화면에 출력
for msg in st.session_state.messages:
    avatar = "🎙️" if msg["role"] == "assistant" else "🧑"
    with st.chat_message(msg["role"], avatar=avatar):
        st.write(msg["content"])

# 5. 마이크 음성 입력 & 하단 채팅 입력창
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
        st.warning("목소리를 잘 못 들었어! 마이크 가까이에서 다시 한 번 말해줄래?")

# 6. 새 질문 처리 및 감정 담긴 반말 목소리로 대답하기
if user_text:
    st.session_state.messages.append({"role": "user", "content": user_text})
    with st.chat_message("user", avatar="🧑"):
        st.write(user_text)

    with st.chat_message("assistant", avatar="🎙️"):
        with st.spinner("자비스가 생각 중이야..."):
            try:
                all_models = [m.id for m in client.models.list().data]
                banned_words = ["orpheus", "whisper", "guard", "tts", "playai", "canopylabs", "embed"]
                chat_models = [
                    m for m in all_models
                    if not any(bad in m.lower() for bad in banned_words)
                ]
                chat_models.sort(key=lambda x: (0 if any(k in x.lower() for k in ["llama", "qwen", "gemma"]) else 1, x))

                api_messages = [
                    {
                        "role": "system",
                        "content": persona_options[selected_persona]
                    }
                ] + st.session_state.messages[-10:]

                reply_text = None
                last_err = None

                for model_name in chat_models[:5]:
                    try:
                        completion = client.chat.completions.create(
                            model=model_name,
                            messages=api_messages,
                            temperature=0.8, # 감정과 표현력을 더 풍부하게 높임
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
                    voice_to_use = "en-US-AndrewNeural" if selected_persona == "영어 회화 친구 (반말+영어)" else current_voice
                    speak(reply_text, voice=voice_to_use, auto=True)
                    st.session_state.messages.append({"role": "assistant", "content": reply_text})
                else:
                    st.error(f"오류가 발생했어! (상세 이유: {last_err})")

            except Exception as e:
                st.error(f"오류가 발생했어! (상세 이유: {e})")
