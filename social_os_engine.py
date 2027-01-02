import os
import json
import time
import urllib.request
import urllib.error
from datetime import datetime

SUPABASE_URL = "https://tcolfrcsmdhonnztkqow.supabase.co"
SUPABASE_KEY = "sb_publishable_A4mOfsXEZ3vLUVjXkQH13w_9QWXb_70"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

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

def call_gemini(prompt):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY environment variable is missing.")

    models = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-2.5-flash"]
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    last_err = ""

    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
        for attempt in range(2):
            try:
                print(f"Trying {model} (attempt {attempt + 1})...")
                req = urllib.request.Request(
                    url,
                    data=data_bytes,
                    headers={"Content-Type": "application/json"},
                    method="POST"
                )
                with urllib.request.urlopen(req, timeout=45) as resp:
                    out = json.loads(resp.read().decode("utf-8"))
                    text = out["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(text)
            except urllib.error.HTTPError as e:
                last_err = f"{model} HTTP {e.code}: {e.reason}"
                print("Warning:", last_err)
                time.sleep(3)
            except Exception as e:
                last_err = f"{model}: {str(e)}"
                print("Warning:", last_err)
                time.sleep(2)

    raise RuntimeError(f"All models failed. Last error: {last_err}")

def log_office(sender, role, message):
    try:
        sb_request("office_messages", method="POST", data={
            "sender": sender,
            "role": role,
            "message": message
        })
    except Exception as e:
        print(f"Log warning ({sender}): {e}")

def run_pipeline():
    print("Social-OS 12-Agent Engine started at", datetime.now().isoformat())
    pending = sb_request("video_queue?status=in.(pending,failed)&order=id.asc&limit=1")
    if not pending:
        print("No pending/failed video orders in queue.")
        return

    order = pending[0]
    oid = order["id"]
    topic = order["topic"]
    print(f"Processing Order #{oid}: {topic}")

    sb_request(f"video_queue?id=eq.{oid}", method="PATCH", data={"status": "processing"})
    log_office("आर्यन (CEO / मैनेजर)", "CEO / मैनेजर", f"ऑर्डर #{oid} शुरू हो गया है: '{topic}'। पूरी 12-एजेंट टीम अपने-अपने हिस्से पर काम कर रही है।")

    prompt = f"""
Tum Social-OS ki 12-agent video production team ho.
Order Topic: "{topic}"

Har agent ke liye niche diya gaya exact JSON banao (shuddh Hindi Devnagari me):
{{
  "hook": "Kabir ka pehle 3 second ka dumdaar hook",
  "script": "Neha ki 55-60 second ki POORI, romanchak aur detail script (clean Hindi Devnagari) — jisme topic ko shuru se aakhir tak POORA detail me samjhaya gaya ho (koi baat adhoori na chhode, kam se kam 140-160 shabd), aur bilkul end me Like, Subscribe karne ko bole aur darshakon se ek sawal pooche",
  "visual_prompts": ["Rohan ke 5 alag-alag detailed cinematic English image prompts"],
  "thumbnail_text": "Priya ka clickable thumbnail text (3-5 words Hindi)",
  "edit_plan": "Sameer ke cut/zoom instructions",
  "voice_bgm": "Anjali ka voice tone aur BGM suggestion",
  "subtitle_theme": "Rahul ka caption color/style",
  "seo_title": "Karan ka viral YouTube Shorts title",
  "hashtags": "#shorts #facts #hindi (5-7 hashtags)",
  "qa_status": "Diya ka short check note (APPROVED)",
  "publish_note": "Aman ka best upload time suggestion"
}}
"""
    try:
        result = call_gemini(prompt)
        if isinstance(result, list) and len(result) > 0:
            result = result[0]
        sb_request(f"video_queue?id=eq.{oid}", method="PATCH", data={
            "hook": result.get("hook", ""),
            "script": result.get("script", ""),
            "seo_title": result.get("seo_title", ""),
            "hashtags": result.get("hashtags", ""),
            "status": "ready_for_render"
        })

        with open("latest_video_brief.json", "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        log_office("नेहा (स्क्रिप्ट राइटर)", "स्क्रिप्ट राइटर", f"ऑर्डर #{oid} की स्क्रिप्ट तैयार है।")
        log_office("कबीर (हुक स्पेशलिस्ट)", "हुक स्पेशलिस्ट", f"हुक लॉक किया गया: {result.get('hook', '')}")
        log_office("करण (SEO और टाइटल)", "SEO और टाइटल", f"टाइटल तैयार है: {result.get('seo_title', '')}")
        log_office("दीया (QA / चेकर)", "QA / चेकर", f"क्वालिटी चेक पूरा — अब यह ऑर्डर रेंडर (वीडियो बनने) के लिए तैयार है।")
        print(f"Order #{oid} completed -> ready_for_render")
    except Exception as e:
        sb_request(f"video_queue?id=eq.{oid}", method="PATCH", data={"status": "failed"})
        log_office("आर्यन (CEO / मैनेजर)", "CEO / मैनेजर", f"ऑर्डर #{oid} में तकनीकी दिक्कत आई: {str(e)}")
        raise

if __name__ == "__main__":
    run_pipeline()
