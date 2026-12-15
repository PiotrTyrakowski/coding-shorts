"""Install a standalone copy of Coding Shorts for local coding agents."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
ROOT = SOURCE.parents[1]
TRIGGER = """## Coding Shorts

For overnight, unattended or substantial multi-phase coding tasks, the lead
agent should read `.agents/skills/coding-shorts/SKILL.md` at the start. Capture
evidence during normal verification. Before the final handoff, even if blocked,
follow that skill once to produce a local video recap. Skip routine edits,
subagent tasks and runs where the user declines video.
"""

WIFI = """The user opted into the project's private Wi-Fi feed. After checking the
finished videos for sensitive material, run the following command from this
project root on the Mac. Replace RUN with the folder containing the new feed.

```sh
python3 .agents/skills/coding-shorts/scripts/phone.py "RUN"
```

Keep the shared Mac address in place across runs. Keep the link private. If
sharing fails, keep the videos locally and report the gap. Never use a public
tunnel or cloud upload as a fallback.
"""

REPLIES = """The user authorized the paired phone to resume the lead agent's matching
local session for this project. Append `--current` to the publish command.
If the environment lacks the ID and the lead knows its exact session UUID,
use the explicit binding in the skill's phone guide. Otherwise publish
view-only. Never rotate the pairing code during a routine refresh.
"""


def install(target, source, upgrade):
    if target.resolve() == source.resolve():
        return
    if target.exists() or target.is_symlink():
        if target.is_dir() and identical(target, source):
            return
        marker = target / "SKILL.md"
        if not (upgrade and not target.is_symlink() and marker.is_file() and
                f"name: {source.name}" in marker.read_text().splitlines()[:5]):
            raise SystemExit(f"Another skill already exists at {target}. Left it unchanged.")
        backups = Path.home() / ".coding-shorts/backups"
        backups.mkdir(mode=0o700, parents=True, exist_ok=True)
        backup = Path(tempfile.mkdtemp(dir=backups)) / target.name
        target.rename(backup)
        print(f"Saved previous copy in {backup}")
    target.parent.mkdir(parents=True, exist_ok=True)
    base = target.parents[2]
    if source.parent == base / ".agents/skills" or base == ROOT:
        relative = Path("../..") / source.relative_to(base)
        try:
            target.symlink_to(relative, target_is_directory=True)
            return
        except (OSError, NotImplementedError):
            pass
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))


def identical(left, right):
    def files(path):
        return {p.relative_to(path): p.read_bytes() for p in path.rglob("*")
                if p.is_file() and p.suffix != ".pyc" and p.name != ".DS_Store"}
    return files(left) == files(right)


def poteto_available(base, agent):
    paths = (".agents", ".codex") if agent == "codex" else (".claude",)
    return any((root / harness / "skills/poteto-mode/SKILL.md").is_file()
               for root in (base, Path.home()) for harness in paths)


def preference(base):
    group = hashlib.sha256(os.fsencode(base.resolve())).hexdigest()[:20]
    return Path.home() / ".coding-shorts/poteto" / group


def set_poteto(base, enabled):
    flag = preference(base)
    if enabled:
        flag.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        flag.touch(mode=0o600, exist_ok=True)
    else:
        flag.unlink(missing_ok=True)


def paired():
    try:
        info = json.loads((Path.home() / ".coding-shorts/phone/.device.json").read_bytes())
    except (OSError, ValueError):
        return False
    return isinstance(info, dict) and isinstance(info.get("key"), str) and len(info["key"]) == 64


def overview(base):
    text = [(base / n).read_text(encoding="utf-8") if (base / n).is_file() else ""
            for n in ("AGENTS.md", "CLAUDE.md")]
    print(f"Coding Shorts · {base.name}")
    locations = {"Codex": (".agents", ".codex"), "Claude Code": (".claude",),
                 "Cursor": (".agents", ".cursor")}
    for agent, folders in locations.items():
        for skill in ("coding-shorts", "setup-coding-shorts"):
            scope = "missing"
            for name, root in (("project", base), ("user", Path.home())):
                if any((root / folder / "skills" / skill / "SKILL.md").is_file() for folder in folders):
                    scope = name
                    break
            print(f"  {agent} {skill}  {scope}")
    for name, rule in (("Long runs", TRIGGER), ("Wi-Fi feed", WIFI), ("Agent replies", REPLIES)):
        count = sum(rule in content for content in text)
        print(f"  {name}  {('off', 'partial', 'on')[count]}")
    for tool in ("ffmpeg", "ffprobe", "codex", "claude"):
        print(f"  {tool}  {'found' if shutil.which(tool) else 'missing'}")
    voice = Path(".coding-shorts/voice")
    found = any(all((root / voice / name).is_file() for name in
                    ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin")) for root in (base, Path.home()))
    print("  Heart voice files  " + ("found" if found else "optional download"))
    print("  Mac paired  " + ("yes" if paired() else "no"))
    print("  Pairing QR ready  " + ("yes" if (Path.home() / ".coding-shorts/phone/pair.png").is_file() else "no"))
    agents = [name for name in ("codex", "claude") if poteto_available(base, name)]
    print("  poteto-mode available  " + (", ".join(agents) or "no"))
    print("  Phone prompts use poteto-mode  " + ("on" if agents and preference(base).is_file() else "off"))
    print("Choose manual recaps, automatic local recaps, Wi-Fi viewing, or paired replies.")
    print("Read references/setup.md for the matching command.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--status", action="store_true", help="Inspect setup in the current folder without writing")
    scope.add_argument("--project", type=Path, help="Install into this project")
    scope.add_argument("--user", action="store_true", help="Make the skill available in local projects")
    parser.add_argument("--auto", action="store_true", help="Add an overnight handoff rule to this project's AGENTS.md and CLAUDE.md")
    parser.add_argument("--wifi", action="store_true", help="Ask the lead agent to refresh this project’s local Mac phone feed after long runs")
    parser.add_argument("--replies", action="store_true", help="Allow paired replies to this project’s originating session")
    parser.add_argument("--poteto", action=argparse.BooleanOptionalAction, help="Use poteto-mode for this project's phone prompts")
    parser.add_argument("--upgrade", action="store_true", help="Back up and replace older copies of these skills")
    args = parser.parse_args()
    if args.poteto is not None and not args.project:
        parser.error("--poteto and --no-poteto apply to one --project")
    if args.status:
        overview(Path.cwd())
        return
    if args.replies and not args.wifi:
        parser.error("--replies requires --wifi")
    if args.wifi and not args.auto:
        parser.error("--wifi requires --project and --auto")
    base = Path.home() if args.user else args.project.resolve()
    if args.auto and args.user:
        parser.error("--auto requires --project")
    if not base.is_dir():
        parser.error("Choose an existing project directory")
    if args.poteto and not any(poteto_available(base, name) for name in ("codex", "claude")):
        parser.error("No poteto-mode skill found for Codex or Claude. Leave it off for this project.")
    for source in (SOURCE, SOURCE.with_name("setup-coding-shorts")):
        if not (source / "SKILL.md").is_file():
            continue
        shared = base / ".agents/skills" / source.name
        install(shared, source, args.upgrade)
        for agent in (".claude", ".cursor"):
            install(base / agent / "skills" / source.name, shared, args.upgrade)
    print(f"Installed Coding Shorts in {base}")
    if args.auto:
        for name in ("AGENTS.md", "CLAUDE.md"):
            path = base / name
            if path.is_symlink():
                raise SystemExit(f"Refusing to edit linked instructions at {path}")
            old = path.read_text(encoding="utf-8") if path.exists() else ""
            if "## Coding Shorts" in old and TRIGGER not in old:
                raise SystemExit(f"Existing Coding Shorts rule at {path}. Left it unchanged.")
            rules = [TRIGGER]
            if args.wifi:
                rules.append(WIFI)
            if args.replies:
                rules.append(REPLIES)
            additions = [part for part in rules if part not in old]
            if not additions:
                continue
            with path.open("a", encoding="utf-8") as file:
                file.write(("\n\n" if old else "") + "\n".join(additions))
            print(f"Added the handoff rule to {path}")
    if args.poteto is not None:
        set_poteto(base, args.poteto)
        print("Phone prompts use poteto-mode  " + ("on" if args.poteto else "off"))
    if args.user:
        print("Open a new project and ask your agent to run setup-coding-shorts.")
    elif args.replies:
        print("Ask for a recap. " + ("Your phone is already paired." if paired() else "Pair your phone on the Mac once."))
    elif args.wifi:
        print("Ask for a recap. Scan the viewing QR on your Mac to open the shared feed.")
    else:
        print("Ask your agent to make a local recap with coding-shorts.")


if __name__ == "__main__":
    main()
