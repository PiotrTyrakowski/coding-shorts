# Set up a project in chat

Use `$setup-coding-shorts` in Codex, `/setup-coding-shorts` in Claude Code, or ask any agent for "Coding Shorts setup". Run these steps from the project root. Resolve `SETUP` to [setup.py](../scripts/setup.py) next to this guide.

## Check the current setup

Run `python3 SETUP --status`. Tell the user what is available, how this project publishes, and whether the Mac already has a paired phone. Show the [how-to video](../assets/guide.mp4) from the installed skill, if present. Keep the walkthrough in chat.

## Choose a mode

Reuse explicit choices. For a new project with no choice yet, ask which outcome the user wants. Use the agent's question tool when available. Explain that all published projects share one viewing address on trusted Wi-Fi. Paired replies can start work in matching local sessions.

| Desired outcome | Command |
| --- | --- |
| Make a video when asked | Use the installed skill directly |
| Finish long runs with local videos | `python3 SETUP --project . --auto` |
| Also show these videos on the Mac's feed | `python3 SETUP --project . --auto --wifi` |
| Also allow the paired phone to resume the matching session | `python3 SETUP --project . --auto --wifi --replies` |

Automatic modes add instructions to AGENTS.md and CLAUDE.md. The commands add missing instructions. They preserve earlier opt-ins. If the user asks to turn a feature off, remove only its corresponding Coding Shorts instructions from both files. Republish view-only to disconnect an existing session. Stopping the entire Mac feed affects other projects.

If replies are enabled and status found `poteto-mode`, offer a second choice for this project. Ask whether phone tasks should use pstack's `poteto-mode` or the normal agent prompt. Keep the current setting unless the user chooses a change. Append `--poteto` or `--no-poteto` to the project command. To change only this preference, use `python3 SETUP --project . --poteto` or `--no-poteto`. The preference lives on this Mac and applies only to agents with that skill installed. Without pstack, leave prompts unchanged.

## Finish setup

1. Run `python3 SETUP --status` again. Report the resulting settings. If there is no evidence for a recap yet, explain how to request the first one. Use [audio setup](audio.md) for missing narration.
2. After an approved first publish, follow [phone setup](phone.md). For viewing alone, show where to open the viewing QR on the Mac. For direct replies, skip pairing if the Mac is already paired. Otherwise reuse an existing private pairing QR or generate one with `phone.py --pair` on the Mac. Tell the user to open `~/.coding-shorts/phone/pair.png` locally and scan it once. Never attach that image to the chat or share its contents. Never replace a pairing during an ordinary update.
3. Tell the user which project the next short will cover. Mention that the speech bubble lets them type or dictate a task, check the text and send. Verify against the original session when the user actually sends something. Never send a real test prompt for them.

To install across projects, run `python3 SETUP --user`. For an explicit update from a newer distribution, append `--upgrade`. The installer saves replaced copies under `~/.coding-shorts/backups`. Other agents can read SKILL.md directly. No pstack installation is needed.
