import os
import json
import urllib.request
from datetime import datetime

GEMINI_API_KEY = (os.environ.get("GEMINI_API_KEY") or "").strip()
SUPABASE_URL = "https://tcolfrcsmdhonnztkqow.supabase.co"
SUPABASE_KEY = "sb_publishable_A4mOfsXEZ3vLUVjXkQH13w_9QWXb_70"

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
        sb_request("office_messages", method="POST", data={"sender": sender, "role": role, "message": message})
    except Exception:
        pass

def get_available_models():
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}"
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        usable = []
        for m in data.get("models", []):
            name = m.get("name", "")
            methods = m.get("supportedGenerationMethods", [])
            if "generateContent" in methods and "gemini" in name.lower():
                usable.append(name)
        print("Available Gemini models for this key:", usable[:10])
        return usable
    except Exception as e:
        print("Could not list models:", e)
        return []

def call_gemini(prompt):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY missing!")
    models = get_available_models()
    if not models:
        models = [
            "models/gemini-2.5-flash",
            "models/gemini-2.0-flash",
            "models/gemini-1.5-flash",
            "models/gemini-pro"
        ]
    # Prefer flash models first for speed
    models.sort(key=lambda x: (0 if "flash" in x.lower() else 1, x))
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}]
    }).encode("utf-8")
    last_err = None
    for m in models:
        m_clean = m if m.startswith("models/") else f"models/{m}"
        url = f"https://generativelanguage.googleapis.com/v1beta/{m_clean}:generateContent?key={GEMINI_API_KEY}"
        req = urllib.request.Request(url, data=payload, method="POST", headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            print(f"SUCCESS using model: {m_clean}")
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception as e:
            print(f"Model {m_clean} skipped: {e}")
            last_err = e
    raise last_err

def main():
    print("True 4-Stage Multi-Agent Engine started at", datetime.now().isoformat())
    orders = sb_request("video_queue?status=eq.pending&order=id.asc&limit=1")
    if not orders:
        orders = sb_request("video_queue?order=id.desc&limit=1")
    if not orders:
        print("No orders in queue.")
        return

    order = orders[0]
    oid = order["id"]
    topic = order["topic"]

    # STAGE 1: Vikram (Researcher)
    log_office("विक्रम (रिसर्चर)", "रिसर्चर", f"ऑर्डर #{oid} ('{topic}') पर असली फ़ैक्ट्स निकाल रहा हूँ...")
    facts = call_gemini(f"Topic: {topic}. Is topic par 3 sabse hairaan kar dene wale aur asli Hindi facts likho (bullet points me, short aur clear).")
    print("Stage 1 (Vikram) Done.")

    # STAGE 2: Neha (Scriptwriter)
    log_office("नेहा (स्क्रिप्ट राइटर)", "स्क्रिप्ट राइटर", "विक्रम के फ़ैक्ट्स मिल गए हैं, अब पूरी 140-160 शब्दों की धांसू स्क्रिप्ट लिख रही हूँ...")
    script = call_gemini(
        f"Topic: {topic}\nFacts:\n{facts}\n\n"
        "In facts ke basis par ek viral YouTube Shorts / Reels ke liye POORI Hindi script likho (140-160 shabd). "
        "Shuru me ek tez suspense HOOK ho. Beech me poori kahani detail me samjhao (koi baat adhoori na chhode). "
        "Bilkul end me bolo: 'ऐसी ही और रहस्यमयी वीडियो देखने के लिए इस वीडियो को लाइक करें और चैनल को सब्सक्राइब जरूर करें!' "
        "Sirf bolne wali Hindi script do, koi heading ya stage direction mat likho."
    )
    print("Stage 2 (Neha) Done.")

    # STAGE 3: Priya (Thumbnail Artist)
    log_office("प्रिया (थंबनेल आर्टिस्ट)", "थंबनेल आर्टिस्ट", "नेहा की स्क्रिप्ट पढ़कर मूवी-पोस्टर थंबनेल प्रॉम्प्ट बना रही हूँ...")
    visual_prompt = call_gemini(
        f"Topic: {topic}\nScript: {script[:300]}\n\n"
        "Is topic ke liye ek hyper-realistic 3D cinematic YouTube thumbnail ka ENGLISH image prompt likho (sirf 1 sentence, max 35 words). "
        "Usme foreground me ek main hero/character aur background me dramatic glowing scene ho. No text, no letters."
    )
    thumb_text = call_gemini(
        f"Topic: {topic}\nIske liye thumbnail par likhne ke liye sirf 3 se 5 shabdon ka sabse shocking Hindi text likho (sirf text do, koi quotes nahi)."
    ).replace('"', '').strip()
    print("Stage 3 (Priya) Done.")

    # STAGE 4: Save brief for Renderer & Thumbnail Designer
    brief = {
        "order_id": oid,
        "topic": topic,
        "facts": facts,
        "hook": script.split("।")[0].strip() if "।" in script else script[:80],
        "script": script,
        "thumbnail_text": thumb_text,
        "visual_prompts": [visual_prompt]
    }
    with open("latest_video_brief.json", "w", encoding="utf-8") as f:
        json.dump(brief, f, ensure_ascii=False, indent=2)

    sb_request(f"video_queue?id=eq.{oid}", method="PATCH", data={
        "status": "ready_for_render",
        "hook": brief["hook"],
        "script": script
    })
    log_office("करण (SEO मैनेजर)", "SEO मैनेजर", f"ऑर्डर #{oid} की 4-स्टेज चेन पूरी! अब रेंडरिंग टीम वीडियो बनाएगी।")
    print(f"ALL 4 STAGES COMPLETED for Order #{oid}!")

if __name__ == "__main__":
    main()
