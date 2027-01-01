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
    print(f"Generating dramatic Hindi voiceover with {voice}...")
    communicate = edge_tts.Communicate(text, voice, rate="+8%", pitch="-4Hz")
    await communicate.save(output_path)

def get_audio_duration(audio_path):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", audio_path
    ]
    out = subprocess.check_output(cmd).decode().strip()
    return float(out)

def download_scene_images(prompts, total_scenes=5):
    os.makedirs("scenes", exist_ok=True)
    image_paths = []
    # Fallback dark space/cinematic images from Unsplash/Pexels public URLs (No watermark)
    fallback_urls = [
        "https://images.unsplash.com/photo-1462331940025-496dfbfc7564?w=1080&h=1920&fit=crop",
        "https://images.unsplash.com/photo-1446776811953-b23d57bd21aa?w=1080&h=1920&fit=crop",
        "https://images.unsplash.com/photo-1451187580459-43490279c0fa?w=1080&h=1920&fit=crop",
        "https://images.unsplash.com/photo-1506318137071-a8e063b4bec0?w=1080&h=1920&fit=crop",
        "https://images.unsplash.com/photo-1419242902214-272b3f66ee7a?w=1080&h=1920&fit=crop"
    ]

    for i in range(total_scenes):
        p = prompts[i] if i < len(prompts) else "mysterious glowing deep space galaxy dark cinematic vertical 9:16"
        safe_p = urllib.parse.quote(f"{p}, vertical 9:16, ultra detailed, cinematic lighting, 8k, no text, no watermark")
        url = f"https://image.pollinations.ai/prompt/{safe_p}?width=1080&height=1920&nologo=true&seed={200+i}"
        out_path = f"scenes/scene_{i}.jpg"

        downloaded = False
        for try_url in [url, fallback_urls[i % len(fallback_urls)]]:
            try:
                print(f"Downloading visual {i+1} from {try_url[:45]}...")
                req = urllib.request.Request(try_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    with open(out_path, "wb") as f:
                        f.write(resp.read())
                if os.path.getsize(out_path) > 15000:
                    downloaded = True
                    break
            except Exception as e:
                print(f"Download retry warning for scene {i+1}: {e}")

        if not downloaded:
            # Final safety fallback (deep dark starfield effect instead of flat blue)
            subprocess.run([
                "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x050510:s=1080x1920:d=1",
                "-vf", "noise=alls=20:allf=t+u", "-frames:v", "1", out_path
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        image_paths.append(out_path)
    return image_paths

def create_pro_bgm(duration, out_bgm="bgm.mp3"):
    # Generate a subtle deep suspense drone BGM using FFmpeg so no copyright issues
    print("Generating copyright-free suspense background music...")
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"sine=frequency=65:duration={duration}",
        "-f", "lavfi", "-i", f"sine=frequency=98:duration={duration}",
        "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first,lowpass=f=220,volume=0.14,afade=t=in:st=0:d=2,afade=t=out:st=" + str(max(0, duration-2)) + ":d=2",
        out_bgm
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def create_srt(script_text, duration, srt_path="captions.srt"):
    words = script_text.split()
    chunk_size = 4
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

def render_video(images, audio_path, bgm_path, srt_path, total_duration, out_mp4="output_reel.mp4"):
    n = len(images)
    scene_dur = total_duration / n
    fps = 30
    frames_per_scene = int(scene_dur * fps) + 1

    clip_paths = []
    for i, img in enumerate(images):
        clip = f"scenes/clip_{i}.mp4"
        zoom_expr = f"min(zoom+0.0015,1.18)" if i % 2 == 0 else f"if(lte(zoom,1.0),1.18,max(1.001,zoom-0.0015))"
        vf = (
            f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            f"zoompan=z='{zoom_expr}':d={frames_per_scene}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"
        )
        print(f"Rendering animated scene {i+1}/{n}...")
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", img,
            "-t", f"{scene_dur:.2f}",
            "-vf", vf,
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps),
            clip
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        clip_paths.append(clip)

    with open("scenes/concat.txt", "w") as f:
        for c in clip_paths:
            f.write(f"file '{os.path.basename(c)}'\n")

    raw_video = "scenes/raw_video.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "scenes/concat.txt",
        "-c", "copy", raw_video
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Mix voice + suspense BGM
    mixed_audio = "mixed_audio.mp3"
    subprocess.run([
        "ffmpeg", "-y", "-i", audio_path, "-i", bgm_path,
        "-filter_complex", "[0:a]volume=1.35[v];[1:a]volume=0.35[b];[v][b]amix=inputs=2:duration=first",
        mixed_audio
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Pro Viral Subtitles (Bold White with dark box background & thick outline)
    sub_style = (
        "FontName=Noto Sans Devanagari,FontSize=22,Bold=1,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BackColour=&H90000000,"
        "BorderStyle=3,Outline=2,Shadow=0,Alignment=2,MarginV=160"
    )
    print("Rendering final Full-HD Reel with Mixed Audio & Pro Boxed Subtitles...")
    subprocess.run([
        "ffmpeg", "-y", "-i", raw_video, "-i", mixed_audio,
        "-vf", f"subtitles={srt_path}:force_style='{sub_style}'",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-c:a", "aac", "-b:a", "192k", "-shortest",
        out_mp4
    ], check=True)
    print(f"SUCCESS! Final V2 video saved to {out_mp4}")

def main():
    print("Pro Video Renderer V2 started at", datetime.now().isoformat())
    orders = sb_request("video_queue?status=in.(ready_for_render,rendered)&order=id.desc&limit=1")
    if not orders:
        print("No orders found in Supabase.")
        return

    order = orders[0]
    oid = order["id"]
    topic = order["topic"]
    hook = order.get("hook") or ""
    script = order.get("script") or topic
    full_text = f"{hook} {script}".strip()

    visual_prompts = [
        f"{topic} mysterious glowing deep space scene 1",
        f"{topic} dramatic dark black hole stars scene 2",
        f"{topic} cosmic nebula astronaut space scene 3",
        f"{topic} futuristic galaxy universe scene 4",
        f"{topic} epic cinematic outer space finale scene 5"
    ]
    if os.path.exists("latest_video_brief.json"):
        try:
            with open("latest_video_brief.json", "r", encoding="utf-8") as f:
                brief = json.load(f)
                if brief.get("visual_prompts"):
                    visual_prompts = brief["visual_prompts"]
        except Exception:
            pass

    log_office("समीर (वीडियो एडिटर)", "वीडियो एडिटर", f"ऑर्डर #{oid} का नया V2 प्रोफ़ेशनल रेंडर शुरू (5 सीन + BGM + बॉक्स सबटाइटल)!")
    asyncio.run(generate_voice(full_text, "voice.mp3"))
    dur = get_audio_duration("voice.mp3")
    create_pro_bgm(dur, "bgm.mp3")

    images = download_scene_images(visual_prompts, total_scenes=5)
    create_srt(full_text, dur, "captions.srt")
    render_video(images, "voice.mp3", "bgm.mp3", "captions.srt", dur, "output_reel.mp4")

    sb_request(f"video_queue?id=eq.{oid}", method="PATCH", data={
        "status": "rendered",
        "video_url": f"GitHub Artifact V2 (Order #{oid} - output_reel.mp4)"
    })
    log_office("समीर (वीडियो एडिटर)", "वीडियो एडिटर", f"बॉस! ऑर्डर #{oid} का V2 HD वीडियो (BGM और 5 सीन के साथ) तैयार है!")

if __name__ == "__main__":
    main()
