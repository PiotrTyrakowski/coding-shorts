# Local narration

Use Heart for English narration. This setup runs on the computer that renders the videos. It downloads [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx) once. A phone needs only its browser.

Set up Heart once per user with Python 3.12 and FFmpeg when the user has authorized the optional model download.

```sh
python3.12 -m venv ~/.coding-shorts/voice/venv
~/.coding-shorts/voice/venv/bin/python -m pip install 'kokoro-onnx==0.4.9' Pillow
curl -fLsS https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx -o ~/.coding-shorts/voice/kokoro-v1.0.int8.onnx
curl -fLsS https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin -o ~/.coding-shorts/voice/voices-v1.0.bin
```

On Windows use the virtual environment's `Scripts/python.exe`. To reuse a local model directory, set `CODING_SHORTS_VOICE_DIR` to it and use a Python environment with Kokoro and Pillow.

## Match music to the story

Set `score` on each reel. A run can use all three arrangements. These are original instrumental tracks generated on the Mac with NumPy. They need no audio downloads or streaming account.

| Story | Score | Editing cue |
| --- | --- | --- |
| Product launch or fast feature reveal | `pulse` | Use the steady 120 BPM video beat. A half-second is one beat, or 12 frames at 24 fps. Land the reveal on a beat. |
| Narrated demo, fix or walkthrough | `launch` | Let the 100 BPM bass and strings run under Heart. Show the result during a pause in the sentence. |
| Quiet update, explanation or comparison | `mellow` | Leave space for the keys and the evidence. Give the viewer time to read. |

Default to `launch` for spoken demos and `mellow` for photos. Use `--score pulse`, `--score launch` or `--score mellow` to override the whole run. The volume drops under speech and recovers between lines. Keep a continuous beat through edits. Avoid stutters, digital glitches, chopped voices, abrupt dropouts and repeated click sequences. Keep sound effects sparse. One tap where a control locks can do more than a sound on every word.

For examples, [Baran Robin's film](https://x.com/baran__robin/status/2131546810984603878) puts percussion under sharp scale changes. His [timing notes](https://x.com/baran__robin/status/2131575518336008331) specify 120 BPM. [Nistal's demo](https://x.com/n1stal/status/2131788398826258541) pairs a steady low end with changing product scenes. [Nikhil's bird sequence](https://x.com/just_nikhil01/status/2132100460861628887) leaves much more space. Choose the rhythm that suits the footage. Use original music. Keep the narrator clear.

## Mix and listen

Keep Heart for English narration. Other local voices include `--voice af_bella` and `--voice am_michael`. Add `sounds` to a beat only when a tap, change or transition is visible. The second value is seconds after the shot starts.

```json
"sounds": [["tap", 0.6], ["chime", 1.8]]
```

Choose `tap`, `pop`, `swipe`, `chime`, `rise` or `impact`. Use `--dry` for just the voice, `--no-music` to keep voice and effects, `--instrumental` for music and effects without speech, or `--silent` for captions only. Use `--music "/path/to/song.m4a"` with a local audio file the user chooses. A streaming link cannot supply the file. Keep the original track private.

With no model, the renderer uses macOS speech or eSpeak. Use `--system-voice --voice Zosia` for an installed Polish voice. Confirm that the render reports narration before promising audio. Listen through the encoded file. Check the first word, scene boundaries, any quiet speech and the loop. If the music distracts from a word, lower it or remove a cue.

## Photo posts

Use one continuous instrumental loop for a carousel. The player keeps the beat while the viewer swipes between photos. Slide text stays on screen. The renderer skips speech synthesis for slides even if you choose a voice for the surrounding videos.

The music fits whole bars to the photo loop. Use `--music` with a local instrumental if you prefer your own music. It plays as supplied, including any vocals in the file. Use `--silent`, `--dry` or `--no-music` to make the photo post silent.
