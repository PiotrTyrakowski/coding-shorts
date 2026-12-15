"""Turn a grounded story in run.json into portrait videos and an offline feed."""

import argparse
import base64
import io
from array import array
from datetime import datetime
import html
from importlib.util import find_spec
import json
from math import ceil, isfinite
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

sys.dont_write_bytecode = True
from PIL import Image
from scenes import FPS, H, W, fit, layout, slide, stage, captions, subtitles, PALETTES

FFMPEG = ["ffmpeg", "-nostdin", "-v", "error", "-xerror"]
RATE = 24000
VIDEO = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
STILL = {".png", ".jpg", ".jpeg", ".webp"}
SKILL = Path(__file__).resolve().parents[1]
SCORES = ("pulse", "launch", "mellow")


def story(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    project = data["project"]
    workspace = data.get("workspace", Path.cwd().name)
    if not isinstance(workspace, str) or not workspace.isprintable() or len(workspace) > 60:
        raise ValueError("Use a short public workspace label")
    fit(project, "bold", 43, 29, 1, 605)
    if not project.strip() or len(project.splitlines()) != 1:
        raise ValueError("Use a short project name")
    stamp = datetime.fromisoformat(data["as_of"].replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Include the time zone in as_of")
    reels = []
    for reel in data["reels"]:
        style = reel.get("style", "video")
        if style not in ("video", "slides"):
            raise ValueError("Choose video or slides")
        score = reel.get("score", "mellow" if style == "slides" else "launch")
        if score not in SCORES:
            raise ValueError("Choose pulse, launch or mellow for this short")
        if "beats" in reel:
            if any(k in reel for k in ("hook", "proof", "now", "next")):
                raise ValueError("Choose either beats or the structured story fields")
            beats = reel["beats"]
            if not isinstance(beats, list) or not 2 <= len(beats) <= 7:
                raise ValueError("Use two to seven beats per reel")
        else:
            if not isinstance(reel["proof"], list) or not 1 <= len(reel["proof"]) <= 4:
                raise ValueError("Use one to four proof beats per reel")
            beats = [reel["hook"], *reel["proof"], reel["now"], reel["next"]]
        for beat in beats:
            for field in ("title", "say", "source"):
                if not isinstance(beat[field], str) or not beat[field].strip():
                    raise ValueError(f"Every beat needs a nonempty {field}")
            if set(beat) - {"title", "say", "source", "quote", "media", "start", "sounds", "crop", "shot", "palette", "speed", "captions"}:
                raise ValueError(f"Unexpected field in {beat['title']}")
            if beat.get("shot", "full") not in ("stage", "full") or beat.get("palette","ember") not in PALETTES:
                raise ValueError("Check shot and palette")
            if beat.get("captions","bottom") not in ("top","bottom","embedded"):
                raise ValueError("Choose top, bottom or embedded captions")
            if not .25 <= beat.get("speed",1) <= 4:
                raise ValueError("Choose a playback speed between 0.25 and 4")
            if "crop" in beat:
                left, top, right, bottom = beat["crop"]
                if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
                    raise ValueError("Crop uses four coordinates between zero and one")
            for kind, at in beat.get("sounds", []):
                if kind not in ("tap", "swipe", "pop", "chime", "impact", "rise") or not isfinite(at) or at < 0:
                    raise ValueError("Choose a supported sound and a nonnegative time")
            if "quote" in beat and ("media" in beat or not beat["quote"].strip()):
                raise ValueError("Use either a short quote or local media")
            if style == "slides":
                if any(k in beat for k in ("shot","start","speed","sounds","captions")):
                    raise ValueError("Photo posts use stills and continuous instrumental music")
                if "media" in beat and Path(beat["media"]).suffix.lower() not in STILL:
                    raise ValueError("Use a still photo for each slide")
                layout(beat)
            else:
                if Path(beat.get("media", "")).suffix.lower() not in VIDEO:
                    raise ValueError(f"Video needs moving footage for {beat['title']}. Use slides for still evidence.")
            if "media" in beat:
                media = (path.parent / beat["media"]).resolve()
                if not media.is_relative_to(path.parent) or not media.is_file():
                    raise ValueError("Media must be a local file inside the run folder")
                if media.parent == path.parent and media.stem.isdigit() and media.suffix.lower() == ".mp4":
                    raise ValueError("Move numbered MP4 inputs to clips/ to avoid overwriting them")
                if media.suffix.lower() not in VIDEO | STILL:
                    raise ValueError(f"Unsupported media type: {media.suffix}")
                beat["media"] = media
            if "start" in beat:
                if ("media" not in beat or beat["media"].suffix.lower() not in VIDEO
                        or not isfinite(beat["start"]) or beat["start"] < 0):
                    raise ValueError("Use start in seconds with a video")
        reels.append((style, beats, score))
    if not reels:
        raise ValueError("No reels to render")
    return project, workspace, reels


def speech(text, voice, tmp):
    words = tmp / "line.txt"
    words.write_text(text.replace("[[", "").replace("]]", ""), encoding="utf-8")
    speaker = shutil.which("say") if sys.platform == "darwin" else None
    if speaker:
        out = tmp / "line.aiff"
        cmd = [speaker, "-v", voice or "Samantha", "-r", "174", "-o", str(out)]
    else:
        speaker = shutil.which("espeak-ng") or shutil.which("espeak")
        if not speaker:
            raise ValueError("No offline speech engine")
        out = tmp / "line.wav"
        cmd = [speaker, "-v", voice or "en-us", "-s", "165", "-w", str(out)]
    out.unlink(missing_ok=True)
    sp.run([*cmd, "-f", str(words)], check=True, timeout=20)
    pcm = sp.check_output([*FFMPEG, "-i", str(out), "-ac", "1", "-ar", str(RATE),
                           "-f", "s16le", "-"], timeout=20)
    if max(array("h", pcm), default=0) < 100:
        raise ValueError("Speech engine returned empty audio")
    return pcm


def track_pcm(path, seconds):
    return sp.check_output([*FFMPEG, "-protocol_whitelist", "file", "-stream_loop", "-1",
        "-i", str(path.resolve()), "-t", str(seconds), "-vn", "-f", "s16le",
        "-ac", "1", "-ar", str(RATE), "-"])


def timing(beats, args, tmp, style, score):
    if style == "slides":
        lengths = [round(FPS*4.8*(i+1))-round(FPS*4.8*i) for i in range(len(beats))]
        if args.silent or args.no_music or args.dry:
            return lengths, b""
        if not find_spec("numpy"):
            raise ValueError("Install NumPy for instrumental slides or explicitly choose --silent")
        import soundtrack
        track = track_pcm(args.music, sum(lengths)/FPS) if args.music else None
        return lengths, soundtrack.album_music(sum(lengths), FPS, track, score)

    audio = [b""] * len(beats)
    if not args.silent and not args.instrumental:
        try:
            if find_spec("kokoro_onnx") and not args.system_voice:
                import soundtrack
                if soundtrack.MODEL.exists() and soundtrack.VOICES.exists():
                    name = args.voice or "af_heart"
                    print(f"Local Kokoro voice {name}", flush=True)
                    audio = [soundtrack.speech(b["say"], name) for b in beats]
            if not any(audio):
                audio = [speech(b["say"], args.voice, tmp) for b in beats]
        except (ValueError, OSError, sp.SubprocessError) as err:
            print(f"Using captions only. {err}", file=sys.stderr)
    lengths = []
    sound = bytearray()
    cues = []
    for beat, pcm in zip(beats, audio):
        words = len(beat["say"].split()) + len(beat.get("quote", "").split())/2
        seconds = max(2.1, words/3.2 + .47, len(beat["say"])/18 + .4, len(pcm)/(2*RATE) + .42)
        for kind, at in beat.get("sounds", []):
            if at >= seconds:
                raise ValueError(f"{kind} cue comes after the end of {beat['title']}")
            cues.append((kind, sum(lengths)/FPS + at))
        frames = ceil(seconds*FPS)
        lengths.append(frames)
        if pcm or args.instrumental:
            sound.extend((bytes(int(.32*RATE)) + pcm).ljust(frames*RATE*2//FPS, b"\0"))
    if sum(lengths) > 60*FPS:
        raise ValueError("Shorten the reel or split it into two stories under a minute")
    if sound and not args.dry and find_spec("numpy"):
        import soundtrack
        track = track_pcm(args.music, sum(lengths)/FPS) if args.music else None
        cuts = tuple(sum(lengths[:i])/FPS for i in range(1,len(lengths)))
        sound = soundtrack.mix(sound, cues, not args.no_music, track, score, cuts)
    return lengths, sound


def bounds(beat,w,h):
    x,y,r,b=beat.get("crop",(0,0,1,1))
    return round(x*w),round(y*h),round(r*w),round(b*h)


def still(beat):
    if not beat.get("media"):
        return None
    with Image.open(beat["media"]) as source:
        return source.convert("RGB").crop(bounds(beat,*source.size))


def video_frames(beat, frames):
    path = str(beat["media"])
    probe = sp.check_output(["ffprobe", "-v", "error", "-protocol_whitelist", "file",
                             "-select_streams", "v:0", "-show_entries", "stream=width,height",
                             "-of", "csv=p=0", path])
    w, h = map(int, probe.strip().split(b",")[:2])
    left,top,right,bottom=bounds(beat,w,h)
    w,h=right-left,bottom-top
    source = f"crop={w}:{h}:{left}:{top}:exact=1,setpts=(PTS-STARTPTS)/{beat.get('speed',1)},fps={FPS},"
    if beat.get("shot") == "stage":
        ratio=min(1100/w,1150/h)
        w,h=round(w*ratio),round(h*ratio)
        filters=f"scale={w}:{h}:flags=lanczos"
    elif .51 <= w/h <= .63:
        filters = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    else:
        filters = (f"split[back][front];[back]scale={W}:{H}:force_original_aspect_ratio=increase,"
                   f"crop={W}:{H},boxblur=32:2,eq=brightness=-0.25[bg];"
                   f"[front]scale={W}:1260:force_original_aspect_ratio=decrease[fg];"
                   "[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1")
    if beat.get("shot") != "stage":
        w,h=W,H
    cmd = [*FFMPEG, "-protocol_whitelist", "file", "-ss", str(beat.get("start", 0)),
           "-i", path, "-an", "-vf", source + filters, "-frames:v", str(frames),
           "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    with sp.Popen(cmd, stdout=sp.PIPE) as video:
        for i in range(frames):
            raw = video.stdout.read(3*w*h)
            if len(raw) != 3*w*h:
                raise ValueError(f"{beat['media'].name} has only {i/FPS:.1f}s usable. Need {frames/FPS:.1f}s.")
            yield Image.frombytes("RGB", (w, h), raw)
        if video.wait():
            raise ValueError(f"Failed to decode {path}")


def render(style, beats, score, args, tmp, target):
    lengths, sound = timing(beats, args, tmp, style, score)
    total = sum(lengths)
    label = ("instrumental" if style == "slides" or args.instrumental else "narrated") if sound else "captioned"
    if sound and not args.no_music and not args.dry and find_spec("numpy"):
        label += " with " + ("local music" if args.music else score)
    print(f"{target.name} • {total/FPS:.1f}s • {label}", flush=True)
    cmd = [*FFMPEG, "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{H}",
           "-framerate", str(FPS), "-i", "-"]
    if sound:
        (tmp / "sound.pcm").write_bytes(sound)
        cmd += ["-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", str(tmp / "sound.pcm"),
                "-c:a", "aac", "-b:a", "96k", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000"]
    cmd += ["-c:v", "libx264", "-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(target)]
    photos = []
    n = 0
    with sp.Popen(cmd, stdin=sp.PIPE) as encoder:
        for index, (beat, frames) in enumerate(zip(beats, lengths)):
            print(f"  {n/FPS:5.1f}s  {beat['title']}", flush=True)
            if style == "slides":
                frame = slide(beat,still(beat))
                img = io.BytesIO()
                frame.save(img, "JPEG", quality=94)
                photos.append([round(n/FPS,4),base64.b64encode(img.getvalue()).decode()])
                raw = frame.tobytes()
                for _ in range(frames):
                    encoder.stdin.write(raw)
                n += frames
                continue
            position = beat.get("captions","bottom")
            text = subtitles(beat["say"]) if position != "embedded" else None
            for i, clip in enumerate(video_frames(beat,frames)):
                staged = beat.get("shot") == "stage"
                fraction = i/(frames-1)
                frame = stage(clip,beat,i/FPS,fraction) if staged else clip
                if text:
                    captions(frame,text,fraction,position=="top",not staged)
                encoder.stdin.write(frame.tobytes())
                n += 1
        encoder.stdin.close()
        if encoder.wait():
            raise ValueError(f"Failed to encode {target.name}")
    info = json.loads(sp.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(target)]))
    stream = info["streams"][0]
    if (stream["width"], stream["height"], int(stream["nb_frames"])) != (W, H, total):
        raise ValueError("Incomplete video")
    if sound and not any(s["codec_type"] == "audio" and float(s["duration"]) >= total/FPS-.1
                         for s in info["streams"]):
        raise ValueError("Incomplete audio")
    sp.run([*FFMPEG, "-i", str(target), "-f", "null", "-"], check=True)
    return bool(sound), photos


def poster(path):
    data = sp.check_output([*FFMPEG, "-i", str(path), "-frames:v", "1", "-vf", "scale=360:-2",
                            "-f", "image2pipe", "-vcodec", "mjpeg", "-"])
    return ' poster="data:image/jpeg;base64,' + base64.b64encode(data).decode("ascii") + '"'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("story", type=Path)
    voice = parser.add_mutually_exclusive_group()
    parser.add_argument("--score", choices=SCORES,
                        help="Override each short's score with 120 BPM, cut-synced drums or quieter keys")
    voice.add_argument("--instrumental", action="store_true", help="Music and effects with captions, no speech")
    voice.add_argument("--silent", action="store_true", help="Burn in captions without local speech")
    voice.add_argument("--voice", help="Local Kokoro or system voice name")
    parser.add_argument("--system-voice", action="store_true", help="Use macOS say or eSpeak")
    music = parser.add_mutually_exclusive_group()
    music.add_argument("--music", type=Path, help="Local audio file to mix quietly under narration")
    music.add_argument("--no-music", action="store_true", help="Keep only narration and action sounds")
    parser.add_argument("--dry", action="store_true", help="Use narration without music or effects")
    args = parser.parse_args()
    if args.instrumental and (args.dry or args.no_music or not find_spec("numpy")):
        parser.error("--instrumental requires NumPy and music enabled")
    if args.music and (args.dry or args.silent or not args.music.is_file() or not find_spec("numpy")):
        parser.error("--music requires a local file, NumPy and audio enabled")
    path = args.story.resolve()
    project, workspace, reels = story(path)
    template = (SKILL / "assets/feed.html").read_text(encoding="utf-8")
    sections = []
    slides = {}
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        tmp = Path(temp)
        for i, (style, beats, score) in enumerate(reels, 1):
            name = f"{i:02d}.mp4"
            target = tmp / name
            has_audio, photos = render(style, beats, args.score or score, args, tmp, target)
            if photos:
                slides[name] = photos
            title = html.escape(" ".join(beats[0]["title"].split()))
            marker = "" if has_audio else "data-silent "
            preview = "" if photos else poster(target)
            sections.append(f'<section><video {marker}playsinline muted preload="metadata"{preview} src="{name}" '
                            f'aria-label="{title}"></video></section>')
        feed = template.replace("<!--PROJECT-->", html.escape(project))
        feed = feed.replace("<!--WORKSPACE-->", html.escape(workspace)).replace("<!--REELS-->", "\n".join(sections))
        feed = feed.replace("<!--SLIDES-->", json.dumps(slides, separators=(",", ":")))
        (tmp / "index.html").write_text(feed, encoding="utf-8")
        for video in sorted(tmp.glob("*.mp4")):
            video.replace(path.parent / video.name)
        (tmp / "index.html").replace(path.parent / "index.html")
    print(path.parent / "index.html")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, AttributeError, OSError, sp.SubprocessError) as error:
        sys.exit(f"Could not render the recap. {error}")
