import os
import time
import json
import asyncio
import urllib.request
import urllib.parse
import subprocess
from datetime import datetime
import edge_tts

SUPABASE_URL = "https://tcolfrcsmdhonnztkqow.supabase.co"
SUPABASE_KEY = "sb_publishable_A4mOfsXEZ3vLUVjXkQH13w_9QWXb_70"
PIXABAY_API_KEY = (os.environ.get("PIXABAY_API_KEY") or "59533595-c757767d226f97ace56440beb").strip()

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

def fetch_pixabay_videos(queries, needed_clips=5):
    os.makedirs("clips", exist_ok=True)
    downloaded = []
    seen_ids = set()

    for q in queries:
        if len(downloaded) >= needed_clips:
            break
        clean_q = urllib.parse.quote(q[:90])
        api_url = f"https://pixabay.com/api/videos/?key={PIXABAY_API_KEY}&q={clean_q}&per_page=8&safesearch=true"
        for attempt in range(2):
            try:
                print(f"Searching Pixabay live videos for: {q} (attempt {attempt + 1})")
                req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
                with urllib.request.urlopen(req, timeout=25) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                for hit in data.get("hits", []):
                    vid_id = hit.get("id")
                    if vid_id in seen_ids:
                        continue
                    vids = hit.get("videos", {})
                    chosen = vids.get("medium") or vids.get("large") or vids.get("small")
                    if not chosen or not chosen.get("url"):
                        continue
                    out_path = f"clips/raw_{len(downloaded)}.mp4"
                    print(f"Downloading live clip #{len(downloaded)+1} (id={vid_id})...")
                    time.sleep(1.5)
                    vreq = urllib.request.Request(chosen["url"], headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
                    with urllib.request.urlopen(vreq, timeout=45) as vresp:
                        with open(out_path, "wb") as f:
                            f.write(vresp.read())
                    if os.path.getsize(out_path) > 50000:
                        downloaded.append(out_path)
                        seen_ids.add(vid_id)
                    if len(downloaded) >= needed_clips:
                        break
                break
            except Exception as e:
                print(f"Pixabay search error for '{q}': {e}")
                if "429" in str(e):
                    print("Rate limited (429) — waiting 6 seconds before retry...")
                    time.sleep(6)
                else:
                    time.sleep(2)
        time.sleep(1.5)

    return downloaded

def create_pro_bgm(duration, out_bgm="bgm.mp3"):
    print("Generating copyright-free suspense background music...")
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"sine=frequency=65:duration={duration}",
        "-f", "lavfi", "-i", f"sine=frequency=98:duration={duration}",
        "-filter_complex", f"[0:a][1:a]amix=inputs=2:duration=first,lowpass=f=220,volume=0.14,afade=t=in:st=0:d=2,afade=t=out:st={max(0, duration-2)}:d=2",
        out_bgm
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def render_live_video(raw_clips, audio_path, bgm_path, total_duration, out_mp4="output_reel.mp4"):
    n = len(raw_clips)
    clip_dur = total_duration / n
    fps = 30
    processed = []

    for i, clip in enumerate(raw_clips):
        p_out = f"clips/proc_{i}.mp4"
        print(f"Trimming & cropping live clip {i+1}/{n} to 1080x1920 vertical...")
        vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=contrast=1.08:saturation=1.15"
        subprocess.run([
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", clip,
            "-t", f"{clip_dur:.2f}",
            "-vf", vf,
            "-an", "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", "-r", str(fps),
            p_out
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        processed.append(p_out)

    with open("clips/concat.txt", "w") as f:
        for p in processed:
            f.write(f"file '{os.path.basename(p)}'\n")

    merged = "clips/merged_live.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "clips/concat.txt",
        "-c", "copy", merged
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    mixed_audio = "mixed_audio.mp3"
    subprocess.run([
        "ffmpeg", "-y", "-i", audio_path, "-i", bgm_path,
        "-filter_complex", "[0:a]volume=1.35[v];[1:a]volume=0.35[b];[v][b]amix=inputs=2:duration=first",
        mixed_audio
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Clean Instagram-style top badge only (no clutter subtitles)
    top_badge = "drawbox=x=40:y=60:w=280:h=58:color=red@0.88:t=fill,drawtext=text='PART 1 | LIVE':fontcolor=white:fontsize=30:x=68:y=75"
    print("Rendering final LIVE B-Roll Reel (No Watermark)...")
    subprocess.run([
        "ffmpeg", "-y", "-i", merged, "-i", mixed_audio,
        "-vf", top_badge,
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-c:a", "aac", "-b:a", "192k", "-shortest",
        out_mp4
    ], check=True)
    print(f"SUCCESS! Final LIVE video saved to {out_mp4}")

def main():
    print("Live Video Renderer V3 (Pixabay B-Roll) started at", datetime.now().isoformat())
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

    # Smart video search keywords (English works best on Pixabay)
    search_queries = ["deep space galaxy", "black hole stars", "dark universe nebula", "astronaut space", "cosmic night sky"]

    log_office("समीर (वीडियो एडिटर)", "वीडियो एडिटर", f"ऑर्डर #{oid} के लिए असली लाइव वीडियो क्लिप्स (Pixabay) डाउनलोड और एडिट हो रहे हैं!")
    asyncio.run(generate_voice(full_text, "voice.mp3"))
    dur = get_audio_duration("voice.mp3")
    create_pro_bgm(dur, "bgm.mp3")

    raw_clips = fetch_pixabay_videos(search_queries, needed_clips=5)
    if not raw_clips:
        raise RuntimeError("Could not download any live video clips from Pixabay.")

    render_live_video(raw_clips, "voice.mp3", "bgm.mp3", dur, "output_reel.mp4")

    sb_request(f"video_queue?id=eq.{oid}", method="PATCH", data={
        "status": "rendered",
        "video_url": f"GitHub Artifact V3 LIVE (Order #{oid} - output_reel.mp4)"
    })
    log_office("समीर (वीडियो एडिटर)", "वीडियो एडिटर", f"बॉस! ऑर्डर #{oid} का असली लाइव वीडियो (5 चलने वाले क्लिप्स + BGM + साफ़ लुक) तैयार है!")

if __name__ == "__main__":
    main()
