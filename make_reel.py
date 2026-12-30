import os
import json
import asyncio
import subprocess
from google import genai
import edge_tts

# Apni Gemini API key yahan environment variable se lega
API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise ValueError("GEMINI_API_KEY set nahi hai!")

client = genai.Client(api_key=API_KEY)

print("1/4: Gemini se topic aur Hindi script likhwa rahe hain...")
prompt = """
Ek trending aur interesting Hindi Fact par YouTube Short / Instagram Reel ke liye content do.
Sirf valid JSON format mein reply karo, koi extra text mat likho:
{
  "title": "Catchy Hindi/Hinglish title (60 char ke andar)",
  "script": "30 second ki natural Hindi voiceover script, sirf bolne wala text, koi emoji ya bracket nahi",
  "hashtags": "#shorts #facts #hindi #viral #knowledge"
}
"""
response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt
)

raw = response.text.strip()
if raw.startswith("```"):
    raw = raw.split("```")[1]
    if raw.startswith("json"):
        raw = raw[4:]
data = json.loads(raw.strip())

title = data["title"]
script_text = data["script"]
hashtags = data["hashtags"]

print(f"Title: {title}")

# Title & hashtags save karein
with open("post_info.txt", "w", encoding="utf-8") as f:
    f.write(f"TITLE:\n{title}\n\nHASHTAGS:\n{hashtags}\n\nSCRIPT:\n{script_text}\n")

print("2/4: Edge-TTS se Hindi voiceover bana rahe hain...")
async def generate_voice():
    communicate = edge_tts.Communicate(script_text, voice="hi-IN-MadhurNeural")
    await communicate.save("voice.mp3")

asyncio.run(generate_voice())

print("3/4: Audio length check kar rahe hain...")
dur_out = subprocess.check_output([
    "ffprobe", "-v", "error", "-show_entries", "format=duration",
    "-of", "default=noprint_wrappers=1:nokey=1", "voice.mp3"
]).decode().strip()
duration = str(round(float(dur_out) + 0.5, 2))

print(f"4/4: FFmpeg se final_reel.mp4 ({duration}s) bana rahe hain...")
if os.path.exists("bg.mp4"):
    cmd = [
        "ffmpeg", "-y", "-stream_loop", "-1", "-i", "bg.mp4", "-i", "voice.mp3",
        "-t", duration, "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        "-c:v", "libx264", "-preset", "fast", "-c:a", "aac", "-shortest", "final_reel.mp4"
    ]
else:
    # Agar bg.mp4 nahi hai to clean dark-blue vertical background khud banayega
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=#0f172a:s=1080x1920:d={duration}:r=30",
        "-i", "voice.mp3", "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", "final_reel.mp4"
    ]

subprocess.run(cmd, check=True)
print("DONE! Aapka video 'final_reel.mp4' aur info 'post_info.txt' ready hai.")
