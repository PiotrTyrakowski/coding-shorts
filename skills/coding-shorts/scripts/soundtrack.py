from functools import lru_cache
import os
from pathlib import Path

import numpy as np

from score import RATE, accent, launch
LOCAL = Path(".coding-shorts/voice")
DEFAULT = LOCAL if (LOCAL / "voices-v1.0.bin").exists() else Path.home() / LOCAL
ROOT = Path(os.environ.get("CODING_SHORTS_VOICE_DIR", DEFAULT))
MODEL = ROOT / "kokoro-v1.0.int8.onnx"
VOICES = ROOT / "voices-v1.0.bin"


@lru_cache(maxsize=1)
def narrator():
    import onnxruntime
    from kokoro_onnx import Kokoro
    onnxruntime.disable_telemetry_events()
    return Kokoro(str(MODEL), str(VOICES))


def speech(text, voice):
    audio, rate = narrator().create(text, voice=voice, speed=1.04, lang="en-us")
    if rate != RATE or not audio.size or np.max(np.abs(audio)) < .001:
        raise ValueError("Invalid Kokoro audio")
    return (np.clip(audio, -1, 1)*30000).astype("<i2").tobytes()


# MIDI notes for bass, upper voices and the offbeat keyboard figure.
BARS = (
    (38, (57, 61, 64, 66), (76, 73, 69)),
    (33, (56, 59, 61, 64), (71, 73, 76)),
    (35, (54, 57, 61, 62), (78, 76, 73)),
    (31, (54, 57, 59, 62), (71, 69, 66)),
)


def groove(size, loop):
    rng = np.random.default_rng(108)
    bed = np.zeros(size)
    beat = RATE * 60 / 100
    count = max(1, round(size / beat)) if loop else int(np.ceil(size / beat))
    if loop:
        beat = size / count

    def add(position, wave):
        start = round(position * beat)
        end = start + len(wave)
        if end <= size:
            bed[start:end] += wave
        elif loop:
            np.add.at(bed, np.arange(start, end) % size, wave)
        elif start < size:
            bed[start:] += wave[:size-start]

    def phase(note, seconds):
        return 2 * np.pi * 440 * 2**((note - 69) / 12) * seconds

    t = np.arange(round(.5 * RATE)) / RATE
    kick = .66 * np.sin(2*np.pi*(51*t + 1.65*(1-np.exp(-66*t)))) * np.exp(-13*t)
    kick *= np.minimum(1, t*900)
    for i in range(count):
        root, chord, motif = BARS[(i // 4) % len(BARS)]
        add(i, kick)
        if i % 2:
            noise = rng.normal(size=t.size)
            clap = .11*np.diff(noise, prepend=0)*np.exp(-36*t) + .13*np.sin(1200*t)*np.exp(-26*t)
            add(i+.012, clap)
        for offset, level, decay in ((.5, .054, 25), (.785, .023, 69)):
            hat = np.diff(rng.normal(size=4301))
            add(i+offset, level*hat*np.exp(-decay*t[:len(hat)]))
        bass = phase(root + (7 if i % 4 == 3 else 0), t)
        pulse = np.sin(bass) + .44*np.sin(2*bass) + .14*np.sin(3*bass)
        add(i+.41, .32*pulse*np.minimum(1, t*95)*np.exp(-9*t))
        if i % 4:
            continue
        u = np.arange(round(beat * 4.5)) / RATE
        pad = np.zeros_like(u)
        for note in chord:
            a = phase(note, u)
            pad += np.sin(a) + .5*np.sin(a*1.003)
        phase_in_beat = (u*RATE/beat) % 1
        swell = 1 - .5*np.exp(-np.minimum(9*phase_in_beat, 175*(1-phase_in_beat)))
        pad *= np.minimum(1, (u[-1]-u)*20)
        add(i, .068*pad*swell*np.minimum(1, u*6)*np.exp(-1.35*u))
        for off, note in zip((.51, 1.79, 3.04), motif):
            if i + off >= count:
                break
            a = phase(note, t)
            key = (.14*np.sin(a) + .045*np.sin(2*a)*np.exp(-16*t)) * np.exp(-8*t)*np.minimum(1,t*260)
            add(i+off, key)
            add(i+off+.75, .26*key)
    return bed


def music_bed(size, track, loop=False, score="launch", cuts=()):
    if track is None:
        bed = groove(size, loop) if score == "mellow" else launch(size, cuts, loop, score == "pulse")
    else:
        bed = np.frombuffer(track, dtype="<i2", count=size).astype(float) / 32768
        if loop:
            fade = np.linspace(0, 1, min(size // 2, RATE // 100))
            bed[:len(fade)] *= fade
            bed[-len(fade):] *= fade[::-1]
    return bed / max(.001, np.sqrt(np.mean(bed**2)))


def album_music(frames, fps, track=None, score="launch"):
    """Render instrumental audio for one full carousel, independent of slide position."""
    bed = music_bed(frames * (RATE // fps), track, loop=True, score=score)
    return (np.tanh(.19*bed)*31000).astype("<i2").tobytes()


def mix(pcm, cues, music, track=None, score="launch", cuts=()):
    lead = np.frombuffer(pcm, dtype="<i2").astype(float) / 32768
    lead *= min(5, .11 / max(.001, np.sqrt(np.mean(lead**2))))
    backing = np.zeros_like(lead)
    rng = np.random.default_rng(59)

    def put(at, wave):
        start = int(at*RATE)
        dest = backing[start:start+len(wave)]
        dest += wave[:len(dest)]

    def note(at, hz, volume, decay):
        t = np.arange(int(RATE * decay * 5))/RATE
        tone = np.sin(2*np.pi*hz*t) + .25*np.sin(4*np.pi*hz*t)
        put(at, volume*tone*np.exp(-t/decay)*np.minimum(1, t*250))

    if music or track is not None:
        bed = music_bed(len(lead), track, score=score, cuts=cuts)
        # Smooth the speech envelope and interpolate the gain between 8 ms windows.
        energy = np.abs(np.pad(lead, (0, -len(lead) % 200))).reshape(-1, 200).mean(axis=1)
        level = np.convolve(np.pad(energy, (25, 25)), np.ones(51)/51, mode="valid")
        if track is None and score != "mellow":
            gain = np.interp(level, [0, .048], [.088, .042])
        else:
            gain = np.interp(level, [0, .04], [.039, .017])
        backing += bed * np.interp(np.arange(len(lead)), np.arange(len(gain))*200+100, gain)

    for kind, at in cues:
        if kind in {"rise", "impact"}:
            put(at, .135*accent(kind, rng))
        elif kind == "tap":
            note(at, 975, .083, .026)
            note(at, 325, .095, .041)
        elif kind == "pop":
            t = np.arange(4700)/RATE
            put(at, .115*np.sin(2*np.pi*(325*t+2200*t*t))*np.exp(-t*23))
        elif kind == "chime":
            for j, hz in enumerate((880, 1318.51)):
                note(at+j*.091, hz, .049, .13)
        elif kind == "swipe":
            t = np.arange(6200)/RATE
            noise = np.convolve(rng.normal(size=len(t)), np.ones(11)/11, mode="same")
            put(at, .085*noise*np.sin(np.pi*t/t[-1])**3)
    tail = min(len(backing), 4800)
    backing[-tail:] *= np.linspace(1, 0, tail)
    return (np.tanh(lead+backing)*31000).astype("<i2").tobytes()
