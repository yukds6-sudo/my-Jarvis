if user_text:
        add_msg("user", user_text)
        with chat_box:
            with st.chat_message("user", avatar="🧑"):
                st.write(user_text)
            with st.chat_message("assistant", avatar=logo or "🤖"):
                box = st.empty()
                box.info("생각 중이야... 잠시만!")
                try:
                    real_weather = get_real_weather()
                    kst_now = get_kst_now()
                    speaker_rule = SPEAKER_RULES[st.session_state.speaker_name]
                    c_rule = (
                        "제어권 ON: 유튜브, 네이버, 지도, 전화, 문자, 음악, 날씨, 뉴스 실행 요청 시 "
                        "대답 끝에 [ACTION:종류|검색어] 붙여줘(종류: youtube,naver,map,call,sms,music,weather,news)."
                        if st.session_state.ctrl
                        else "제어권 OFF: 폰 조작 요청 시 위에서 제어권 허용 버튼을 켜달라고 말해."
                    )
                    sys_p = (
                        f"너는 성현님이 직접 만든 똑똑한 가족 AI 비서 '자비스'야. "
                        f"[현재 시각] {kst_now}\n[실시간 실제 날씨 정보] {real_weather}\n"
                        f"날씨나 기온, 시간을 물어보면 반드시 위 정확한 숫자만 말해. "
                        f"[대화 상대 및 말투 규칙] {speaker_rule} "
                        f"'추리', '탐정', '레이더', '촉으로는' 같은 뻔한 말투는 금지. "
                        f"누가 만들었냐고 물으면 성현님이 직접 코딩해서 만들었다고 말해. "
                        f"{c_rule}\n[성현님 정보]\n{my_profile}"
                    )
                    msgs = [{"role": "system", "content": sys_p}] + st.session_state.messages[-6:]
                    reply, err = None, None
                    for mn in ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"] + get_groq_models(client)[:2]:
                        try:
                            res = client.chat.completions.create(
                                model=mn, messages=msgs, temperature=0.5, max_tokens=512, timeout=15
                            )
                            if res.choices and res.choices[0].message.content:
                                reply = res.choices[0].message.content
                                break
                        except Exception as e:
                            err = e
                    if reply:
                        am = re.search(r"\[ACTION:([a-zA-Z]+)\|?(.*?)\]", reply)
                        clean = re.sub(r"\[ACTION:.*?\]", "", reply).strip()
                        if is_banmal:
                            clean = to_banmal(clean)
                        if not clean:
                            clean = "음... 다시 한 번 말해줄래?" if is_banmal else "죄송합니다, 다시 말씀해 주시겠어요?"
                        st.session_state.action = get_action(am.group(1).lower(), am.group(2).strip()) if (am and st.session_state.ctrl) else None
                        box.write(clean)
                        add_msg("assistant", clean)
                        st.session_state.b64_audio = make_audio(clean, voice_id)
                        if st.session_state.action:
                            st.rerun()
                    else:
                        err_msg = f"앗, 대답을 가져오지 못했어! 오류 내용: {err}"
                        box.error(err_msg)
                        add_msg("assistant", err_msg)
                except Exception as e:
                    err_msg = f"오류가 생겼어: {e}"
                    box.error(err_msg)
                    add_msg("assistant", err_msg)

    play_audio(st.session_state.b64_audio)
