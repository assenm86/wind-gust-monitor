import os
import time
import urllib.request
import json

LATITUDE = 42.5793            # Westford, MA
LONGITUDE = -71.4378
SUSTAINED_LIMIT_MPH = 15.0    # Triggers if sustained wind > 15 mph
GUST_LIMIT_MPH = 25.0         # Triggers if gusts > 25 mph
BUFFER_MPH = 2.0              # Must drop 2 mph below limits to reset during the day
STATE_FILE = "wind_state.txt"
OVERNIGHT_GAP_SECONDS = 7200  # 2 hours (resets automatically after 12:30 AM - 8:00 AM pause)

WEBHOOK_URL = os.environ.get("WEBHOOK_URL", "")

API_HOST = "api." + "open-meteo.com"
API_URL = (
    f"https://{API_HOST}/v1/forecast?"
    f"latitude={LATITUDE}&longitude={LONGITUDE}"
    f"&current=wind_speed_10m,wind_gusts_10m&wind_speed_unit=mph"
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

def trigger_webhook(url):
    if not url:
        print("Webhook URL missing.")
        return
    req = urllib.request.Request(url, headers=HEADERS, method="GET")
    with urllib.request.urlopen(req, timeout=10) as response:
        print(f"Webhook triggered! Status: {response.status}")

def get_previous_state():
    if not os.path.exists(STATE_FILE):
        return False
    with open(STATE_FILE, "r") as f:
        parts = f.read().strip().split(",")
        if len(parts) == 2:
            state, saved_time = parts[0], float(parts[1])
            if (time.time() - saved_time) > OVERNIGHT_GAP_SECONDS:
                print("Overnight gap detected (>2 hrs): Resetting state to CALM for morning start.")
                return False
            return state == "WINDY"
    return False

def save_state(is_windy):
    state_str = "WINDY" if is_windy else "CALM"
    with open(STATE_FILE, "w") as f:
        f.write(f"{state_str},{int(time.time())}")

def main():
    print(f"Fetching weather from: {API_URL}")
    req = urllib.request.Request(API_URL, headers=HEADERS, method="GET")
    with urllib.request.urlopen(req, timeout=10) as response:
        raw_text = response.read().decode()
        if not raw_text.strip():
            raise ValueError(f"Empty response from server (HTTP {response.status})")
        data = json.loads(raw_text)
        current = data.get("current", {})
        speed = current.get("wind_speed_10m", 0)
        gusts = current.get("wind_gusts_10m", 0)

    print(f"Westford Wind: {speed} mph | Gusts: {gusts} mph")
    was_windy = get_previous_state()

    high_wind = (speed > SUSTAINED_LIMIT_MPH) or (gusts > GUST_LIMIT_MPH)
    calm_wind = (speed <= (SUSTAINED_LIMIT_MPH - BUFFER_MPH)) and (gusts <= (GUST_LIMIT_MPH - BUFFER_MPH))

    if high_wind and not was_windy:
        print("ALERT: Wind threshold exceeded! Triggering shut-off webhook...")
        trigger_webhook(WEBHOOK_URL)
        is_windy = True
    elif calm_wind and was_windy:
        print("CLEAR: Wind calmed down. Resetting state.")
        is_windy = False
    else:
        is_windy = was_windy
        print(f"No action needed. Current state: {'WINDY' if is_windy else 'CALM'}")

    save_state(is_windy)

if __name__ == "__main__":
    main()
