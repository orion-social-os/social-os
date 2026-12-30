import os
import re
import json
import time
import random
import shutil
import asyncio
import urllib.parse
import urllib.request
import subprocess
import edge_tts
from google import genai

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY missing hai!")

client = genai.Client(api_key=GEMINI_API_KEY)

# 1. Gemini se Viral High-Retention Short Script (12 Fast Scenes)
prompt = """
Ek viral YouTube Short / Instagram Reel ke liye ek hairan kar dene wala REAL topic chuno (Space, Human Psychology, Ancient Mystery, Science, ya Shocking World Facts me se koi ek).
Strict JSON format me hi jawab do (koi extra text ya markdown backticks mat lagana):

{
  "title": "Catchy Hindi ya Hinglish Title (max 55 chars)",
  "category": "mystery | science | psychology | space | fact",
  "hashtags": "#shorts #facts #hindi #viral #knowledge #mystery",
  "scenes": [
    {
      "text": "Chhoti aur dumdaar Shuddh Devanagari Hindi line (lagbhag 7-10 words)",
      "image_prompt": "Detailed cinematic realistic English prompt for 9:16 vertical AI image, dramatic lighting, ultra detailed, 8k, no text"
    }
  ]
}

Viral Rules:
- Total exactly 12 scenes hon (har scene 1 chhoti line, taaki har 3-4 second me naya scene aaye aur retention high rahe).
- Scene 1: Zabardast scroll-stopping HOOK (sawal ya shocking daava).
- Scene 12: Quick Follow/Subscribe CTA.
- Har scene ki "text" sirf shuddh Devanagari Hindi lipi me ho (Hinglish ya English letters bilkul nahi).
- Story me jis jagah, vyakti, grah, ya ghatna ka zikr ho, uska ASLI NAAM aur SAAL zaroor batao.
- Har scene ki "image_prompt" pichhle scene se bilkul ALAG aur us line ke exact meaning ke anusaar ho.
"""

MODELS_TO_TRY = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
response = None
last_err = None
for m in MODELS_TO_TRY:
    for attempt in range(1, 3):
        try:
            print(f"Generating 12-scene viral script with {m} (attempt {attempt})...")
            response = client.models.generate_content(model=m, contents=prompt)
            if response and response.text:
                break
        except Exception as e:
            last_err = e
            print(f"Model {m} attempt {attempt} failed: {e}")
            time.sleep(5)
    if response and response.text:
        break

if not response or not response.text:
    raise RuntimeError(f"All Gemini models failed: {last_err}")

raw = response.text.strip()
raw = re.sub(r"^```(?:json)?\s*", "", raw)
raw = re.sub(r"\s*```$", "", raw)
data = json.loads(raw)

title = data.get("title", "रोचक तथ्य")
category = data.get("category", "fact")
hashtags = data.get("hashtags", "#shorts #facts #hindi #viral")
scenes = data["scenes"]
full_script = " ".join(s["text"].strip() for s in scenes)

with open("post_info.txt", "w", encoding="utf-8") as f:
    f.write(f"TITLE:\n{title}\n\nCATEGORY:\n{category}\n\nHASHTAGS:\n{hashtags}\n\nSCRIPT:\n{full_script}\n")

print(f"Topic ready: {title} | Category: {category} | Scenes: {len(scenes)}")

# 2. Har scene ke liye Pollinations.ai se AI image (model rotation + retry)
os.makedirs("assets", exist_ok=True)
image_files = []
last_good_img = None
models = ["flux", "turbo"]

for i, sc in enumerate(scenes):
    img_path = f"assets/scene_{i+1}.jpg"
    img_prompt = sc["image_prompt"] + ", vertical portrait 9:16, cinematic, photorealistic, high contrast, vivid colors, no text, no watermark"
    encoded = urllib.parse.quote(img_prompt)

    success = False
    for attempt in range(1, 3):
        model_choice = models[(i + attempt) % len(models)]
        seed = random.randint(10000, 99999)
        url = f"https://image.pollinations.ai/prompt/{encoded}?width=1080&height=1920&nologo=true&model={model_choice}&seed={seed}"
        try:
            print(f"Downloading AI image {i+1}/{len(scenes)} (model={model_choice}, attempt={attempt})...")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as resp, open(img_path, "wb") as out:
                out.write(resp.read())
            if os.path.getsize(img_path) >= 12000:
                success = True
                last_good_img = img_path
                break
        except Exception as e:
            print(f"Image {i+1} attempt {attempt} failed: {e}")
            time.sleep(5)

    if not success:
        if last_good_img:
            print(f"Fallback: reusing previous good image for scene {i+1}")
            shutil.copy(last_good_img, img_path)
        else:
            subprocess.run([
                "ffmpeg", "-y", "-f", "lavfi",
                "-i", "gradients=s=1080x1920:d=1:c0=#0f0c29:c1=#302b63:c2=#24243e:speed=0.01",
                "-frames:v", "1", img_path
            ], check=True)

    image_files.append(img_path)
    if i < len(scenes) - 1:
        time.sleep(4)

# 3. Edge-TTS se energetic Hindi voiceover (thodi fast speed for high retention)
VOICES = ["hi-IN-SwaraNeural", "hi-IN-MadhurNeural"]
AUDIO_FILE = "voice.mp3"

