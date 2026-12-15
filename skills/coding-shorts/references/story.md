# Story format

Write one UTF-8 JSON object. Set `as_of` to the last status check with its UTC offset. Order reels by consequence. The first should answer the biggest question even if the viewer stops there.

For a flexible cut, use a `beats` array with two to seven shots in any order. Keep a verifiable outcome and the current state. Include a next step only when one exists. A two-shot story might show the result and then replay the action that produced it.

```json
{
  "project": "Bookshop",
  "workspace": "web-checkout",
  "as_of": "2026-03-19T07:10:00+01:00",
  "reels": [{
    "score": "launch",
    "beats": [
      {"title": "One receipt", "say": "Two taps. One order in the local test.", "media": "clips/after.webm", "start": 4, "source": "Local run, order count"},
      {"title": "Replay", "say": "Watch the checkout button lock on the first tap.", "media": "clips/after.webm", "source": "Local run, checkout button"}
    ]
  }]
}
```

For a guided cut, use the four named fields below instead of `beats`. This example uses fictional clips. Replace every claim and source with evidence from this run.

```json
{
  "project": "Bookshop",
  "workspace": "web-checkout",
  "as_of": "2026-03-19T07:10:00+01:00",
  "reels": [{
    "hook": {
      "title": "Before the fix",
      "say": "Watch the order count when I tap twice.",
      "media": "clips/before.webm",
      "source": "Checkout regression, baseline recording"
    },
    "proof": [{
      "title": "Same two taps",
      "say": "The first tap now locks checkout. One order goes through.",
      "media": "clips/after.webm",
      "start": 1.2,
      "source": "Local browser test and checkout handler"
    }],
    "now": {
      "title": "Local test",
      "say": "The checkout test passes locally. Staging is still blocked.",
      "media": "clips/test-run.mp4",
      "source": "Local test output and staging check 42"
    },
    "next": {
      "title": "Unblock staging",
      "say": "Restore the staging test account so the release check can run.",
      "media": "clips/staging-check.mp4",
      "source": "Staging check 42"
    }
  }]
}
```

The guided version needs a `hook`, one to four `proof` beats, `now` and `next`. Each beat needs a short `title`, one line in `say` (spoken for video, displayed for photos), and a private `source` pointer. Use about 6 to 12 words per line. Supply a short safe `workspace` label for the top right of the player. It defaults to the current directory name. The agent checks the truth of each claim. The renderer only checks that a pointer exists.

## Choose the music

Use the `score` field once per reel. Choose `pulse` for launches, `launch` for narrated demos, or `mellow` for quieter stories. See [audio](audio.md) for timing and optional effects. Photos always skip narration.

## Video is the default

Every beat uses moving footage. Supply a local MP4, MOV, M4V, WebM or MKV in `media`. Put originals inside the run folder under `clips/`. Paths are relative to the JSON file. `start` is an optional offset in seconds. Use different moments of a longer clip or cut between clips. Take the viewer straight to the action. Hold long enough to see the outcome. The renderer trims footage at the narration boundary and rejects clips that end too soon. Shorten the line, adjust the cut or record longer footage.

Prefer portrait 9:16 recordings. Keep key controls away from the top label and lower captions. Wider recordings keep the whole view with a blurred background. The default subtitle timing follows short phrases. Keep one idea per shot. Check the finished clip on mute.

## Framing and motion

Read [visual direction](direction.md). Set options on any video beat. These choices do not change the required source or evidence.

| Field | How to use it |
| --- | --- |
| `shot` | `full` uses footage edge to edge for portrait inputs. `stage` frames a cropped detail and displays the title above it. |
| `crop` | Four fractions [left, top, right, bottom] of the original media, such as `[0, 0.60, 1, 1]` for the bottom 40%. Also works on photos. |
| `speed` | Playback multiplier from 0.25 to 4. Keep 1 for timing evidence. |
| `palette` | For a staged shot or slide, choose `ember`, `tide` or `iris`. |
| `captions` | Use `bottom` by default, `top` on full footage with lower controls, or `embedded` for footage that already carries its own text. |

## When slides tell the story better

Use photo mode only when the viewer benefits from controlling the pace, for example to compare screens, inspect a chart or read a log. To create a manual carousel, set `"style": "slides"` inside that reel. Keep the same story structure. Use different, legible PNG, JPEG or WebP stills in `media` or short exact excerpts in `quote`. The player shows a single still per beat. The viewer swipes horizontally to advance and vertically to move between posts. The renderer uses `say` only as visible copy for slides. It never synthesizes speech for photo posts. The instrumental loop keeps playing through horizontal swipes. Use NumPy for music. A standalone MP4 uses timed slides. Say when a recap uses slides.

Both styles reject text overflow and reels over a minute. Only use a fresh run directory. The renderer writes `index.html` and numbered MP4s there.
