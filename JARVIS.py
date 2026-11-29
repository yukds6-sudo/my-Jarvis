import streamlit as st
from openai import OpenAI
import edge_tts
import asyncio
import speech_recognition as sr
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
st.title("🎙️ 자비스")

# 2. 끊김 없이 한 번에 쭉 이어 말하는 한국인 음성 생성 함수
async def _save_tts_file(text, voice, filepath):
    # 자연스러운 한국인 친구 대화 속도(+5%)로 매끄럽게 연결
    communicate = edge_tts.Communicate(text, voice, rate="+5%", pitch="+2Hz")
    await communicate.save(filepath)

def generate_audio_bytes(text, voice):
    try:
        # 억지로 끊어 읽게 만드는 불필요한 기호와 과한 쉼표 정리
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
        return audio_bytes
    except Exception:
        return None

# 3. 대화 기록 및 오디오 상태 초기화
welcome_msg = "어, 왔어? 나 네 단짝 친구 자비스야! 오늘 뭐 재밌는 거 물어볼래?"

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": welcome_msg}
    ]

if "last_audio_id" not in st.session_state:
    st.session_state.last_audio_id = None

if "latest_tts_bytes" not in st.session_state:
    st.session_state.latest_tts_bytes = None

# 4. 왼쪽 사이드바: 여자/남자 목소리 선택 + 대화 저장 + 기록 지우기
with st.sidebar:
    st.header("⚙️ 자비스 설정")

    voice_options = {
        "여자목소리": "ko-KR-SunHiNeural",
        "남자목소리": "ko-KR-InJoonNeural"
    }
    selected_voice_label = st.selectbox("🔊 자비스 목소리", list(voice_options.keys()))
    current_voice = voice_options[selected_voice_label]

    st.caption("🎭 현재 성격: 초등학생 찐친 반말 모드")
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
        st.session_state.latest_tts_bytes = None
        st.rerun()

# 첫 접속 시 인사 음성 한 번만 생성
if "welcomed" not in st.session_state:
    st.session_state.latest_tts_bytes = generate_audio_bytes(welcome_msg, current_voice)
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
text_prompt = st.chat_input("자비스한테 편하게 반말로 물어봐!")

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
        st.warning("야, 목소리가 잘 안 들렸어! 마이크 가까이에서 다시 말해줘!")

# 8. 진짜 친구 반말 + 끊김 없는 음성 생성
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

                # 딱딱한 존댓말 원천 차단 + 실제 초등학생 단짝 반말 예시 적용
                real_friend_prompt = (
                    "너는 초등학생 4학년 단짝 친구 '자비스'야. 친구끼리 수다 떨듯이 100% 반말만 써! "
                    "절대 금지: '~입니다', '~습니다', '~세요', '~해요', '~있어요' 같은 존댓말은 한 글자도 쓰지 마. "
                    "무조건 '~야', '~어', '~지', '~거든', '~잖아', '~해봐' 같은 완전한 반말 어미만 써야 해. "
                    "말투 예시: '우와 그거 진짜 대박이지! 쉽게 말해서 풍선이 하늘로 둥둥 뜨는 거랑 똑같은 원리야. 너도 한번 해볼래?' "
                    "어려운 한자어나 영어는 빼고 초등학생이 바로 이해할 쉬운 말로 2~3문장만 자연스럽게 이어서 말해줘. "
                    "목소리가 끊기지 않도록 문장 중간에 쉼표를 남발하지 말고, 별표나 샵 같은 특수기호는 절대 쓰지 마. 한국어 맞춤법은 정확하게 지켜줘."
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
                    st.session_state.latest_tts_bytes = generate_audio_bytes(reply_text, current_voice)
                else:
                    st.error(f"오류가 났어! (이유: {last_err})")

            except Exception as e:
                st.error(f"오류가 났어! (이유: {e})")

# 9. 전용 오디오 자리에서 최신 목소리를 끊김 없이 끝까지 재생
if st.session_state.latest_tts_bytes:
    st.audio(st.session_state.latest_tts_bytes, format="audio/mp3", autoplay=True)