async def generate_voice():
    last_err = None
    for voice in VOICES:
        for attempt in range(1, 3):
            try:
                print(f"Trying voice: {voice} (attempt {attempt})...")
                communicate = edge_tts.Communicate(full_script, voice, rate="+10%")
                await communicate.save(AUDIO_FILE)
                if os.path.exists(AUDIO_FILE) and os.path.getsize(AUDIO_FILE) > 1000:
                    print(f"Voice generated with {voice}!")
                    return
            except Exception as e:
                last_err = e
                print(f"Failed ({voice}, attempt {attempt}): {e}")
                await asyncio.sleep(3)
    raise RuntimeError(f"Saari voices fail ho gayin: {last_err}")

asyncio.run(generate_voice())

# 4. Audio duration & fast scene duration
dur_cmd = [
    "ffprobe", "-v", "error",
    "-show_entries", "format=duration",
    "-of", "default=noprint_wrappers=1:nokey=1",
    AUDIO_FILE
]
duration = float(subprocess.check_output(dur_cmd).decode().strip())
scene_dur = duration / len(image_files)
print(f"Total audio: {duration:.2f}s | Each scene: {scene_dur:.2f}s")

# 5. 4-Way Dynamic Camera Motion (Zoom In, Zoom Out, Pan Left, Pan Right)
clip_files = []
fps = 25
frames = max(int(scene_dur * fps), 25)

for i, img in enumerate(image_files):
    clip_path = f"assets/clip_{i+1}.mp4"
    mode = i % 4
    if mode == 0:
        # Fast Zoom-In
        zp = f"zoompan=z='min(zoom+0.0018,1.22)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"
    elif mode == 1:
        # Zoom-Out
        zp = f"zoompan=z='if(eq(on,1),1.22,max(zoom-0.0018,1.0))':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"
    elif mode == 2:
        # Pan Left -> Right
        zp = f"zoompan=z='1.15':d={frames}:x='(iw-iw/zoom)*(on/{frames})':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"
    else:
        # Pan Right -> Left
        zp = f"zoompan=z='1.15':d={frames}:x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"

    vf = (
        f"scale=1200:2133:force_original_aspect_ratio=increase,"
        f"crop=1080:1920:(iw-1080)/2:(ih-1920)/2-50,"
        f"{zp},"
        f"eq=brightness=-0.05:contrast=1.12:saturation=1.10"
    )
    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-i", img,
        "-vf", vf,
        "-t", f"{scene_dur:.3f}",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        clip_path
    ], check=True)
    clip_files.append(clip_path)

with open("assets/concat.txt", "w", encoding="utf-8") as f:
    for c in clip_files:
        f.write(f"file '{os.path.abspath(c)}'\n")

subprocess.run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "assets/concat.txt",
    "-c", "copy", "assets/merged_bg.mp4"
], check=True)

# 6. Dynamic Subtitle Themes (Har video me naya rang/style)
ASS_FILE = "subtitles.ass"

THEMES = [
    {"name": "Gold Cinematic", "primary": "&H0000D7FF", "outline": "&H00000000", "back": "&H80000000", "border": 1, "outline_w": 5, "font_size": 68},
    {"name": "Neon Cyan",      "primary": "&H00FFFF00", "outline": "&H00101010", "back": "&H80000000", "border": 1, "outline_w": 5, "font_size": 66},
    {"name": "Mystery Orange", "primary": "&H000066FF", "outline": "&H00000000", "back": "&H80000000", "border": 1, "outline_w": 5, "font_size": 68},
    {"name": "Clean Box",      "primary": "&H00FFFFFF", "outline": "&H00000000", "back": "&HAA000000", "border": 3, "outline_w": 4, "font_size": 64},
]
theme = random.choice(THEMES)
print(f"Selected Subtitle Theme: {theme['name']}")

def fmt_ass_time(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int((sec - int(sec)) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

words = full_script.split()
chunk_size = 3
chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)]
t_per_chunk = duration / max(len(chunks), 1)

ass_header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans Devanagari,{theme['font_size']},{theme['primary']},&H000000FF,{theme['outline']},{theme['back']},-1,0,0,0,100,100,0,0,{theme['border']},{theme['outline_w']},2,2,40,40,820,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

with open(ASS_FILE, "w", encoding="utf-8") as f:
    f.write(ass_header)
    for idx, text in enumerate(chunks):
        st = idx * t_per_chunk
        en = min((idx + 1) * t_per_chunk, duration)
        f.write(f"Dialogue: 0,{fmt_ass_time(st)},{fmt_ass_time(en)},Default,,0,0,0,,{text}\n")

# 7. Final video render
subprocess.run([
    "ffmpeg", "-y",
    "-i", "assets/merged_bg.mp4",
    "-i", AUDIO_FILE,
    "-t", str(duration),
    "-vf", f"ass={ASS_FILE}",
    "-c:v", "libx264", "-preset", "fast", "-crf", "23",
    "-c:a", "aac", "-b:a", "192k",
    "-pix_fmt", "yuv420p",
    "final_reel.mp4"
], check=True)

print("Done! High-retention 12-scene viral reel ready.")
