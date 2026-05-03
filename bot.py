import os
import json
import requests
import tweepy
from datetime import datetime, timezone, timedelta

# --- Twitter/X setup ---
client = tweepy.Client(
    consumer_key=os.environ["TWITTER_API_KEY"],
    consumer_secret=os.environ["TWITTER_API_SECRET"],
    access_token=os.environ["TWITTER_ACCESS_TOKEN"],
    access_token_secret=os.environ["TWITTER_ACCESS_SECRET"],
)

BASE_URL = "https://fdo.rocketlaunch.live/json/launches"

# --- Fetch next 5 upcoming launches ---
def get_upcoming_launches():
    response = requests.get(f"{BASE_URL}/next/5", timeout=10)
    response.raise_for_status()
    return response.json().get("result", [])

# --- Fetch recently completed launches ---
def get_recent_launches():
    response = requests.get(f"{BASE_URL}?after_date=2020-01-01&limit=5", timeout=10)
    response.raise_for_status()
    data = response.json().get("result", [])
    # Filter to only completed launches
    return [l for l in data if l.get("result") is not None]

# --- Load posted IDs ---
def load_posted():
    if os.path.exists("posted.json"):
        with open("posted.json") as f:
            return set(json.load(f))
    return set()

def save_posted(posted):
    with open("posted.json", "w") as f:
        json.dump(list(posted), f)

# --- Format upcoming alert tweet ---
def format_upcoming_tweet(launch, label):
    name = launch.get("name", "Unknown Mission")
    vehicle = launch.get("vehicle", {}).get("name", "")
    pad = launch.get("pad", {}).get("name", "")
    location = launch.get("pad", {}).get("location", {}).get("name", "")
    provider = launch.get("provider", {}).get("name", "")

    lines = [
        f"🚀 Launch Alert — {label}",
        "",
        f"Mission: {name}",
    ]
    if provider:
        lines.append(f"Provider: {provider}")
    if vehicle:
        lines.append(f"Rocket: {vehicle}")
    if pad:
        lines.append(f"Pad: {pad}")
    if location:
        lines.append(f"Location: {location}")
    lines.append("")
    lines.append("Data by RocketLaunch.Live")

    return "\n".join(lines)[:280]

# --- Format result tweet ---
def format_result_tweet(launch):
    name = launch.get("name", "Unknown Mission")
    vehicle = launch.get("vehicle", {}).get("name", "")
    provider = launch.get("provider", {}).get("name", "")
    result = launch.get("result")

    if result == 1:
        status = "✅ Successful launch!"
        emoji = "🎉"
    elif result == 0:
        status = "❌ Launch failed."
        emoji = "😔"
    else:
        status = "⚠️ Partial success."
        emoji = "⚠️"

    lines = [
        f"{emoji} Launch Result",
        "",
        f"Mission: {name}",
    ]
    if provider:
        lines.append(f"Provider: {provider}")
    if vehicle:
        lines.append(f"Rocket: {vehicle}")
    lines.append("")
    lines.append(status)
    lines.append("")
    lines.append("Data by RocketLaunch.Live")

    return "\n".join(lines)[:280]

# --- Test mode ---
def run_test():
    tweet = (
        "🚀 Launch Alert — TEST\n"
        "\n"
        "Mission: Test Launch\n"
        "Provider: Test Space Co.\n"
        "Rocket: Test Rocket 9\n"
        "Pad: Launch Complex 0\n"
        "Location: Earth\n"
        "\n"
        "This is a test of the Space Launch Bot ✅\n"
        "Data by RocketLaunch.Live"
    )
    try:
        client.create_tweet(text=tweet)
        print("Test tweet posted successfully!")
    except Exception as e:
        print(f"Failed to post test tweet: {e}")

# --- Main logic ---
def run():
    now = datetime.now(timezone.utc)
    posted = load_posted()

    # --- Upcoming launch alerts ---
    launches = get_upcoming_launches()
    for launch in launches:
        launch_id = str(launch.get("id"))
        win_open = launch.get("win_open")

        if not win_open or not launch_id:
            continue

        try:
            launch_time = datetime.fromisoformat(win_open.replace("Z", "+00:00"))
        except Exception:
            continue

        alerts = [
            (48, "T-48 Hours"),
            (24, "T-24 Hours"),
            (1,  "T-1 Hour"),
            (10/60, "T-10 Minutes"),
        ]

        for window_hours, label in alerts:
            key = f"{launch_id}_{label}"
            target = launch_time - timedelta(hours=window_hours)
            time_to_target = abs((now - target).total_seconds())

            if time_to_target < 3600 and key not in posted:
                tweet = format_upcoming_tweet(launch, label)
                try:
                    client.create_tweet(text=tweet)
                    print(f"Posted upcoming: {key}")
                    posted.add(key)
                except Exception as e:
                    print(f"Failed to post {key}: {e}")

    # --- Launch result tweets ---
    try:
        recent = get_recent_launches()
        for launch in recent:
            launch_id = str(launch.get("id"))
            key = f"{launch_id}_result"

            if key not in posted:
                tweet = format_result_tweet(launch)
                try:
                    client.create_tweet(text=tweet)
                    print(f"Posted result: {key}")
                    posted.add(key)
                except Exception as e:
                    print(f"Failed to post result {key}: {e}")
    except Exception as e:
        print(f"Could not fetch recent launches: {e}")

    save_posted(posted)

if __name__ == "__main__":
    test_mode = os.environ.get("TEST_MODE", "false").lower() == "true"
    if test_mode:
        run_test()
    else:
        run()
