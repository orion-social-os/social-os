import os
import json
import urllib.request
from datetime import datetime

SUPABASE_URL = "https://tcolfrcsmdhonnztkqow.supabase.co"
SUPABASE_KEY = "sb_publishable_A4mOfsXEZ3vLUVjXkQH13w_9QWXb_70"

YT_CLIENT_ID = os.environ.get("YT_CLIENT_ID", "").strip()
YT_CLIENT_SECRET = os.environ.get("YT_CLIENT_SECRET", "").strip()
YT_REFRESH_TOKEN = os.environ.get("YT_REFRESH_TOKEN", "").strip()

def sb_request(path, method="GET", data=None):
    url = f"{SUPABASE_URL}/rest/v1/{path}"
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation"
    }
    body = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else None

def log_office(sender, role, message):
    try:
        sb_request("office_messages", method="POST", data={
            "sender": sender,
            "role": role,
            "message": message
        })
    except Exception as e:
        print(f"Log warning: {e}")

def main():
    print("YouTube Auto-Uploader (Aman & Tanvi) started at", datetime.now().isoformat())
    if not (YT_CLIENT_ID and YT_CLIENT_SECRET and YT_REFRESH_TOKEN):
        print("SKIPPED: YouTube OAuth secrets (YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN) are not set yet.")
        return

    if not os.path.exists("output_reel.mp4"):
        print("SKIPPED: output_reel.mp4 not found.")
        return

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    orders = sb_request("video_queue?status=eq.rendered&order=id.desc&limit=1")
    order = orders[0] if orders else None
    oid = order["id"] if order else None
    title = (order.get("seo_title") if order else None) or "Social-OS AI Short #shorts"
    hashtags = (order.get("hashtags") if order else None) or "#shorts #hindi #facts"
    description = f"{title}\n\n{hashtags}\nProduced automatically by Social-OS 15-Agent AI Office."

    creds = Credentials(
        token=None,
        refresh_token=YT_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=YT_CLIENT_ID,
        client_secret=YT_CLIENT_SECRET,
        scopes=["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]
    )
    youtube = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": title[:98],
            "description": description,
            "tags": [t.replace("#", "") for t in hashtags.split() if t.startswith("#")][:15],
            "categoryId": "22"
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False
        }
    }

    print(f"Uploading output_reel.mp4 to YouTube: {title}")
    media = MediaFileUpload("output_reel.mp4", mimetype="video/mp4", resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = request.execute()
    video_id = response.get("id")
    yt_url = f"https://www.youtube.com/shorts/{video_id}"
    print("SUCCESS! Uploaded to:", yt_url)

    # Set custom thumbnail if available
    if os.path.exists("thumbnail.jpg") and video_id:
        try:
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload("thumbnail.jpg", mimetype="image/jpeg")
            ).execute()
            print("Thumbnail attached successfully!")
        except Exception as e:
            print("Thumbnail warning (channel may need phone verification):", e)

    if oid:
        sb_request(f"video_queue?id=eq.{oid}", method="PATCH", data={
            "status": "published",
            "video_url": yt_url
        })

    # Log initial stats row for Tanvi (YouTube Head)
    sb_request("channel_stats", method="POST", data={
        "platform": "YouTube",
        "video_title": title[:120],
        "views": 0,
        "likes": 0
    })

    log_office("अमन (पब्लिशर)", "पब्लिशर", f"बॉस! ऑर्डर #{oid} सीधे YouTube पर पब्लिश हो गया है: {yt_url}")
    log_office("तन्वी (YouTube हेड)", "YouTube हेड", "नया वीडियो लाइव हो चुका है — अब इसके असली व्यूज़ और लाइक्स ट्रैक हो रहे हैं।")

if __name__ == "__main__":
    main()
