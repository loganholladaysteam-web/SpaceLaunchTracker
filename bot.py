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

# --- Fetch upcoming launches ---
def get_upcoming_launches():
    url = "https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=10&status=1"
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    return response.json().get("results", [])

# --- Load posted launch IDs to avoid duplicate tweets ---
def load_posted():
    if os.path.exists("posted.json"):
        with open("posted.json") as f:
            return set(json.load(f))
    return set()

def save_posted(posted):
    with open("posted.json", "w") as f:
        json.dump(list(posted), f)

# --- Format the tweet ---
def format_tweet(launch, label):
    name = launch.get("name", "Unknown Mission")
    rocket = launch.get("rocket", {}).get("configuration", {}).get("name", "")
    pad = launch.get("pad", {}).get("name", "")
    location = launch.get("pad", {}).get("location", {}).get("name", "")
    url = launch.get("url", "")

    lines = [
        f"🚀 Launch Alert — {label}",
        f"",
        f"Mission: {name}",
    ]
    if rocket:
        lines.append(f"Rocket: {rocket}")
    if pad:
        lines.append(f"Pad: {pad}")
    if location:
        lines.append(f"Location: {location}")
    lines.append(f"")
    lines.append(f"More info: {url}")

    tweet = "\n".join(lines)
    return tweet[:280]  # Twitter character limit

# --- Main logic ---
def run():
    now = datetime.now(timezone.utc)
    launches = get_upcoming_launches()
    posted = load_posted()

    for launch in launches:
        launch_id = launch.get("id")
        net = launch.get("net")  # NET = No Earlier Than (launch time)

        if not net or not launch_id:
            continue

        launch_time = datetime.fromisoformat(net.replace("Z", "+00:00"))
        diff = launch_time - now
        hours = diff.total_seconds() / 3600

        # Define alert windows
        alerts = [
            (24, "T-24 Hours"),
            (1, "T-1 Hour"),
            (10/60, "T-10 Minutes"),
        ]

        for window_hours, label in alerts:
            key = f"{launch_id}_{label}"
            # Alert if we're within a 1-hour window of the alert time
            target = launch_time - timedelta(hours=window_hours)
            time_to_target = abs((now - target).total_seconds())

            if time_to_target < 3600 and key not in posted:
                tweet = format_tweet(launch, label)
                try:
                    client.create_tweet(text=tweet)
                    print(f"Posted: {key}")
                    posted.add(key)
                except Exception as e:
                    print(f"Failed to post {key}: {e}")

    save_posted(posted)

if __name__ == "__main__":
    run()
