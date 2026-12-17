# 실시간 한국 시각 + 용인시 수지구 동천동 실제 날씨·기온 가져오기 (2중 백업)
def get_real_weather():
    # 5분 동안만 성공한 날씨 데이터 캐싱 (실패 시 캐싱 안 함)
    now_ts = time.time()
    cached = st.session_state.get("weather_cache")
    if cached and (now_ts - cached["ts"] < 300):
        return cached["text"]

    # 1순위: wttr.in (매우 빠르고 Streamlit Cloud에서 잘 열림)
    try:
        url1 = "https://wttr.in/Yongin?format=j1"
        req1 = urllib.request.Request(url1, headers={"User-Agent": "curl/7.68.0"})
        with urllib.request.urlopen(req1, timeout=6) as res:
            d = json.loads(res.read().decode("utf-8"))
        cur = d["current_condition"][0]
        w = d["weather"][0]
        desc = cur["lang_ko"][0]["value"] if cur.get("lang_ko") else cur["weatherDesc"][0]["value"]
        txt = (
            f"지역: 용인시 수지구 동천동 | 현재 기온: {cur['temp_C']}°C "
            f"(체감 {cur['FeelsLikeC']}°C) | 날씨: {desc} | "
            f"오늘 최저 {w['mintempC']}°C / 최고 {w['maxtempC']}°C"
        )
        st.session_state["weather_cache"] = {"ts": now_ts, "text": txt}
        return txt
    except Exception:
        pass

    # 2순위: Open-Meteo (백업)
    try:
        url2 = (
            "https://api.open-meteo.com/v1/forecast"
            "?latitude=37.338&longitude=127.099"
            "&current=temperature_2m,apparent_temperature,weather_code"
            "&daily=temperature_2m_max,temperature_2m_min"
            "&timezone=Asia%2FSeoul"
        )
        wmap = {
            0: "맑음", 1: "대체로 맑음", 2: "구름 조금", 3: "흐림",
            45: "안개", 48: "짙은 안개", 51: "가벼운 이슬비", 53: "이슬비",
            61: "약한 비", 63: "비", 65: "강한 비",
            71: "약한 눈", 73: "눈", 75: "강한 눈", 95: "천둥번개",
        }
        req2 = urllib.request.Request(url2, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req2, timeout=8) as res:
            data = json.loads(res.read().decode("utf-8"))
        cur = data["current"]
        daily = data["daily"]
        cond = wmap.get(cur.get("weather_code", 0), "흐림")
        txt = (
            f"지역: 용인시 수지구 동천동 | 현재 기온: {cur['temperature_2m']}°C "
            f"(체감 {cur['apparent_temperature']}°C) | 날씨: {cond} | "
            f"오늘 최저 {daily['temperature_2m_min'][0]}°C / 최고 {daily['temperature_2m_max'][0]}°C"
        )
        st.session_state["weather_cache"] = {"ts": now_ts, "text": txt}
        return txt
    except Exception as e:
        return f"날씨 연결 지연 ({type(e).__name__})"
