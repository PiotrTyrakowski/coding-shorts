---
name: coding-shorts
description: Make short vertical video recaps of coding work. Use for morning catch-ups, pull request recaps, Coding Shorts setup and "what happened overnight?" requests. Also use at the start and end of substantial overnight, unattended or multi-phase coding runs, including blocked runs. Show real behavior and the current project state. Skip routine edits and text-only requests.
---

# Coding Shorts

Show what changed, how you know and what still needs the viewer's attention. Use their language. Keep the work local unless they enabled the Wi-Fi feed.

## First use

If the user invokes this skill by itself or asks for setup, follow [project setup](references/setup.md) in chat. Check existing settings, show the [short guide](assets/guide.mp4) and give the next step. Skip pairing if the Mac already has a paired phone. The companion skill is `setup-coding-shorts`. A request for a recap can start immediately.

## Record the work

The lead agent makes one feed per run. At the start of a long task, note the goal, time, starting behavior and existing edits. Record the Git commit and working tree status if available. Create a fresh private output folder outside tracked code or in an ignored directory. Keep source notes there.

Capture the behavior during normal verification. For a web flow, record the relevant window in portrait with synthetic data. For backend work, show a terminal test, trace or an animation based on verified data. Label illustrations. Capture the old behavior first when safe. Keep secrets, private data, unrelated windows and faces out of view. The renderer discards original audio.

For a retrospective, use the requested time range or the current task's boundaries. Compare the available evidence with the final files, diffs and tests. A pstack log can help you find evidence. If you lack a baseline, report what you can verify now. Never stage a failure. If nothing can be verified, explain the gap in text.

## Choose the story

Read the [editorial playbook](references/playbook.md) for a run with several changes or pull requests. Group changes that answer the same question. A checkout fix and its regression test can share one short. Give unrelated results their own short. Keep the feed under a couple of minutes.

Lead with the result the viewer cares about most. If the run failed, show the impact and the last working state. Say which checks passed, what remains untested and whether the change is local, merged or deployed. End with the decision or next action when there is one. Name the owner only if known.

Write [run.json](references/story.md) in the output folder. Aim for 10 to 25 seconds per video. Give every claim a private source. Never invent a screen, quote, time saving or number.

## Edit for a phone

Read the [shot guide](references/direction.md) before choosing the framing, movement and cuts. Default to full-screen moving footage. Start at the action. Hold long enough to read the result. Reserve manual photo posts for comparisons, logs or details worth studying at the viewer's pace. Use one instrumental track for photos. Keep narration for videos.

Read the script aloud. Remove greetings, praise, suspense, jargon and progress reports that could describe another project. Use one name for the feature and one thought per breath. Replace "We successfully improved the checkout experience" with "Two quick taps used to place two orders. Now they place one."

Give each piece of text a job. If the screen already says "Order placed", use the voice to explain why one receipt matters. Drop a headline that repeats the subtitle. Keep enough text for a muted viewer to follow the story. Remove any shot that adds no fact. Follow the user's chosen visual style when they have one.

## Sound

Choose music per short. Set `score` to `pulse` for launches, `launch` for narrated demos and `mellow` for quiet updates. See [audio setup and timing](references/audio.md). Keep a steady beat through cuts. Skip glitch effects, stutters and chopped voices. Use a single sound to mark a meaningful action. Check the final mix on a small speaker when available.

## Render and check

Resolve the skill directory from this file. Use Python 3.10+, Pillow, FFmpeg with libx264 and ffprobe. Prefer `~/.coding-shorts/voice/venv/bin/python` or the project's `.coding-shorts/voice/venv/bin/python` if installed. Heart is the default English voice. Without a local model use macOS speech, eSpeak or `--silent`. Install NumPy for instrumental photos.

```sh
python3 "<skill-directory>/scripts/render.py" "<run-directory>/run.json"
```

Check the output for speech or fallback captions. Watch each cut at phone size, once muted and once with sound. Check that the proof stays readable, the action finishes and controls leave the important details visible. Fix bad crops, clipped words and poor timing before delivery. Review the export for private data. If rendering fails, save the story and give the verified result and error in text.

Return the local `index.html`, links to the numbered MP4 files and the current project state. Flag any decision the user needs to make.

## Optional Wi-Fi feed

Only publish projects approved for Wi-Fi sharing. Run this command from the same project root each time.

```sh
python3 "<skill-directory>/scripts/phone.py" "<run-directory>"
```

Each project replaces its own posts at one private Mac address. Keep the Mac awake on trusted Wi-Fi. Anyone on the LAN with the viewing link can see all published recaps over unencrypted HTTP. Keep the link private. Never upload recaps to a public service.

Follow [phone setup](references/phone.md) for pairing, session links and stopping the feed. Append `--current` only when the user opted into replies to the originating local session. Never send a task for them or expose the pairing QR. Verify the served titles and play the new videos at the viewing address before reporting that they are live.
