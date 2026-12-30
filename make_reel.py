import os
import re
import asyncio
import subprocess
import edge_tts
from google import genai

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY missing hai!")

client = genai.Client(api_key=GEMINI_API_KEY)

# 1. Gemini se 40-50 second ki engaging Devanagari Hindi script banwayein
prompt = """
Ek viral YouTube Short / Instagram Reel ke liye ek anokha aur dilchasp fact script likho.
Rules:
1. Length: 90 se 115 words (taaki bolne mein lagbhag 40 se 50 seconds lagen).
2. SCRIPT sirf aur sirf shuddh Devanagari lipi (हिंदी अक्षर, jaise: क्या आपको पता है) mein likho. Hinglish ya English letters bilkul mat use karo.
3. Shuruat ek strong hook se karo aur end mein follow/subscribe karne ki chhoti line rakho.
4. Response sirf is exact format mein do:

TITLE: <Hinglish ya Hindi mein catchy title>
HASHTAGS: #shorts #facts #hindi #viral #knowledge
SCRIPT: <poora Devanagari Hindi script ek hi paragraph mein bina emojis ke>
"""

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt,
)
raw_text = response.text.strip()

with open("post_info.txt", "w", encoding="utf-8") as f:
    f.write(raw_text)

script_match = re.search(r"SCRIPT:\s*(.+)", raw_text, re.DOTALL)
script = script_match.group(1).strip() if script_match else raw_text
script = script.replace("\n", " ").strip()

print("Script ready:", script[:80], "...")

# 2. Edge-TTS se natural Hindi awaaz + retry & fallback voice
VOICES = ["hi-IN-MadhurNeural", "hi-IN-SwaraNeural"]
AUDIO_FILE = "voice.mp3"
VTT_FILE = "subtitles.vtt"

async def generate_voice_and_subs():
    last_err = None
    for voice in VOICES:
        for attempt in range(1, 3):
            try:
                print(f"Trying voice: {voice} (attempt {attempt})...")
                communicate = edge_tts.Communicate(script, voice, rate="+5%")
                submaker = edge_tts.SubMaker()
                with open(AUDIO_FILE, "wb") as f:
                    async for chunk in communicate.stream():
                        if chunk["type"] == "audio":
                            f.write(chunk["data"])
                        elif chunk["type"] == "WordBoundary":
                            submaker.feed(chunk)
                with open(VTT_FILE, "w", encoding="utf-8") as f:
                    f.write(submaker.get_srt())
                if os.path.exists(AUDIO_FILE) and os.path.getsize(AUDIO_FILE) > 1000:
                    print(f"Voice generated with {voice}!")
                    return
            except Exception as e:
                last_err = e
                print(f"Failed ({voice}, attempt {attempt}): {e}")
                await asyncio.sleep(3)
    raise RuntimeError(f"Saari voices fail ho gayin: {last_err}")

asyncio.run(generate_voice_and_subs())

# 3. Audio length nikalna
dur_cmd = [
    "ffprobe", "-v", "error",
    "-show_entries", "format=duration",
    "-of", "default=noprint_wrappers=1:nokey=1",
    AUDIO_FILE
]
duration = float(subprocess.check_output(dur_cmd).decode().strip())
print(f"Audio duration: {duration:.2f} sec")

# 4. Trending styled SRT -> ASS subtitle styling (bada font, bold, black outline)
STYLE = (
    "FontName=Noto Sans Devanagari,"
    "FontSize=20,"
    "Bold=1,"
    "PrimaryColour=&H0000FFFF,"   # Bright Yellow text
    "OutlineColour=&H00000000,"   # Black border
    "BorderStyle=1,"
    "Outline=3,"
    "Shadow=1,"
    "Alignment=2,"                # Bottom-center
    "MarginV=180"                 # Thoda upar taaki Shorts UI se na chhupe
)

# Agar folder mein bg.mp4 ho to use karein, warna animated dark gradient background
if os.path.exists("bg.mp4"):
    bg_input = ["-stream_loop", "-1", "-i", "bg.mp4"]
    vf_filter = (
        f"scale=1080:1920:force_original_aspect_ratio=increase,"
        f"crop=1080:1920,"
        f"eq=brightness=-0.15,"
        f"subtitles={VTT_FILE}:force_style='{STYLE}'"
    )
else:
    bg_input = [
        "-f", "lavfi",
        "-i", f"gradients=s=1080x1920:d={duration}:c0=#0f0c29:c1=#302b63:c2=#24243e:speed=0.03:type=linear"
    ]
    vf_filter = f"subtitles={VTT_FILE}:force_style='{STYLE}'"

cmd = [
    "ffmpeg", "-y",
    *bg_input,
    "-i", AUDIO_FILE,
    "-t", str(duration),
    "-vf", vf_filter,
    "-c:v", "libx264", "-preset", "fast", "-crf", "23",
    "-c:a", "aac", "-b:a", "192k",
    "-pix_fmt", "yuv420p",
    "final_reel.mp4"
]

subprocess.run(cmd, check=True)
print("Done! final_reel.mp4 ban gaya hai.")
