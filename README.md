# Coding Shorts

I spent an hour scrolling TikTok in bed one morning. I wondered if I could scroll through what my coding agent had done overnight.

Coding Shorts turns a coding run into short vertical videos. Watch a double tap place two orders, see the fix, and find out whether anyone tested a network retry.

<p align="center"><img src="docs/checkout.gif" width="252" alt="The same two taps place two orders before the fix and one after it."></p>

[Watch the phone walkthrough](skills/coding-shorts/assets/guide.mp4)

## Make your first short

Run this in your project with GitHub access to this repository. Choose your agent and select both `coding-shorts` and `setup-coding-shorts`.

```sh
npx skills add PiotrTyrakowski/coding-shorts
```

Alternatively, clone this repo and run `python3 install.py --user` from its root. This installs both skills for Codex, Claude Code, and Cursor. Other agents can read [SKILL.md](skills/coding-shorts/SKILL.md) directly. Coding Shorts works without pstack.

For local rendering, install Python 3.10 or later and FFmpeg with `libx264` and `ffprobe`. Add Pillow for rendering and NumPy for music.

```sh
python3 -m venv ~/.coding-shorts/voice/venv
~/.coding-shorts/voice/venv/bin/python -m pip install Pillow numpy
```

Try this in a new chat in a project with recent changes.

> Use Coding Shorts to recap my last commit. Show the change in action, run the relevant test, and tell me what still needs work.

Open the local `index.html` to watch the feed or play a numbered MP4. Videos use captions and [optional narration](skills/coding-shorts/references/audio.md). Swipe through photo comparisons at your own pace with music only.

## Wake up to a recap

Ask your agent to run `setup-coding-shorts` in the project. Recaps stay local by default. Automatic mode adds instructions to `AGENTS.md` and `CLAUDE.md` so your agent records evidence during long runs. Start the task before bed and keep the computer awake.

For the [phone feed](skills/coding-shorts/references/phone.md), keep your Mac and phone on trusted Wi-Fi. Anyone on that network with the link can watch all shared projects over unencrypted HTTP. Enable sharing only for projects you want in that feed.

After the first publish, open the viewing link in Safari and bookmark it. The feed shows the latest recap from each project and refreshes automatically. No phone app is required.

Optional [phone pairing](skills/coding-shorts/references/phone.md#pair-a-phone) requires Swift on the Mac. Pairing lets you type or dictate a follow-up for any connected Codex or Claude Code session. If Codex queues a task but cannot resume, open the original thread on your Mac.

## Run the tests

From a clone on macOS, run the audio and phone tests with the Python environment above. The phone tests use local stand-ins for both agents.

```sh
~/.coding-shorts/voice/venv/bin/python -m unittest discover -s tests -v
```
