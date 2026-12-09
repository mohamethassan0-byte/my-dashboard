import time
import requests
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Live Public Dashboard", layout="wide")

CITIES = {
    "Kuala Lumpur": (3.139, 101.687),
    "Singapore": (1.352, 103.820),
    "London": (51.507, -0.128),
    "New York": (40.713, -74.006),
    "Tokyo": (35.676, 139.650),
    "Dubai": (25.205, 55.271),
}

st.title("Live Public Data Dashboard")

# ---------- Sidebar ----------
st.sidebar.header("Settings")
city = st.sidebar.selectbox("City", list(CITIES.keys()))
auto = st.sidebar.checkbox("Auto refresh", value=True)
every = st.sidebar.slider("Refresh every (seconds)", 30, 300, 60)
lat, lon = CITIES[city]


# ---------- Data loaders (cached briefly) ----------
@st.cache_data(ttl=30)
def get_weather(lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m,precipitation",
        "hourly": "temperature_2m,precipitation_probability",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "auto",
        "forecast_days": 7,
    }
    r = requests.get(url, params=params, timeout=15)
    r.raise_for_status()
    return r.json()


@st.cache_data(ttl=30)
def get_air(lat, lon):
    url = "https://air-quality-api.open-meteo.com/v1/air-quality"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "us_aqi,pm10,pm2_5",
        "hourly": "pm2_5",
        "timezone": "auto",
    }
    r = requests.get(url, params=params, timeout=15)
    r.raise_for_status()
    return r.json()


@st.cache_data(ttl=30)
def get_quakes():
    url = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"
    r = requests.get(url, timeout=15)
    r.raise_for_status()
    rows = []
    for f in r.json()["features"]:
        lon_, lat_, depth = f["geometry"]["coordinates"]
        rows.append(
            {
                "place": f["properties"]["place"],
                "magnitude": f["properties"]["mag"],
                "time": pd.to_datetime(f["properties"]["time"], unit="ms"),
                "depth_km": depth,
                "lat": lat_,
                "lon": lon_,
            }
        )
    return pd.DataFrame(rows)


# ---------- Weather section ----------
try:
    w = get_weather(lat, lon)
    cur = w["current"]
    st.subheader(f"Weather in {city}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Temperature", f"{cur['temperature_2m']} °C")
    c2.metric("Feels like", f"{cur['apparent_temperature']} °C")
    c3.metric("Humidity", f"{cur['relative_humidity_2m']} %")
    c4.metric("Wind", f"{cur['wind_speed_10m']} km/h")

    left, right = st.columns(2)
    hourly = pd.DataFrame(w["hourly"])
    hourly["time"] = pd.to_datetime(hourly["time"])
    with left:
        st.markdown("**Hourly temperature (next 7 days)**")
        st.line_chart(hourly.set_index("time")["temperature_2m"])
    with right:
        st.markdown("**Chance of rain (%)**")
        st.area_chart(hourly.set_index("time")["precipitation_probability"])

    daily = pd.DataFrame(w["daily"])
    daily["time"] = pd.to_datetime(daily["time"])
    st.markdown("**7-day forecast**")
    st.dataframe(daily.rename(columns={
        "time": "Date",
        "temperature_2m_max": "Max °C",
        "temperature_2m_min": "Min °C",
        "precipitation_sum": "Rain mm",
    }), use_container_width=True)
except Exception as e:
    st.error(f"Weather data failed: {e}")

# ---------- Air quality section ----------
try:
    a = get_air(lat, lon)
    ac = a["current"]
    st.subheader(f"Air quality in {city}")
    b1, b2, b3 = st.columns(3)
    b1.metric("US AQI", ac["us_aqi"])
    b2.metric("PM2.5", f"{ac['pm2_5']} µg/m³")
    b3.metric("PM10", f"{ac['pm10']} µg/m³")
    air_h = pd.DataFrame(a["hourly"])
    air_h["time"] = pd.to_datetime(air_h["time"])
    st.line_chart(air_h.set_index("time")["pm2_5"])
except Exception as e:
    st.error(f"Air quality data failed: {e}")

# ---------- Earthquakes section ----------
try:
    q = get_quakes()
    st.subheader("Earthquakes worldwide (magnitude 2.5+, last 24 hours)")
    d1, d2 = st.columns(2)
    d1.metric("Total quakes", len(q))
    d2.metric("Strongest", f"{q['magnitude'].max()}" if len(q) else "n/a")
    if len(q):
        st.map(q[["lat", "lon"]])
        st.dataframe(q.sort_values("time", ascending=False), use_container_width=True)
except Exception as e:
    st.error(f"Earthquake data failed: {e}")

st.caption(f"Last updated: {time.strftime('%Y-%m-%d %H:%M:%S')}")

# ---------- Auto refresh ----------
if auto:
    time.sleep(every)
    st.rerun()
