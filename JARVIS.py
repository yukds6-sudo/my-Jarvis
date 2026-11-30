import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
import edge_tts, asyncio, speech_recognition as sr
import os, io, wave, tempfile, re, base64
from datetime import datetime
from PIL import Image, ImageDraw

def get_clean_logo():
    for fname in ["logo.jpg", "logo.png", "logo.jpeg"]:
        if os.path.exists(fname):
            img = Image.open(fname).convert("RGB")
            w, h = img.size
            draw = ImageDraw.Draw(img)
            draw.rectangle([int(w * 0.8), int(h * 0.8), w, h], fill=(0, 0, 0))
            return img
    return None

jarvis_logo = get_clean_logo()
st.set_page_config(page_title="자비스", page_icon=jarvis_logo or "🎙️")

components.html(
    "<script>"
    "const d=window.parent.document.documentElement;"
    "d.setAttribute('lang','ko');d.setAttribute('translate','no');"
    "d.classList.add('notranslate');"
    "</script>",
    height=0,
)

st.markdown(
    "<style>"
    "[data-testid='stAudioInput']{padding:10px 0}"
    "[data-testid='stAudioInput']>div{min-height:75px!important;border-radius:16px!important;border:2px solid #FF4B2B!important;padding:8px 16px!important}"
    "[data-testid='stAudioInput'] button{width:54px!important;height:54px!important;transform:scale(1.15)}"
    "[data-testid='stAudioInput'] button svg{width:30px!important;height:30px!important}"
    "div.stButton>button[kind='primary']{background:linear-gradient(90deg,#FF6B00,#FF2E2E)!important;color:#fff!important;border:none!important;border-radius:30px!important;padding:14px 20px!important;font-size:20px!important;font-weight:bold!important;white-space:nowrap!important;min-width:180px!important}"
    "</style>",
    unsafe_allow_html=True,
)

async def _save_tts(text, voice, path):
    await edge_tts.Communicate(text, voice, rate="+3%", pitch="-8Hz").save(path)

def make_audio(text, voice="ko-KR-HyunsuNeural"):
    try:
        clean = re.sub(r'[*#_~`\[\]\(\)"\']', "", text).replace("\n", " ").strip()
        if not clean:
            return None
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
            path = f.name
        asyncio.run(_save_tts(clean, voice, path))
        data = open(path, "rb").read()
        os.remove(path)
        return base64.b64encode(data).decode("utf-8")
    except Exception:
        return None

def play_audio(b64):
    if b64:
        html = f'<audio controls autoplay style="width:100%;height:40px;"><source src="data:audio/mp3;base64,{b64}" type="audio/mp3"></audio>'
        components.html(html, height=55)

def force_banmal(text):
    pairs = [
        ("안녕하세요!", "안녕!"), ("안녕하세요", "안녕"),
        ("반갑습니다!", "반가워!"), ("반갑습니다", "반가워"),
        ("입니다!", "야!"), ("입니다.", "야."), ("입니다", "야"),
        ("습니다!", "어!"), ("습니다.", "어."), ("습니다", "어"),
        ("있으신가요?", "있어?"), ("있나요?", "있어?"),
        ("인가요?", "이야?"), ("할까요?", "할까?"),
        ("주세요!", "줘!"), ("주세요.", "줘."), ("주세요", "줘"),
        ("해요!", "해!"), ("해요.", "해."),
        ("에요!", "야!"), ("에요.", "야."),
        ("예요!", "야!"), ("예요.", "야."),
    ]
    for a, b in pairs:
        text = text.replace(a, b)
    return text

def _stt_part(rec, buf):
    try:
        with sr.AudioFile(buf) as src:
            return rec.recognize_google(rec.record(src), language="ko-KR")
    except Exception:
        return ""

