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

# 3. 혹시 튀어나오는 존댓말을 자연스러운 반말로 자동 교정하는 안전장치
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
            return None

# 5. 상태 초기화
current_voice = "ko-KR-HyunsuNeural"
welcome_msg = (
    "어 왔어? 반가워! "
    "나 네 단짝 친구 자비스야! "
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
        <div class="notranslate" translate="no"
             style="text-align: center; padding: 10px 0 25px 0;">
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

        if st.button("대화 기록 지우기", use_container_width=True):
            st.session_state.messages = [
                {"role": "assistant", "content": welcome_msg}
            ]
            st.session_state.latest_b64_audio = None
            st.rerun()

        if st.button("처음 인사 화면으로", use_container_width=True):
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

    st.caption(
        "아래 커다란 마이크 버튼을 누르고 "
        "긴 문장도 편하게 다 말한 뒤 "
        "정지 버튼을 눌러줘!"
    )
    audio_value = st.audio_input("마이크를 누르고 말하세요")

    with st.form("text_input_form", clear_on_submit=True):
        col_txt, col_send = st.columns([4, 1])
        with col_txt:
            typed_text = st.text_input(
                "질문 입력",
                placeholder="자비스한테 긴 문장도 반말로 적어봐!",
                label_visibility="collapsed",
            )
        with col_send:
            submitted = st.form_submit_button("전송", use_container_width=True)

    user_text = None

    if submitted and typed_text.strip():
        user_text = typed_text.strip()
    elif (
        audio_value is not None
        and audio_value.file_id != st.session_state.last_audio_id
    ):
        st.session_state.last_audio_id = audio_value.file_id
        with st.spinner("한국어 목소리 받아적는 중..."):
            user_text = recognize_korean_only(audio_value)
        if not user_text:
            st.warning(
                "야 목소리가 잘 안 들렸어! "
                "마이크 가까이에서 다시 말해줘!"
            )

    if user_text:
        st.session_state.messages.append(
            {"role": "user", "content": user_text}
        )
        with st.chat_message("user", avatar="🧑"):
            st.write(user_text)

        bot_avatar = jarvis_logo if jarvis_logo is not None else "🤖"
        with st.chat_message("assistant", avatar=bot_avatar):
            with st.spinner("생각 중이야..."):
                try:
                    all_models = [m.id for m in client.models.list().data]
                    banned_words = [
                        "orpheus",
                        "whisper",
                        "guard",
                        "tts",
                        "playai",
                        "canopylabs",
                        "embed",
                    ]

                    high_accuracy_korean = [
                        "llama-3.3-70b-versatile",
                        "meta-llama/llama-4-maverick-17b-128e-instruct",
                        "meta-llama/llama-4-scout-17b-16e-instruct",
                        "qwen/qwen3-32b",
                    ]

                    ordered_models = [
                        m for m in high_accuracy_korean if m in all_models
                    ]
                    remaining_models = [
                        m
                        for m in all_models
                        if m not in ordered_models
                        and not any(bad in m.lower() for bad in banned_words)
                    ]
                    chat_models = ordered_models + remaining_models

                    # 실제 한국인 찐친 말투 지시문 + 실제 대화 본보기(Few-shot)
                    real_friend_prompt = (
                        "너는 초등학생 4학년 단짝 친구 자비스야. "
                        "우리 둘은 같은 반 베프라서 무조건 편한 반말만 써! "
                        "번역투 말투나 어색한 직역 문장은 절대 쓰지 말고, "
                        "실제 한국 초등학생이 친구랑 수다 떨 때 쓰는 자연스러운 구어체로 말해줘. "
                        "어려운 한자어나 영어는 빼고 아주 쉬운 말로 설명하고, "
                        "별표나 샵 같은 특수기호는 쓰지 마."
                    )

                    # AI가 말투를 그대로 따라 하도록 모범 반말 대화 예시를 미리 주입
                    few_shot_examples = [
                        {"role": "user", "content": "안녕 자비스! 너 뭐 좋아해?"},
                        {
                            "role": "assistant",
                            "content": (
                                "야 안녕! 나는 너랑 이렇게 수다 떨면서 "
                                "신기한 이야기 알려주는 게 제일 좋아! "
                                "오늘은 무슨 재밌는 얘기 해볼까?"
                            ),
                        },
                        {"role": "user", "content": "하늘은 왜 파란색이야?"},
                        {
                            "role": "assistant",
                            "content": (
                                "우와 그거 진짜 신기하지! "
                                "햇빛에는 여러 가지 색깔이 숨어 있는데, "
                                "하늘을 지나오면서 파란색 빛이 사방으로 퍼져서 "
                                "우리 눈에 파랗게 보이는 거야!"
                            ),
                        },
                    ]

                    api_messages = (
                        [{"role": "system", "content": real_friend_prompt}]
                        + few_shot_examples
                        + st.session_state.messages[-8:]
                    )

                    reply_text = None
                    last_err = None

                    for model_name in chat_models[:5]:
                        try:
                            completion = client.chat.completions.create(
                                model=model_name,
                                messages=api_messages,
                                temperature=0.6,
                                max_tokens=1024,
                            )
                            raw_reply = completion.choices[0].message.content
                            if raw_reply:
                                reply_text = force_banmal(raw_reply)
                                break
                        except Exception as e:
                            last_err = e
                            continue

                    if reply_text:
                        st.write(reply_text)
                        st.session_state.messages.append(
                            {"role": "assistant", "content": reply_text}
                        )
                        st.session_state.latest_b64_audio = (
                            generate_audio_base64(reply_text, current_voice)
                        )
                    else:
                        st.error(f"오류가 났어! (이유: {last_err})")

                except Exception as e:
                    st.error(f"오류가 났어! (이유: {e})")

    if st.session_state.latest_b64_audio:
        play_smooth_audio(st.session_state.latest_b64_audio)
