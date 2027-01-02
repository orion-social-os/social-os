import os
import json
import urllib.request
import urllib.parse
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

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

def try_hf_model(model_id, prompt, out_path="ai_thumb_bg.jpg"):
    if not HF_TOKEN:
        print("HF_TOKEN is EMPTY in GitHub Actions env!")
        return None
    url = f"https://router.huggingface.co/hf-inference/models/{model_id}"
    payload = json.dumps({"inputs": prompt}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST", headers={
        "Authorization": f"Bearer {HF_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "image/jpeg"
    })
    try:
        print(f"Trying HuggingFace model: {model_id}...")
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
        if len(data) > 20000:
            with open(out_path, "wb") as f:
                f.write(data)
            print(f"SUCCESS with HuggingFace {model_id}!")
            return out_path
        else:
            print(f"Model {model_id} returned too small payload: {len(data)} bytes")
    except Exception as e:
        print(f"HuggingFace {model_id} error: {e}")
    return None

def try_pollinations_flux(prompt, out_path="ai_thumb_bg.jpg"):
    safe_p = urllib.parse.quote(prompt)
    url = f"https://image.pollinations.ai/prompt/{safe_p}?width=1080&height=2080&nologo=true&model=flux&seed={int(datetime.now().timestamp()) % 10000}"
    try:
        print("Trying Pollinations FLUX backup (with watermark crop)...")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=65) as resp:
            data = resp.read()
        if len(data) > 25000:
            with open(out_path, "wb") as f:
                f.write(data)
            print("SUCCESS with Pollinations FLUX!")
            return out_path
    except Exception as e:
        print(f"Pollinations error: {e}")
    return None

def create_thumbnail(out_path="thumbnail.jpg"):
    print("AI Thumbnail Designer V5 started at", datetime.now().isoformat())
    thumb_text = "ग्रेट अट्रैक्टर: सब कुछ निगल रहा है!"
    topic_text = "Great Attractor cosmic mystery pulling galaxies in deep space"
    visual_hint = "lone astronaut in foreground facing gigantic glowing swirling black hole vortex pulling spiral galaxies"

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

    pro_prompt = (
        f"Hyper-realistic 3D cinematic movie poster vertical YouTube Shorts thumbnail artwork depicting: {visual_hint}. "
        f"Topic: {topic_text}. Dramatic close-up hero/astronaut in foreground, intense glowing golden and cyan rim lighting, "
        f"epic cosmic swirling vortex, ultra-detailed 8k, vertical 9:16 composition, NO text, NO letters, NO watermark."
    )

    bg_path = (
        try_hf_model("black-forest-labs/FLUX.1-schnell", pro_prompt) or
        try_hf_model("stabilityai/stable-diffusion-xl-base-1.0", pro_prompt) or
        try_pollinations_flux(pro_prompt)
    )

    if not bg_path or not os.path.exists(bg_path):
        print("ERROR: All AI image providers failed — no screenshot fallback used.")
        return

    raw = Image.open(bg_path).convert("RGBA")
    w, h = raw.size
    if h > 1920:
        raw = raw.crop((0, 0, w, h - 140))
    img = raw.resize((1080, 1920))

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for y in range(1100, 1920):
        alpha = int(((y - 1100) / 820) * 225)
        draw.line([(0, y), (1080, y)], fill=(4, 0, 10, alpha))

    # Top glowing red badge & gold neon border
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
    print(f"SUCCESS! Clean Movie-Poster AI Thumbnail saved to {out_path}")

if __name__ == "__main__":
    create_thumbnail()
