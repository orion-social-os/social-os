import os
import re
import json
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

# 1. Gemini se 5 scenes ka Hindi script + AI image prompt JSON me mangwayein
prompt = """
Ek viral YouTube Short / Instagram Reel ke liye ek rahasyamayi ya hairan kar dene wala fact/history topic chuno.
Strict JSON format me hi jawab do (koi extra text ya markdown backticks mat lagana):

{
  "title": "Catchy Hindi ya Hinglish Title (max 60 chars)",
  "hashtags": "#shorts #facts #hindi #history #viral #knowledge",
  "scenes": [
    {
      "text": "Shuddh Devanagari Hindi line (lagbhag 18-22 words)",
      "image_prompt": "Detailed cinematic realistic English prompt for 9:16 vertical AI image, dramatic lighting, ultra detailed, 8k, no text"
    }
  ]
}

Rules:
- Total exactly 5 scenes hon.
- Har scene ki "text" sirf shuddh Devanagari Hindi lipi me ho (Hinglish ya English letters bilkul nahi).
- Pehla scene strong hook ho aur 5va scene follow/subscribe CTA ke saath end ho.
- Har scene ki "image_prompt" alag, realistic aur topic ke exact anusaar ho.
"""

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt,
)

raw = response.text.strip()
raw = re.sub(r"^```(?:json)?\s*", "", raw)
raw = re.sub(r"\s*```$", "", raw)
data = json.loads(raw)

title = data.get("title", "रोचक तथ्य")
hashtags = data.get("hashtags", "#shorts #facts #hindi #viral")
scenes = data["scenes"]
full_script = " ".join(s["text"].strip() for s in scenes)

with open("post_info.txt", "w", encoding="utf-8") as f:
    f.write(f"TITLE:\n{title}\n\nHASHTAGS:\n{hashtags}\n\nSCRIPT:\n{full_script}\n")

print(f"Topic ready: {title} ({len(scenes)} scenes)")

# 2. Har scene ke liye Pollinations.ai se 9:16 AI image download karna (0 API Key)
os.makedirs("assets", exist_ok=True)
image_files = []

for i, sc in enumerate(scenes):
    img_path = f"assets/scene_{i+1}.jpg"
    img_prompt = sc["image_prompt"] + ", vertical portrait 9:16, cinematic, photorealistic, high contrast, no text, no watermark"
    encoded = urllib.parse.quote(img_prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1080&height=1920&nologo=true&seed={1000+i}"
    print(f"Downloading AI image {i+1}/{len(scenes)}...")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp, open(img_path, "wb") as out:
            out.write(resp.read())
        if os.path.getsize(img_path) < 5000:
            raise ValueError("Image chhoti/invalid hai")
    except Exception as e:
        print(f"Image {i+1} retry/fallback error: {e}")
        # Fallback solid dark image taaki workflow na ruke
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=#111122:s=1080x1920:d=1",
            "-frames:v", "1", img_path
        ], check=True)
    image_files.append(img_path)

# 3. Edge-TTS se natural Hindi voiceover (retry + fallback voice)
VOICES = ["hi-IN-MadhurNeural", "hi-IN-SwaraNeural"]
AUDIO_FILE = "voice.mp3"

async def generate_voice():
    last_err = None
    for voice in VOICES:
        for attempt in range(1, 3):
            try:
                print(f"Trying voice: {voice} (attempt {attempt})...")
                communicate = edge_tts.Communicate(full_script, voice, rate="+5%")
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

# 4. Audio duration nikalna
dur_cmd = [
    "ffprobe", "-v", "error",
    "-show_entries", "format=duration",
    "-of", "default=noprint_wrappers=1:nokey=1",
    AUDIO_FILE
]
duration = float(subprocess.check_output(dur_cmd).decode().strip())
scene_dur = duration / len(image_files)
print(f"Total audio: {duration:.2f}s | Each scene: {scene_dur:.2f}s")

# 5. Har AI image ko moving zoom-in video clip (Ken Burns effect) me badalna
clip_files = []
fps = 25
frames = max(int(scene_dur * fps), 25)

for i, img in enumerate(image_files):
    clip_path = f"assets/clip_{i+1}.mp4"
    # Alternate zoom-in / slight zoom-out effect
    if i % 2 == 0:
        z_expr = f"min(zoom+0.0008,1.15)"
    else:
        z_expr = f"if(eq(on,1),1.15,max(zoom-0.0008,1.0))"
    vf = (
        f"scale=1080:1920:force_original_aspect_ratio=increase,"
        f"crop=1080:1920,"
        f"zoompan=z='{z_expr}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps},"
        f"eq=brightness=-0.06:contrast=1.08"
    )
    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-i", img,
        "-vf", vf,
        "-t", f"{scene_dur:.3f}",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        clip_path
    ], check=True)
    clip_files.append(clip_path)

# Saari clips ko jorna
with open("assets/concat.txt", "w", encoding="utf-8") as f:
    for c in clip_files:
        f.write(f"file '{os.path.abspath(c)}'\n")

subprocess.run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "assets/concat.txt",
    "-c", "copy", "assets/merged_bg.mp4"
], check=True)

# 6. Guaranteed Hindi Subtitles (Har 4 words ka trending yellow caption)
SRT_FILE = "subtitles.srt"

def fmt_time(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int((sec - int(sec)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

words = full_script.split()
chunk_size = 4
chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)]
t_per_chunk = duration / max(len(chunks), 1)

with open(SRT_FILE, "w", encoding="utf-8") as f:
    for idx, text in enumerate(chunks):
        st = idx * t_per_chunk
        en = min((idx + 1) * t_per_chunk, duration)
        f.write(f"{idx+1}\n{fmt_time(st)} --> {fmt_time(en)}\n{text}\n\n")

STYLE = (
    "FontName=Noto Sans Devanagari,"
    "FontSize=24,"
    "Bold=1,"
    "PrimaryColour=&H0000FFFF,"
    "OutlineColour=&H00000000,"
    "BorderStyle=1,"
    "Outline=4,"
    "Shadow=2,"
    "Alignment=5,"
    "MarginV=40"
)

# 7. Final video render (Moving AI scenes + Hindi voice + Bold yellow captions)
subprocess.run([
    "ffmpeg", "-y",
    "-i", "assets/merged_bg.mp4",
    "-i", AUDIO_FILE,
    "-t", str(duration),
    "-vf", f"subtitles={SRT_FILE}:force_style='{STYLE}'",
    "-c:v", "libx264", "-preset", "fast", "-crf", "23",
    "-c:a", "aac", "-b:a", "192k",
    "-pix_fmt", "yuv420p",
    "final_reel.mp4"
], check=True)

print("Done! AI scenes + motion + Hindi voice + yellow captions ready.")
