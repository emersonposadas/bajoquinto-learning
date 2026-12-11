"""Basic sample measurements, not musical scores. No pitch/timing certification."""
import array
import json
import math
from pathlib import Path
import subprocess
import sys

VERSION = 'sample-measurements-1'


def db(value):
    return 20 * math.log10(value) if value > 0 else None


def measure(path, rate, duration, blocks):
    path = Path(path).resolve()
    probe = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)], capture_output=True, text=True, timeout=30)
    if probe.returncode:
        raise ValueError('No se pudo leer el WAV de instrumento.')
    data = json.loads(probe.stdout)
    streams = data.get('streams', [])
    if len(streams) != 1 or streams[0].get('codec_name') not in ('pcm_s16le','pcm_s24le','pcm_s32le','pcm_f32le','pcm_f64le') or data['format'].get('format_name') != 'wav':
        raise ValueError('Se requiere WAV PCM o float, sin otros flujos.')
    stream = streams[0]
    if stream.get('channels') != 1 or int(stream['sample_rate']) != rate:
        raise ValueError('Se requiere instrumento mono a la frecuencia de la sesión, sin remuestreo.')
    if abs(float(data['format']['duration']) - duration) > 1/rate + .000001:
        raise ValueError('El rango no coincide con la guía: exporta desde cero hasta el final indicado, incluso para una repetición parcial.')
    decoded = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(path), '-map', '0:a:0', '-f', 'f32le', '-c:a', 'pcm_f32le', '-'], capture_output=True, timeout=60)
    if decoded.returncode:
        raise ValueError('No se pudo decodificar el instrumento.')
    samples = array.array('f')
    samples.frombytes(decoded.stdout)
    if sys.byteorder != 'little':
        samples.byteswap()
    if len(samples) != rate * duration or any(not math.isfinite(x) for x in samples):
        raise ValueError('Número de muestras incorrecto o audio con NaN/Inf.')
    def stats(values):
        peak = max(abs(v) for v in values)
        rms = math.sqrt(sum(v*v for v in values)/len(values))
        return {'sample_count':len(values), 'sample_peak_dbfs':db(peak), 'rms_dbfs':db(rms),
                'samples_at_or_above_full_scale':sum(abs(v) >= 1 for v in values),
                'samples_near_full_scale':sum(abs(v) >= 1-1/32768 for v in values)}
    result = stats(samples)
    result['blocks'] = {b['id']: stats(samples[round(b['start']*rate):round(b['end']*rate)]) for b in blocks}
    result['noise_floor_dbfs'] = result['blocks']['silence']['rms_dbfs']
    result['noise_floor_condition'] = 'Valid only if first five seconds contain muted strings, no playing and no reference leakage.'
    # Review candidates: envelope threshold + refractory interval, NOT validated onsets.
    noise_rms = math.sqrt(sum(x*x for x in samples[:5*rate])/(5*rate))
    window = max(1, round(.01*rate))
    envelopes = [math.sqrt(sum(v*v for v in samples[i:i+window])/len(samples[i:i+window])) for i in range(0,len(samples),window)]
    threshold = max(noise_rms*4, max(envelopes)*.12)
    candidates = []
    for i, level in enumerate(envelopes):
        if level > threshold and (i == 0 or envelopes[i-1] <= threshold):
            time = i*window/rate
            if time >= 5 and (not candidates or time-candidates[-1] >= .15):
                candidates.append(time)
    result.update(detector_version=VERSION, onset_review_candidates_seconds=candidates,
                  onset_candidate_resolution_seconds=window/rate, onset_confidence='unvalidated',
                  pitch_accuracy=None, timing_error_ms=None, absolute_latency_ms=None,
                  articulation_score=None, usable_signal_verified=False,
                  measurement_confidence='sample arithmetic only; recording conditions require human review',
                  sample_rate_hz=rate, duration_seconds=duration,
                  source_codec=stream['codec_name'], source_bits_per_sample=stream.get('bits_per_sample'),
                  decoder_version=subprocess.run(['ffmpeg','-version'],capture_output=True,text=True,timeout=10).stdout.splitlines()[0])
    return result
