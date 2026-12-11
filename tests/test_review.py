import tempfile
import unittest
import wave
from pathlib import Path
from engine.review import generate
from engine.storage import atomic, digest, read


class ListeningReviewTests(unittest.TestCase):
    def test_exact_samples_and_integrity_guard(self):
        with tempfile.TemporaryDirectory(prefix='revisión ') as root:
            p = Path(root)
            (p/'takes').mkdir()
            source = p/'input.wav'
            samples = bytes(range(256))*100
            with wave.open(str(source), 'wb') as audio:
                audio.setparams((1, 2, 1000, 0, 'NONE', 'not compressed'))
                audio.writeframes(samples)
            take = digest(source)
            source.rename(p/'takes'/f'{take}.wav')
            atomic(p/'timeline.json', dict(schema_version=1, blocks=[
                dict(id=f'open_{n}', start=n, end=n+1) for n in range(1, 6)]))
            atomic(p/'calibration.json', dict(schema_version=1, calibration_id='test',
                timeline_hash=digest(p/'timeline.json'), tuning=[['?', '?']]*5))
            atomic(p/'report.json', dict(schema_version=1, calibration_id='test', take_id=take))
            page = generate(p)
            with wave.open(str(page.parent/'par-1.wav')) as clip:
                self.assertEqual(clip.readframes(1000), samples[2000:4000])
            self.assertFalse(read(page.parent/'review.json')['automatic_progression_enabled'])
            self.assertEqual(generate(p), page)
            with (p/'takes'/f'{take}.wav').open('ab') as audio:
                audio.write(b'changed')
            with self.assertRaises(ValueError):
                generate(p)