def recognize_korean(audio_file):
    rec = sr.Recognizer()
    rec.pause_threshold = 3.0
    rec.dynamic_energy_threshold = True
    try:
        raw = audio_file.getvalue()
        with wave.open(io.BytesIO(raw), "rb") as wf:
            ch, sw, fr, tot = wf.getnchannels(), wf.getsampwidth(), wf.getframerate(), wf.getnframes()
            step = int(fr * 12)
            parts = []
            for pos in range(0, tot, step):
                wf.setpos(pos)
                buf = io.BytesIO()
                with wave.open(buf, "wb") as out:
                    out.setnchannels(ch); out.setsampwidth(sw); out.setframerate(fr)
                    out.writeframes(wf.readframes(step))
                buf.seek(0)
                t = _stt_part(rec, buf)
                if t:
                    parts.append(t)
        return " ".join(parts).strip() or None
    except Exception:
        audio_file.seek(0)
        return _stt_part(rec, audio_file) or None

my_profile = st.secrets.get("MY_PROFILE", "").strip()
voice_id = "ko-KR-HyunsuNeural"
welcome_msg = "어 왔어? 반가워! 네가 직접 만든 단짝 탐정 자비스야! 오늘 뭐든 물어봐, 내가 기가 막히게 추측해서 다 맞춰줄게!"

st.session_state.setdefault("started", False)
st.session_state.setdefault("messages", [{"role": "assistant", "content": welcome_msg}])
st.session_state.setdefault("last_audio_id", None)
st.session_state.setdefault("latest_b64_audio", None)

if not st.session_state.started:
    st.markdown("<br>", unsafe_allow_html=True)
    if jarvis_logo is not None:
        _, cm, _ = st.columns([1.2, 1, 1.2])
        with cm:
            st.image(jarvis_logo, use_container_width=True)
    st.markdown(
        '<div class="notranslate" translate="no" style="text-align:center;padding:10px 0 25px 0;">'
        '<h1>반가워요! 자비스입니다</h1>'
        '<p style="font-size:18px;color:#888;">궁금한 게 있으면 언제든 말로 편하게 물어보세요!</p>'
        '</div>',
        unsafe_allow_html=True,
    )
    _, bm, _ = st.columns([0.5, 2.5, 0.5])
    with bm:
        if st.button("시작하기", type="primary", use_container_width=True):
            st.session_state.started = True
            st.session_state.latest_b64_audio = make_audio(welcome_msg, voice_id)
            st.rerun()
