import os
import json
import base64
import urllib.request
import urllib.parse
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

GEMINI_API_KEY = (os.environ.get("GEMINI_API_KEY") or "").strip()
HF_TOKEN = (os.environ.get("HF_TOKEN") or "").strip()

def find_hindi_font():
    for path in [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    ]:
        if os.path.exists(path):
            return path
    return None

def find_english_font():
    for path in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]:
        if os.path.exists(path):
            return path
    return find_hindi_font()

def generate_prompt_candidates(topic_text, visual_hint):
    """Ask Gemini to generate 5 distinct movie-poster prompts and pick the strongest one."""
    fallback = [
        f"Hyper-realistic 3D cinematic movie poster depicting {visual_hint}. Topic: {topic_text}. Lone astronaut in foreground facing gigantic glowing cosmic vortex pulling galaxies, golden and cyan rim lighting, 8k, vertical 9:16, no text, no watermark.",
        f"Dramatic close-up sci-fi thriller poster for {topic_text}. Shocked hero silhouette with glowing reflections in helmet visor, deep space phenomenon exploding in background, intense red and gold lighting, 8k, vertical 9:16, no text, no letters."
    ]
    if not GEMINI_API_KEY:
        return fallback
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
        prompt = (
            f"You are an elite YouTube Shorts thumbnail art director. Topic: {topic_text}. Hint: {visual_hint}.\n"
            "Write 5 distinct, ultra-detailed English image-generation prompts (movie-poster style, foreground hero/character, dramatic rim lighting, NO text/letters/watermark, vertical 9:16).\n"
            "Return ONLY a JSON array of 5 strings."
        )
        payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, method="POST", headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
        start = text.find("[")
        end = text.rfind("]") + 1
        if start != -1 and end > start:
            arr = json.loads(text[start:end])
            if isinstance(arr, list) and len(arr) >= 2:
                print(f"Gemini generated {len(arr)} thumbnail prompt candidates!")
                return arr[:5]
    except Exception as e:
        print("Gemini prompt generation skipped:", e)
    return fallback

