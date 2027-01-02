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
ELEVENLABS_API_KEY = (os.environ.get("ELEVENLABS_API_KEY") or "").strip()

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
        sb_request("office_messages", method="POST", data={"sender": sender, "role": role, "message": message})
    except Exception:
        pass

def generate_voice_elevenlabs(text, out_path="voice.mp3"):
    # Adam deep cinematic multilingual voice (supports Hindi via eleven_multilingual_v2)
    voice_id = "pNInz6obpgDQGcFmaJgB"
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    payload = json.dumps({
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.28, "similarity_boost": 0.88, "style": 0.85, "use_speaker_boost": True}
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST", headers={
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg"
    })
    with urllib.request.urlopen(req, timeout=60) as resp:
        with open(out_path, "wb") as f:
            f.write(resp.read())
    print("SUCCESS: Emotional ElevenLabs voiceover generated!")

async def generate_voice_edge(text, out_path="voice.mp3"):
    communicate = edge_tts.Communicate(text, "hi-IN-MadhurNeural", rate="+4%", pitch="-3Hz")
    await communicate.save(out_path)

def create_voiceover(text, out_path="voice.mp3"):
    if ELEVENLABS_API_KEY:
        try:
            generate_voice_elevenlabs(text, out_path)
            return
        except Exception as e:
            print(f"ElevenLabs fallback to edge-tts: {e}")
    print("Using edge-tts Hindi voiceover backup...")
    asyncio.run(generate_voice_edge(text, out_path))

def get_audio_duration(audio_path):
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", audio_path]
    return float(subprocess.check_output(cmd).decode().strip())

def fetch_pixabay_videos(queries, needed_clips=5):
    os.makedirs("clips", exist_ok=True)
    downloaded, seen_ids = [], set()
    for q in queries:
        if len(downloaded) >= needed_clips:
            break
        clean_q = urllib.parse.quote(q[:90])
        api_url = f"https://pixabay.com/api/videos/?key={PIXABAY_API_KEY}&q={clean_q}&per_page=8&safesearch=true"
        for attempt in range(2):
            try:
                print(f"Searching Pixabay for: {q} (attempt {attempt + 1})")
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
                    time.sleep(2.0)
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
                print(f"Pixabay warning ({q}): {e}")
                time.sleep(6 if "429" in str(e) else 2)
        time.sleep(2.0)
    return downloaded

def create_sfx_and_bgm(duration, out_audio="bgm_sfx.mp3"):
    # Deep suspense drone + rhythmic sub-bass impact hits every ~6 seconds (copyright-free SFX)
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"sine=frequency=55:duration={duration}",
        "-f", "lavfi", "-i", f"sine=frequency=82:duration={duration}",
        "-f", "lavfi", "-i", f"sine=frequency=110:duration={duration}",
        "-filter_complex",
        f"[0:a][1:a]amix=inputs=2:duration=first,lowpass=f=180,volume=0.18[drone];"
        f"[2:a]volume='if(lt(mod(t,6),0.35),0.45,0)':eval=frame,lowpass=f=140[hit];"
        f"[drone][hit]amix=inputs=2:duration=first,afade=t=in:st=0:d=1.5,afade=t=out:st={max(0,duration-2)}:d=2",
        out_audio
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def create_colorful_ass(script_text, duration, ass_path="viral_subs.ass"):
    words = script_text.split()
    chunk_size = 3
    chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)] or [script_text]
    per = duration / len(chunks)

    def fmt(s):
        h, m = int(s // 3600), int((s % 3600) // 60)
        sec, cs = int(s % 60), int((s - int(s)) * 100)
        return f"{h}:{m:02d}:{sec:02d}.{cs:02d}"

    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: YellowPop,Noto Sans Devanagari,76,&H0000FFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,6,3,2,40,40,340,1
Style: WhitePop,Noto Sans Devanagari,76,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,6,3,2,40,40,340,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header)
        for i, ch in enumerate(chunks):
            style = "YellowPop" if i % 2 == 0 else "WhitePop"
            anim = r"{\fscx85\fscy85\t(0,100,\fscx106\fscy106)\t(100,190,\fscx100\fscy100)}"
            f.write(f"Dialogue: 0,{fmt(i*per)},{fmt((i+1)*per)},{style},,0,0,0,,{anim}{ch}\n")

