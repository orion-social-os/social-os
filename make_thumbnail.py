import os
import json
import urllib.request
import urllib.parse
import subprocess
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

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

def generate_ai_bg(topic_prompt, out_path="ai_thumb_bg.jpg"):
    safe_p = urllib.parse.quote(
        f"{topic_prompt}, dramatic close-up cinematic movie scene with main subject or shocked astronaut hero in foreground, glowing neon rim lighting, ultra detailed 8k YouTube thumbnail composition, vertical 9:16, no text, no letters, no logo"
    )
    url = f"https://image.pollinations.ai/prompt/{safe_p}?width=1080&height=2020&nologo=true&model=flux&seed=909"
    try:
        print("Generating cinematic AI thumbnail artwork...")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=55) as resp:
            with open(out_path, "wb") as f:
                f.write(resp.read())
        if os.path.getsize(out_path) > 25000:
            return out_path
    except Exception as e:
        print("AI thumbnail fetch warning:", e)

    if os.path.exists("output_reel.mp4"):
        subprocess.run([
            "ffmpeg", "-y", "-ss", "2", "-i", "output_reel.mp4",
            "-frames:v", "1", "-q:v", "2", out_path
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return out_path
    return None

def create_thumbnail(out_path="thumbnail.jpg"):
    print("AI Thumbnail Designer V3 started at", datetime.now().isoformat())
    thumb_text = "देखकर होश उड़ जाएंगे!"
    topic_prompt = "dramatic deep space black hole pulling glowing astronaut hero"
    if os.path.exists("latest_video_brief.json"):
        try:
            with open("latest_video_brief.json", "r", encoding="utf-8") as f:
                brief = json.load(f)
                if brief.get("thumbnail_text"):
                    thumb_text = brief["thumbnail_text"].strip()
                if brief.get("visual_prompts") and len(brief["visual_prompts"]) > 0:
                    topic_prompt = brief["visual_prompts"][0]
        except Exception:
            pass

    bg_path = generate_ai_bg(topic_prompt, "ai_thumb_bg.jpg")
    if not bg_path or not os.path.exists(bg_path):
        print("No background available for thumbnail.")
        return

    raw = Image.open(bg_path).convert("RGBA")
    # Crop bottom 100px to remove any small provider watermark
    w, h = raw.size
    if h > 1920:
        raw = raw.crop((0, 0, w, h - 100))
    img = raw.resize((1080, 1920))

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    for y in range(1050, 1920):
        alpha = int(((y - 1050) / 870) * 220)
        draw.line([(0, y), (1080, y)], fill=(5, 0, 12, alpha))

    draw.rounded_rectangle([(55, 70), (490, 162)], radius=20, fill=(220, 38, 38, 250))
    draw.rectangle([(12, 12), (1068, 1908)], outline=(250, 204, 21, 240), width=14)

    img = Image.alpha_composite(img, overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    hi_font_path = find_hindi_font()
    en_font_path = find_english_font()
    badge_font = ImageFont.truetype(en_font_path, 46) if en_font_path else ImageFont.load_default()
    title_font = ImageFont.truetype(hi_font_path, 86) if hi_font_path else ImageFont.load_default()

    draw.text((88, 90), "VIRAL SECRET", fill=(255, 255, 255), font=badge_font)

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

    img.save(out_path, "JPEG", quality=94)
    print(f"SUCCESS! Clean AI Thumbnail V3 saved to {out_path}")

if __name__ == "__main__":
    create_thumbnail()
