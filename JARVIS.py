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
    /* 오디오 입력 박스 전체 크기 및 여백 확대 */
    [data-testid="stAudioInput"] {
        padding: 10px 0px;
    }
    [data-testid="stAudioInput"] > div {
        min-height: 75px !important;
        border-radius: 16px !important;
        border: 2px solid #FF4B2B !important;
        padding: 8px 16px !important;
    }
    /* 마이크 녹음/정지 버튼 영역 확대 */
    [data-testid="stAudioInput"] button {
        width: 54px !important;
        height: 54px !important;
        transform: scale(1.15);
    }
    /* 마이크 아이콘 그림 크기 확대 */
    [data-testid="stAudioInput"] button svg {
        width: 30px !important;
        height: 30px !important;
    }
    </style>
""", unsafe_allow_html=True)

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

# 3. 대화 기록 및 오디오 상태 초기화 (남자 목소리 고정)
current_voice = "ko-KR-InJoonNeural"
welcome_msg = "어 왔어? 나 네 단짝 친구 자비스야! 오늘 뭐 재밌는 거 물어볼래?"

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": welcome_msg}
    ]

if "last_audio_id" not in st.session_state:
    st.session_state.last_audio_id = None

if "latest_b64_audio" not in st.session_state:
    st.session_state.latest_b64_audio = None

# 4. 왼쪽 사이드바: 대화 저장 + 기록 지우기
with st.sidebar:
    st.header("⚙️ 자비스 설정")
    st.caption("🔊 목소리: 한국인 남자 목소리 (고정)")
    st.caption("🎭 성격: 초등학생 찐친 반말 모드")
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
        st.session_state.latest_b64_audio = None
        st.rerun()

if "welcomed" not in st.session_state:
    st.session_state.latest_b64_audio = generate_audio_base64(welcome_msg, current_voice)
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

# 7. 큼직해진 마이크 음성 입력 & 하단 채팅 입력창
st.caption("💡 아래 커다란 마이크 버튼을 누르고 말을 다 한 뒤, 정지(네모) 버튼을 눌러줘!")
audio_value = st.audio_input("🎤 마이크를 누르고 말하세요")
text_prompt = st.chat_input("자비스한테 편하게 반말로 물어봐!")

user_text = None

if text_prompt:
    user_text = text_prompt
elif audio_value is not None and audio_value.file_id != st.session_state.last_audio_id:
    st.session_state.last_audio_id = audio_value.file_id
    recognizer = sr.Recognizer()
    recognizer.pause_threshold = 2.5
    recognizer.non_speaking_duration = 1.0
    recognizer.dynamic_energy_threshold = True

    try:
        with sr.AudioFile(audio_value) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.3)
            audio_data = recognizer.record(source)
            user_text = recognizer.recognize_google(audio_data, language="ko-KR")
    except Exception:
        st.warning("야 목소리가 잘 안 들렸어! 마이크 가까이에서 천천히 다시 말해줘!")

# 8. 진짜 친구 반말 + 문장을 토막 내지 않고 자연스럽게 이어 말하기
if user_text:
    st.session_state.messages.append({"role": "user", "content": user_text})
    with st.chat_message("user", avatar="🧑"):
        st.write(user_text)

    with st.chat_message("assistant", avatar=jarvis_logo):
        with st.spinner("생각 중이야..."):
            try:
                all_models = [m.id for m in client.models.list().data]
                banned_words = ["orpheus", "whisper", "guard", "tts", "playai", "canopylabs", "embed"]
                
                high_accuracy_korean = [
                    "llama-3.3-70b-versatile",
                    "meta-llama/llama-4-maverick-17b-128e-instruct",
                    "meta-llama/llama-4-scout-17b-16e-instruct",
                    "qwen/qwen3-32b"
                ]
                
                ordered_models = [m for m in high_accuracy_korean if m in all_models]
                remaining_models = [
                    m for m in all_models
                    if m not in ordered_models and not any(bad in m.lower() for bad in banned_words)
                ]
                chat_models = ordered_models + remaining_models

                real_friend_prompt = (
                    "너는 초등학생 4학년 단짝 친구 '자비스'야. 친구끼리 수다 떨듯이 100% 반말만 써! "
                    "절대 금지: '~입니다', '~습니다', '~세요', '~해요', '~있어요' 같은 존댓말은 한 글자도 쓰지 마. "
                    "무조건 '~야', '~어', '~지', '~거든', '~잖아', '~해봐' 같은 완전한 반말 어미만 써야 해. "
                    "말을 한 마디씩 뚝뚝 끊어서 토막 내지 말고, 실제 친구가 수다 떨듯 '그래서', '근데', '쉽게 말하면' 같은 말로 자연스럽게 쭉 이어서 이야기해줘. "
                    "어려운 한자어나 영어는 빼고 초등학생이 바로 이해할 쉬운 말로 설명하고, 별표나 샵 같은 특수기호는 쓰지 마. 한국어 맞춤법은 정확하게 지켜줘."
                )

                api_messages = [
                    {"role": "system", "content": real_friend_prompt}
                ] + st.session_state.messages[-10:]

                reply_text = None
                last_err = None

                for model_name in chat_models[:5]:
                    try:
                        completion = client.chat.completions.create(
                            model=model_name,
                            messages=api_messages,
                            temperature=0.5,
                            max_tokens=400
                        )
                        reply_text = completion.choices[0].message.content
                        if reply_text:
                            break
                    except Exception as e:
                        last_err = e
                        continue

                if reply_text:
                    st.write(reply_text)
                    st.session_state.messages.append({"role": "assistant", "content": reply_text})
                    st.session_state.latest_b64_audio = generate_audio_base64(reply_text, current_voice)
                else:
                    st.error(f"오류가 났어! (이유: {last_err})")

            except Exception as e:
                st.error(f"오류가 났어! (이유: {e})")

# 9. 화면 맨 아래에서 통째로 매끄럽게 재생
if st.session_state.latest_b64_audio:
    play_smooth_audio(st.session_state.latest_b64_audio)