def try_gemini_imagen(prompt, out_path):
    """Try Google Imagen 3 via GEMINI_API_KEY (works if billing/Imagen is enabled on the project)."""
    if not GEMINI_API_KEY:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict?key={GEMINI_API_KEY}"
    payload = json.dumps({
        "instances": [{"prompt": prompt}],
        "parameters": {"sampleCount": 1, "aspectRatio": "9:16"}
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST", headers={"Content-Type": "application/json"})
    try:
        print("Trying Google Imagen 3 via GEMINI_API_KEY...")
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        b64 = data["predictions"][0]["bytesBase64Encoded"]
        with open(out_path, "wb") as f:
            f.write(base64.b64decode(b64))
        print("SUCCESS: Google Imagen 3 generated thumbnail!")
        return out_path
    except Exception as e:
        print("Google Imagen 3 unavailable/skipped:", e)
    return None

def try_hf_model(model_id, prompt, out_path):
    if not HF_TOKEN:
        return None
    url = f"https://router.huggingface.co/hf-inference/models/{model_id}"
    payload = json.dumps({"inputs": prompt}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST", headers={
        "Authorization": f"Bearer {HF_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "image/jpeg"
    })
    try:
        print(f"Trying HuggingFace {model_id}...")
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
        if len(data) > 25000:
            with open(out_path, "wb") as f:
                f.write(data)
            return out_path
    except Exception as e:
        print(f"HuggingFace {model_id} error:", e)
    return None

def try_pollinations(prompt, seed, out_path):
    safe_p = urllib.parse.quote(prompt)
    url = f"https://image.pollinations.ai/prompt/{safe_p}?width=1080&height=2080&nologo=true&model=flux&seed={seed}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=65) as resp:
            data = resp.read()
        if len(data) > 30000:
            with open(out_path, "wb") as f:
                f.write(data)
            return out_path
    except Exception as e:
        print(f"Pollinations (seed={seed}) error:", e)
    return None

def create_thumbnail(out_path="thumbnail.jpg"):
    print("AI Thumbnail Studio V6 (Multi-Candidate + Gemini Imagen) started at", datetime.now().isoformat())
    thumb_text = "ग्रेट अट्रैक्टर: सब कुछ निगल रहा है!"
    topic_text = "Great Attractor cosmic mystery pulling galaxies in deep space"
    visual_hint = "lone astronaut in foreground facing gigantic glowing swirling vortex pulling spiral galaxies"

    if os.path.exists("latest_video_brief.json"):
        try:
            with open("latest_video_brief.json", "r", encoding="utf-8") as f:
                brief = json.load(f)
                if brief.get("thumbnail_text"):
                    thumb_text = brief["thumbnail_text"].strip()
                if brief.get("topic"):
                    topic_text = brief["topic"].strip()
                if brief.get("visual_prompts") and len(brief["visual_prompts"]) > 0:
                    visual_hint = brief["visual_prompts"][0]
        except Exception:
            pass

    prompts = generate_prompt_candidates(topic_text, visual_hint)
    os.makedirs("thumb_candidates", exist_ok=True)
    candidates = []

    # 1. Try Google Imagen 3 first (highest quality)
    p0 = try_gemini_imagen(prompts[0], "thumb_candidates/imagen_0.jpg")
    if p0:
        candidates.append(p0)

    # 2. If Imagen not enabled, generate multiple candidates and pick the highest-detail one
    if not candidates:
        for i, p in enumerate(prompts[:3]):
            out_c = f"thumb_candidates/hf_{i}.jpg"
            res = try_hf_model("black-forest-labs/FLUX.1-schnell", p, out_c)
            if res:
                candidates.append(res)
                break  # Got a solid HF Flux image

    if not candidates:
        for i, p in enumerate(prompts[:3]):
            out_c = f"thumb_candidates/poll_{i}.jpg"
            res = try_pollinations(p, seed=100 + i * 77 + (int(datetime.now().timestamp()) % 500), out_path=out_c)
            if res:
                candidates.append(res)

    if not candidates:
        print("ERROR: All AI providers failed. Video screenshot fallback intentionally disabled.")
        return

    # Select best candidate by file size/detail richness
    best_bg = max(candidates, key=lambda path: os.path.getsize(path))
    print(f"Selected BEST thumbnail candidate out of {len(candidates)}: {best_bg} ({os.path.getsize(best_bg)} bytes)")

    raw = Image.open(best_bg).convert("RGBA")
    w, h = raw.size
    if h > 1920:
        raw = raw.crop((0, 0, w, h - 140))
    img = raw.resize((1080, 1920))

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for y in range(1100, 1920):
        alpha = int(((y - 1100) / 820) * 225)
        draw.line([(0, y), (1080, y)], fill=(4, 0, 10, alpha))

    draw.rounded_rectangle([(55, 70), (500, 165)], radius=20, fill=(220, 38, 38, 250))
    draw.rectangle([(12, 12), (1068, 1908)], outline=(250, 204, 21, 245), width=14)
    img = Image.alpha_composite(img, overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    hi_font = find_hindi_font()
    en_font = find_english_font()
    badge_font = ImageFont.truetype(en_font, 46) if en_font else ImageFont.load_default()
    title_font = ImageFont.truetype(hi_font, 86) if hi_font else ImageFont.load_default()

    draw.text((90, 92), "VIRAL SECRET", fill=(255, 255, 255), font=badge_font)

    words = thumb_text.split()
    lines, cur = [], ""
    for word in words:
        t = (cur + " " + word).strip()
        if len(t) > 15 and cur:
            lines.append(cur)
            cur = word
        else:
            cur = t
    if cur:
        lines.append(cur)

    y = 1320
    for idx, line in enumerate(lines[:3]):
        color = (250, 204, 21) if idx % 2 == 0 else (255, 255, 255)
        for dx in range(-6, 7, 3):
            for dy in range(-6, 7, 3):
                draw.text((75 + dx, y + dy), line, fill=(0, 0, 0), font=title_font)
        draw.text((75, y), line, fill=color, font=title_font)
        y += 118

    img.save(out_path, "JPEG", quality=95)
    print(f"SUCCESS! V6 Thumbnail saved to {out_path}")

if __name__ == "__main__":
    create_thumbnail()
