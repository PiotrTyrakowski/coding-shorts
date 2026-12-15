import sys
import unittest
from importlib.util import find_spec
from itertools import combinations
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/coding-shorts/scripts"))
if find_spec("numpy"):
    import numpy as np
    import soundtrack
    from soundtrack import RATE


@unittest.skipUnless(find_spec("numpy"), "Music requires NumPy")
class Score(unittest.TestCase):
    def test_arrangements_are_audible_and_distinct(self):
        samples = []
        for score in ("pulse", "launch", "mellow"):
            pcm = soundtrack.mix(bytes(4 * RATE * 2), [], True, score=score, cuts=(2.25,))
            track = np.frombuffer(pcm, "<i2").astype(float)
            self.assertEqual(len(track), 4 * RATE, score)
            self.assertGreater(track.std(), 200, score)
            samples.append(track)
        for a, b in combinations(samples, 2):
            self.assertLess(abs(np.corrcoef(a, b)[0, 1]), .98)

    @unittest.skipUnless(find_spec("PIL"), "The renderer requires Pillow")
    def test_slide_text_does_not_change_the_instrumental_track(self):
        import render

        args = SimpleNamespace(silent=False, no_music=False, dry=False, music=None)
        beats = [{"say": "First project"}, {"say": "Second project"}]
        lengths, pcm = render.timing(beats, args, None, "slides", "pulse")
        instrumental = soundtrack.album_music(sum(lengths), render.FPS, score="pulse")
        self.assertTrue(pcm == instrumental)
        self.assertEqual(len(pcm), 2 * RATE * sum(lengths) // render.FPS)
        self.assertTrue(any(pcm))

    def test_music_dips_during_narration_then_recovers(self):
        t = np.arange(6 * RATE) / RATE
        lead = np.where((t >= 2) & (t < 4), 5000 * np.sin(2*np.pi*240*t), 0)
        music = 5000 * np.sin(2*np.pi*880*t)
        pcm = soundtrack.mix(lead.astype("<i2").tobytes(), [], True, music.astype("<i2").tobytes())
        sections = np.frombuffer(pcm, "<i2").reshape(3, 2 * RATE)[:, RATE//2:3*RATE//2]
        spectrum = abs(np.fft.rfft(sections, axis=1))
        before, during, after = spectrum[:, 880]
        self.assertGreater(spectrum[1, 240], during)
        self.assertGreater(during, 0)
        self.assertLess(during, .75 * min(before, after))

    def test_instrumental_keeps_playing_through_edits(self):
        cuts = (1.5, 4, 5, 7.5, 9)
        for score in ("pulse", "launch", "mellow"):
            pcm = soundtrack.mix(bytes(10 * RATE * 2), [], True, score=score, cuts=cuts)
            samples = np.frombuffer(pcm, "<i2").astype(float)
            for cut in cuts:
                edge = round(cut * RATE)
                windows = samples[edge-RATE//5:edge+RATE//5].reshape(8, RATE//20)
                self.assertGreater(windows.std(axis=1).min(), 60, (score, cut))

    def test_effects_start_at_the_requested_time_without_music(self):
        for effect in ("tap", "swipe", "chime", "pop", "rise", "impact"):
            pcm = soundtrack.mix(bytes(RATE * 2), [(effect, .5)], False)
            self.assertEqual(pcm[:RATE], bytes(RATE))
            self.assertTrue(any(pcm[RATE:]), effect)
            self.assertEqual(len(pcm), RATE * 2)


if __name__ == "__main__":
    unittest.main()