def render_pro_reel(raw_clips, voice_path, bgm_sfx_path, ass_path, total_duration, out_mp4="output_reel.mp4"):
    n = len(raw_clips)
    clip_dur = total_duration / n
    processed = []
    for i, clip in enumerate(raw_clips):
        p_out = f"clips/proc_{i}.mp4"
        vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=contrast=1.10:saturation=1.18"
        subprocess.run([
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", clip, "-t", f"{clip_dur:.2f}",
            "-vf", vf, "-an", "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", "-r", "30", p_out
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        processed.append(p_out)

    with open("clips/concat.txt", "w") as f:
        for p in processed:
            f.write(f"file '{os.path.basename(p)}'\n")

    merged = "clips/merged.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "clips/concat.txt", "-c", "copy", merged],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    mixed = "mixed_audio.mp3"
    subprocess.run([
        "ffmpeg", "-y", "-i", voice_path, "-i", bgm_sfx_path,
        "-filter_complex", "[0:a]volume=1.5,acompressor=threshold=-18dB:ratio=3:attack=10:release=120[v];[1:a]volume=0.38[b];[v][b]amix=inputs=2:duration=first",
        mixed
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    cta_start = max(0, total_duration - 5.0)
    vf_final = (
        f"ass={ass_path},"
        f"drawbox=x=180:y=1620:w=720:h=105:color=red@0.92:t=fill:enable='gte(t,{cta_start:.2f})',"
        f"drawtext=text='LIKE & SUBSCRIBE':fontcolor=white:fontsize=54:x=(w-text_w)/2:y=1646:enable='gte(t,{cta_start:.2f})'"
    )
    subprocess.run([
        "ffmpeg", "-y", "-i", merged, "-i", mixed,
        "-vf", vf_final,
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-c:a", "aac", "-b:a", "192k", "-shortest", out_mp4
    ], check=True)
    print(f"SUCCESS! V5 PRO Reel saved to {out_mp4}")

def main():
    print("V5 PRO Renderer started at", datetime.now().isoformat())
    orders = sb_request("video_queue?status=in.(ready_for_render,rendered)&order=id.desc&limit=1")
    if not orders:
        print("No orders found.")
        return
    order = orders[0]
    oid, topic = order["id"], order["topic"]
    full_text = f"{order.get('hook') or ''} {order.get('script') or topic}".strip()
    if "सब्सक्राइब" not in full_text and "subscribe" not in full_text.lower():
        full_text += " ऐसी ही और रहस्यमयी और जानकारी भरी वीडियो देखने के लिए इस वीडियो को लाइक करें और चैनल को सब्सक्राइब जरूर करें।"

    log_office("समीर (वीडियो एडिटर)", "वीडियो एडिटर", f"ऑर्डर #{oid} का V5 PRO रेंडर (ElevenLabs + रंगीन एनिमेटेड सबटाइटल + SFX + Like/Subscribe) शुरू!")
    create_voiceover(full_text, "voice.mp3")
    dur = get_audio_duration("voice.mp3")
    create_sfx_and_bgm(dur, "bgm_sfx.mp3")
    create_colorful_ass(full_text, dur, "viral_subs.ass")

    raw_clips = fetch_pixabay_videos(["deep space galaxy", "black hole stars", "dark universe nebula", "astronaut space", "cosmic night sky"], 5)
    if not raw_clips:
        raise RuntimeError("No clips downloaded from Pixabay.")
    render_pro_reel(raw_clips, "voice.mp3", "bgm_sfx.mp3", "viral_subs.ass", dur, "output_reel.mp4")

    sb_request(f"video_queue?id=eq.{oid}", method="PATCH", data={"status": "rendered", "video_url": f"GitHub Artifact V5 PRO (Order #{oid})"})

if __name__ == "__main__":
    main()
