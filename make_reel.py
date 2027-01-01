import os
import json
import asyncio
import urllib.request
import urllib.parse
import subprocess
from datetime import datetime
import edge_tts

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
        sb_request("office_messages", method="POST", data={
            "sender": sender,
            "role": role,
            "message": message
        })
    except Exception as e:
        print(f"Log warning: {e}")

async def generate_voice(text, output_path="voice.mp3", voice="hi-IN-MadhurNeural"):
    print(f"Generating Hindi voiceover with {voice}...")
    communicate = edge_tts.Communicate(text, voice, rate="+5%")
    await communicate.save(output_path)

def get_audio_duration(audio_path):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", audio_path
    ]
    out = subprocess.check_output(cmd).decode().strip()
    return float(out)

def download_scene_images(prompts, total_scenes=3):
    os.makedirs("scenes", exist_ok=True)
    image_paths = []
    for i in range(total_scenes):
        p = prompts[i] if i < len(prompts) else "mysterious glowing deep space galaxy dark cinematic vertical 9:16"
        safe_p = urllib.parse.quote(f"{p}, vertical 9:16, cinematic lighting, 8k, no text, no watermark")
        url = f"https://image.pollinations.ai/prompt/{safe_p}?width=1080&height=1920&nologo=true&seed={100+i}"
        out_path = f"scenes/scene_{i}.jpg"
        try:
            print(f"Downloading AI visual {i+1}...")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                with open(out_path, "wb") as f:
                    f.write(resp.read())
            if os.path.getsize(out_path) > 5000:
                image_paths.append(out_path)
                continue
        except Exception as e:
            print(f"Image download fallback for scene {i+1}: {e}")

        # Fallback: Create a clean dark cinematic gradient image using FFmpeg
        colors = ["0x0f172a", "0x1e1b4b", "0x020617"]
        c = colors[i % len(colors)]
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c={c}:s=1080x1920:d=1",
            "-frames:v", "1", out_path
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        image_paths.append(out_path)

    return image_paths

def create_srt(script_text, duration, srt_path="captions.srt"):
    words = script_text.split()
    chunk_size = 5
    chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)]
    if not chunks:
        chunks = [script_text]

    per_chunk = duration / len(chunks)

    def fmt(sec):
        hrs = int(sec // 3600)
        mins = int((sec % 3600) // 60)
        s = int(sec % 60)
        ms = int((sec - int(sec)) * 1000)
        return f"{hrs:02d}:{mins:02d}:{s:02d},{ms:03d}"

    with open(srt_path, "w", encoding="utf-8") as f:
        for idx, ch in enumerate(chunks):
            start = idx * per_chunk
            end = (idx + 1) * per_chunk
            f.write(f"{idx+1}\n{fmt(start)} --> {fmt(end)}\n{ch}\n\n")

def render_video(images, audio_path, srt_path, total_duration, out_mp4="output_reel.mp4"):
    n = len(images)
    scene_dur = total_duration / n
    fps = 30
    frames_per_scene = int(scene_dur * fps) + 1

    # Build individual animated clips (Smooth Ken Burns Zoom)
    clip_paths = []
    for i, img in enumerate(images):
        clip = f"scenes/clip_{i}.mp4"
        zoom_expr = f"min(zoom+0.0012,1.15)" if i % 2 == 0 else f"if(lte(zoom,1.0),1.15,max(1.001,zoom-0.0012))"
        vf = (
            f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            f"zoompan=z='{zoom_expr}':d={frames_per_scene}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"
        )
        print(f"Rendering clip {i+1}/{n} with Ken Burns zoom...")
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", img,
            "-t", f"{scene_dur:.2f}",
            "-vf", vf,
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps),
            clip
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        clip_paths.append(clip)

    # Concat clips
    with open("scenes/concat.txt", "w") as f:
        for c in clip_paths:
            f.write(f"file '{os.path.basename(c)}'\n")

    raw_video = "scenes/raw_video.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "scenes/concat.txt",
        "-c", "copy", raw_video
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Add Audio + Styled Hindi Subtitles (Yellow bold with dark outline)
    print("Adding Hindi Voiceover & Styled Subtitles...")
    sub_style = "FontName=Noto Sans Devanagari,FontSize=20,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=120"
    subprocess.run([
        "ffmpeg", "-y", "-i", raw_video, "-i", audio_path,
        "-vf", f"subtitles={srt_path}:force_style='{sub_style}'",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "aac", "-b:a", "192k", "-shortest",
        out_mp4
    ], check=True)
    print(f"SUCCESS! Final video saved to {out_mp4}")

def main():
    print("Pro Video Renderer (make_reel.py) started at", datetime.now().isoformat())
    orders = sb_request("video_queue?status=eq.ready_for_render&order=id.desc&limit=1")
    if not orders:
        print("No 'ready_for_render' orders found in Supabase.")
        return

    order = orders[0]
    oid = order["id"]
    topic = order["topic"]
    hook = order.get("hook") or ""
    script = order.get("script") or topic
    full_text = f"{hook} {script}".strip()

    # Load detailed visual prompts if available
    visual_prompts = [
        f"{topic} mysterious cinematic deep dark scene 1",
        f"{topic} dramatic glowing space universe scene 2",
        f"{topic} stunning ultra detailed epic scene 3"
    ]
    if os.path.exists("latest_video_brief.json"):
        try:
            with open("latest_video_brief.json", "r", encoding="utf-8") as f:
                brief = json.load(f)
                if brief.get("visual_prompts"):
                    visual_prompts = brief["visual_prompts"]
        except Exception:
            pass

    log_office("समीर (वीडियो एडिटर)", "वीडियो एडिटर", f"ऑर्डर #{oid} की असली 1080×1920 वीडियो रेंडरिंग शुरू हो गई है!")
    asyncio.run(generate_voice(full_text, "voice.mp3"))
    dur = get_audio_duration("voice.mp3")
    print(f"Audio duration: {dur:.2f} seconds")

    images = download_scene_images(visual_prompts, total_scenes=3)
    create_srt(full_text, dur, "captions.srt")
    render_video(images, "voice.mp3", "captions.srt", dur, "output_reel.mp4")

    sb_request(f"video_queue?id=eq.{oid}", method="PATCH", data={
        "status": "rendered",
        "video_url": f"GitHub Artifact (Order #{oid} - output_reel.mp4)"
    })
    log_office("समीर (वीडियो एडिटर)", "वीडियो एडिटर", f"बॉस! ऑर्डर #{oid} का Full-HD बिना वॉटरमार्क वीडियो तैयार हो गया है। GitHub Actions के Artifacts से डाउनलोड कर लें!")
    log_office("राहुल (सबटाइटल/कैप्शन)", "सबटाइटल/कैप्शन", "पीले और काले बॉर्डर वाले साफ़ हिंदी सबटाइटल जुड़ चुके हैं।")

if __name__ == "__main__":
    main()