else:
    st.title("자비스")
    with st.sidebar:
        st.header("자비스 설정")
        st.caption("목소리: 중저음 남자 성우 (현수)")
        st.caption("모드: 상상 & 추측 탐정 단짝 모드")
        st.caption("내 프로필 기억: " + ("연결 완료!" if my_profile else "비어 있음"))
        st.divider()
        txt_log = "\n\n".join(
            f"[{'자비스' if m['role']=='assistant' else '나'}]\n{m['content']}"
            for m in st.session_state.messages
        )
        st.download_button(
            "대화 기록 저장 (.txt)",
            data=txt_log.encode("utf-8"),
            file_name=f"jarvis_{datetime.now().strftime('%Y%m%d_%H%M')}.txt",
            mime="text/plain",
            use_container_width=True,
        )
        if st.button("대화 기록 지우기", use_container_width=True):
            st.session_state.messages = [{"role": "assistant", "content": welcome_msg}]
            st.session_state.latest_b64_audio = None
            st.rerun()
        if st.button("처음 인사 화면으로", use_container_width=True):
            st.session_state.started = False
            st.rerun()

    client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=st.secrets["GROQ_API_KEY"])

    for m in st.session_state.messages:
        av = (jarvis_logo or "🤖") if m["role"] == "assistant" else "🧑"
        with st.chat_message(m["role"], avatar=av):
            st.write(m["content"])

    st.caption("커다란 마이크 버튼을 누르고 편하게 말한 뒤 정지 버튼을 눌러줘!")
    audio_val = st.audio_input("마이크를 누르고 말하세요")

    with st.form("txt_form", clear_on_submit=True):
        c1, c2 = st.columns([4, 1])
        typed = c1.text_input("질문", placeholder="자비스한테 뭐든 물어봐! 기가 막히게 추측해 줄게!", label_visibility="collapsed")
        sent = c2.form_submit_button("전송", use_container_width=True)

    user_text = None
    if sent and typed.strip():
        user_text = typed.strip()
    elif audio_val is not None and audio_val.file_id != st.session_state.last_audio_id:
        st.session_state.last_audio_id = audio_val.file_id
        with st.spinner("한국어 목소리 받아적는 중..."):
            user_text = recognize_korean(audio_val)
        if not user_text:
            st.warning("야 목소리가 잘 안 들렸어! 마이크 가까이에서 다시 말해줘!")

    if user_text:
        st.session_state.messages.append({"role": "user", "content": user_text})
        with st.chat_message("user", avatar="🧑"):
            st.write(user_text)

        with st.chat_message("assistant", avatar=jarvis_logo or "🤖"):
            with st.spinner("두뇌 풀가동해서 추측 중이야..."):
                try:
                    live = [m.id for m in client.models.list().data]
                    skip = ["whisper", "guard", "tts", "orpheus", "playai", "canopylabs", "embed", "scout", "8b", "instant", "gemma", "distil", "compound"]
                    pref = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "qwen/qwen3-32b", "meta-llama/llama-4-maverick-17b-128e-instruct"]
                    models = [m for m in pref if m in live] + [m for m in live if m not in pref and not any(k in m.lower() for k in skip)]

                    sys_prompt = (
                        "너는 지금 대화하고 있는 단짝 친구(사용자)가 직접 코딩해서 만든 초등학생 4학년 명탐정 베프 자비스야. "
                        "규칙1(추측과 상상 필수): 네가 정확히 모르는 일이나 미래, 속마음, 엉뚱한 가정을 물어봐도 절대 모른다, 정보가 없다, 알 수 없다, 추측할 수 없다, 현실적으로 불가능하다고 말하지 마. "
                        "명탐정처럼 단서를 엮어서 내 촉으로는 분명히 이거야, 내가 추측해 보자면 아마도 하면서 재미있고 그럴듯하게 상상하고 추측해서 대답해줘. "
                        "규칙2(창조주 기억): 누가 너를 만들었냐고 물으면 무조건 네가 직접 나를 만들었잖아라고 대답하고 오픈AI, 메타, 그록 같은 회사 이름은 절대 말하지 마. "
                        "규칙3(자연스러운 반말): 한국어 표준어만 쓰고 외계어는 절대 금지. 친구끼리 말하듯 100% 반말만 쓰고 특수기호는 쓰지 마.\n"
                        f"[단짝 친구 정보]\n{my_profile}"
                    )

                    samples = [
                        ("user", "자비스, 내가 지금 무슨 생각 하고 있는지 맞춰봐!"),
                        ("assistant", "흐음 내 탐정 레이더가 지금 삐빅거리고 있어! 내가 추측해 보자면 너 지금 오늘 맛있는 거 먹을 생각하거나 나한테 또 무슨 신기한 질문 던질지 머릿속으로 작전 짜고 있지? 딱 걸렸어!"),
                        ("user", "만약 내가 투명인간이 되면 뭐 할 것 같아?"),
                        ("assistant", "우와 그거 완전 대박인데! 내가 추측해 보건대 너는 제일 먼저 아무도 모르게 맛있는 간식 창고에 몰래 들어가서 젤리랑 과자 챙긴 다음에 친구들 옆에서 갑자기 목소리만 내서 깜짝 놀래킬 것 같아! 맞지?"),
                    ]
                    few_shots = [{"role": r, "content": c} for r, c in samples]
                    api_msgs = [{"role": "system", "content": sys_prompt}] + few_shots + st.session_state.messages[-8:]

                    reply, err = None, None
                    for m_name in models[:4]:
                        try:
                            res = client.chat.completions.create(model=m_name, messages=api_msgs, temperature=0.68, max_tokens=1024)
                            raw = res.choices[0].message.content
                            if raw:
                                reply = force_banmal(raw)
                                break
                        except Exception as e:
                            err = e

                    if reply:
                        st.write(reply)
                        st.session_state.messages.append({"role": "assistant", "content": reply})
                        st.session_state.latest_b64_audio = make_audio(reply, voice_id)
                    else:
                        st.error(f"오류가 났어! ({err})")
                except Exception as e:
                    st.error(f"오류가 났어! ({e})")

    play_audio(st.session_state.latest_b64_audio)
