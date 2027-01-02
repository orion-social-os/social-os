import os
import json
import subprocess
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

def find_hindi_font():
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None

def extract_frame(video_path="output_reel.mp4", frame_path="thumb_bg.jpg"):
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"{video_path} not found for thumbnail extraction.")
    subprocess.run([
        "ffmpeg", "-y", "-ss", "2", "-i", video_path,
        "-frames:v", "1", "-q:v", "2", frame_path
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return frame_path

def create_thumbnail(video_path="output_reel.mp4", out_path="thumbnail.jpg"):
    print("Thumbnail Designer (Priya) started at", datetime.now().isoformat())
    thumb_text = "देखकर होश उड़ जाएंगे!"
    if os.path.exists("latest_video_brief.json"):
        try:
            with open("latest_video_brief.json", "r", encoding="utf-8") as f:
                brief = json.load(f)
                if brief.get("thumbnail_text"):
                    thumb_text = brief["thumbnail_text"].strip()
        except Exception:
            pass

    bg_path = extract_frame(video_path, "thumb_bg.jpg")
    img = Image.open(bg_path).convert("RGBA").resize((1080, 1920))

    # Add cinematic dark overlay for crisp text readability
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle([(0, 0), (1080, 1920)], fill=(5, 8, 20, 85))
    # Glowing bottom dark band for title text
    draw.rectangle([(0, 1180), (1080, 1680)], fill=(0, 0, 0, 165))
    # Top red badge
    draw.rounded_rectangle([(60, 80), (420, 165)], radius=16, fill=(220, 38, 38, 240))
    # Border frame
    draw.rectangle([(18, 18), (1062, 1902)], outline=(250, 204, 21, 220), width=10)

    img = Image.alpha_composite(img, overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    font_path = find_hindi_font()
    badge_font = ImageFont.truetype(font_path, 44) if font_path else ImageFont.load_default()
    title_font = ImageFont.truetype(font_path, 78) if font_path else ImageFont.load_default()

    draw.text((95, 96), "LIVE | PART 1", fill=(255, 255, 255), font=badge_font)

    # Wrap text cleanly across 2 lines if long
    words = thumb_text.split()
    lines = []
    current = ""
    for w in words:
        test = (current + " " + w).strip()
        if len(test) > 16 and current:
            lines.append(current)
            current = w
        else:
            current = test
    if current:
        lines.append(current)

    y = 1260
    for line in lines[:3]:
        # Black shadow/outline
        for dx, dy in [(-4, -4), (4, -4), (-4, 4), (4, 4)]:
            draw.text((80 + dx, y + dy), line, fill=(0, 0, 0), font=title_font)
        draw.text((80, y), line, fill=(250, 204, 21), font=title_font)
        y += 110

    img.save(out_path, "JPEG", quality=92)
    print(f"SUCCESS! Thumbnail saved to {out_path} with text: '{thumb_text}'")

if __name__ == "__main__":
    create_thumbnail()
