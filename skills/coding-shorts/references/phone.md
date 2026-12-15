# One phone feed for this Mac

Publish only projects that the user opted into Wi-Fi sharing. All published projects share the same private viewing link. Each project keeps its latest run. The project root identifies the workspace, so two checkouts with the same folder name stay separate. Give them distinct workspace labels in the story. Publish from the project root.

```sh
python3 "<skill-directory>/scripts/phone.py" "<run-directory>"
```

Open `~/.coding-shorts/phone/open.png` on the Mac and scan it in Safari. Setup stays in your coding chat. The how-to video plays like a regular short. The project name switches between projects. Swipe up for another post and sideways through a photo set. Tap **Unmute** for sound. The player checks for new shorts every five seconds while visible and when you return to the tab. Tap the circular arrow at the top right to check now. Automatic updates wait while you write or send a reply. The helper uses port 8742 and the Mac's local hostname. If needed, use `--host` with the Mac's private IPv4 address. The Mac must be awake and on the same trusted Wi-Fi. Running the helper without a run restarts an existing feed after a reboot or network change. Stop the whole feed with `--stop`.

## Connect the right session

Enable replies only for projects where the user authorized direct agent handoff. A normal publish has no agent connection. For a lead Codex or Claude Code process with a known session in its environment, append `--current` to the publish command. The helper checks the ID and workspace against the local session record. If it cannot match them, it publishes view-only. Never pick the most recent session. To specify a known local session explicitly, use the following form.

```sh
python3 "<skill-directory>/scripts/phone.py" "<run-directory>" --agent claude --session-id "<actual-uuid>" --session-title "<short safe title>"
```

Use `--agent codex` for Codex. For an existing private remote link from the session, add `--session-url` to the explicit form. Only pass a real Claude Code or ChatGPT Codex HTTPS link the user has chosen to include in this feed. A link without an ID enables **Open session** only. Omit private titles or links the viewer should not see. Never infer a remote link from a local ID or create a public share.

## Pair a phone

On the Mac, run the command below once, after publishing. Pairing replaces any previous device. Keep the generated pairing QR private and on this Mac. Never include it in a video, chat attachment, repository or public link.

```sh
python3 "<skill-directory>/scripts/phone.py" --pair
```

Scan `~/.coding-shorts/phone/pair.png` with the iPhone camera. The first successful scan uses up the code. Stay in the same Safari profile at the same hostname. Bookmark the feed. A Home Screen app or private window can have separate storage. If the device loses its key, run the pairing command again.

If this workspace has opted into pstack, the reply box shows `poteto-mode`. The Mac adds the skill instruction to your text before sending. Change it with `setup-coding-shorts`.

Tap the bubble on the right. Check the agent and project in the reply panel. Type or dictate with the iPhone keyboard mic. Review the text and tap the pink arrow. Codex uses its native `codex queue --resume` command with the exact thread ID. It needs a compatible CLI and a running local app server to resume immediately. When enabling Codex replies, check `codex queue --help` and `codex app-server daemon version`. If needed, run `codex app-server daemon start` on the Mac with the user’s approval. A queued task can wait for an active turn. Claude uses `claude --print --resume` in the original workspace. Playback alone never starts work. A receipt means the task reached the queue. Check the thread for completion. If automatic resume fails, open the original thread on the Mac. Do not send the same task twice. Tasks may need attention in the original thread. Avoid putting secrets in prompts. A Codex message can briefly appear in the Mac process list. The CLI needs a signed-in account. Its normal tool permissions apply. Check the original session for progress, approvals or errors. Keep the agent installed and avoid starting a second turn in that session while it is busy.

Pairing authorizes replies to **all** connected local sessions in this feed. Revoke the phone with `python3 "<skill-directory>/scripts/phone.py" --unpair`. This leaves viewing enabled. The viewing link alone cannot send commands. A paired browser signs each request and the Mac refuses modified, expired or repeated actions. The connection uses plain HTTP. Messages and videos can be read on the network and an active attacker could change the player. Use only a trusted LAN. Never expose the server through a public tunnel or port forwarding.
