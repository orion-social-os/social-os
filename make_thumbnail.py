import os
import json
import urllib.request
import urllib.parse
import subprocess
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

def generate_hf_image(prompt, out_path="hf_thumb_bg.jpg"):
    if not HF_TOKEN:
        print("HF_TOKEN missing, skipping HuggingFace API.")
        return None
    url = "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell"
    payload = json.dumps({
        "inputs": prompt
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST", headers={
        "Authorization": f"Bearer {HF_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "image/jpeg"
    })
    try:
        print("Generating high-quality thumbnail with HuggingFace FLUX.1-schnell...")
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
        if len(data) > 20000:
            with open(out_path, "wb") as f:
                f.write(data)
            print("SUCCESS: HuggingFace FLUX image generated!")
            return out_path
    except Exception as e:
        print(f"HuggingFace FLUX error: {e}")
    return None

def generate_ai_bg(topic_text, visual_hint, out_path="ai_thumb_bg.jpg"):
    prompt = (
        f"Hyper-realistic 3D cinematic movie poster YouTube thumbnail artwork directly depicting: {visual_hint}. "
        f"Topic context: {topic_text}. Dramatic close-up main character or shocked hero in foreground, "
        f"intense glowing red and cyan rim lighting, volumetric fog, ultra-detailed 8k, vertical 9:16 portrait composition, "
        f"NO text, NO letters, NO words, NO watermark."
    )
    hf_path = generate_hf_image(prompt, out_path)
    if hf_path:
        return hf_path

    # Backup only if HuggingFace is temporarily unavailable
    if os.path.exists("output_reel.mp4"):
        print("Fallback: extracting frame from output_reel.mp4...")
        subprocess.run([
            "ffmpeg", "-y", "-ss", "3", "-i", "output_reel.mp4",
            "-frames:v", "1", "-q:v", "2", out_path
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return out_path
    return None

def create_thumbnail(out_path="thumbnail.jpg"):
    print("AI Thumbnail Designer V4 (HuggingFace FLUX) started at", datetime.now().isoformat())
    thumb_text = "देखकर होश उड़ जाएंगे!"
    topic_text = "mysterious deep space black hole pulling galaxy"
    visual_hint = "shocked astronaut in foreground facing gigantic glowing black hole"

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

    bg_path = generate_ai_bg(topic_text, visual_hint, "ai_thumb_bg.jpg")
    if not bg_path or not os.path.exists(bg_path):
        print("ERROR: Could not generate thumbnail background.")
        return

    img = Image.open(bg_path).convert("RGBA").resize((1080, 1920))
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Bottom gradient vignette for crisp text readability
    for y in range(1050, 1920):
        alpha = int(((y - 1050) / 870) * 225)
        draw.line([(0, y), (1080, y)], fill=(4, 0, 10, alpha))

    # Top glowing red badge & gold border
    draw.rounded_rectangle([(55, 70), (500, 165)], radius=20, fill=(220, 38, 38, 250))
    draw.rectangle([(12, 12), (1068, 1908)], outline=(250, 204, 21, 245), width=14)
    img = Image.alpha_composite(img, overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    hi_font = find_hindi_font()
    en_font = find_english_font()
    badge_font = ImageFont.truetype(en_font, 46) if en_font else ImageFont.load_default()
    title_font = ImageFont.truetype(hi_font, 88) if hi_font else ImageFont.load_default()

    draw.text((90, 92), "VIRAL SECRET", fill=(255, 255, 255), font=badge_font)

    words = thumb_text.split()
    lines, cur = [], ""
    for word in words:
        t = (cur + " " + word).strip()
        if len(t) > 14 and cur:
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
        y += 120

    img.save(out_path, "JPEG", quality=95)
    print(f"SUCCESS! HuggingFace FLUX Thumbnail saved to {out_path}")

if __name__ == "__main__":
    create_thumbnail()
