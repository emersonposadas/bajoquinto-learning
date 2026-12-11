"""Private, sample-exact listening excerpts; no automatic musical verdict."""
import hashlib
import html
import wave
from pathlib import Path
from .storage import atomic, digest, read

VERSION = 'listening-review-1'


def generate(project):
    project = Path(project)
    config = read(project/'calibration.json')
    report = read(project/'report.json')
    timeline = read(project/'timeline.json')
    if report.get('invalidated') or report['calibration_id'] != config['calibration_id']:
        raise ValueError('La calibración cambió; revisa learning setup.')
    if digest(project/'timeline.json') != config['timeline_hash']:
        raise ValueError('Cambió la guía de esta grabación.')
    take = report.get('take_id')
    if not isinstance(take, str) or len(take) != 64 or any(c not in '0123456789abcdef' for c in take):
        raise ValueError('Primero analiza el WAV con learning setup.')
    source = project/'takes'/f'{take}.wav'
    if digest(source) != take:
        raise ValueError('La grabación no coincide con su huella guardada.')
    identity = hashlib.sha256((take + config['calibration_id'] + config['timeline_hash'] + VERSION).encode()).hexdigest()
    destination = project/'reviews'/identity
    destination.mkdir(parents=True, exist_ok=True)
    records, cards = [], []
    with wave.open(str(source), 'rb') as audio:
        if audio.getnchannels() != 1 or audio.getcomptype() != 'NONE':
            raise ValueError('Esta revisión necesita el WAV mono PCM ya analizado.')
        rate = audio.getframerate()
        for number in range(1, 6):
            block = next(b for b in timeline['blocks'] if b['id'] == f'open_{number}')
            start, end = round(block['start']*rate), round(block['end']*rate)
            if end > audio.getnframes():
                raise ValueError('La grabación no cubre todos los pares.')
            audio.setpos(start)
            frames = audio.readframes(end-start)
            name = f'par-{number}.wav'
            temporary = destination/(name+'.pending')
            with wave.open(str(temporary), 'wb') as clip:
                clip.setparams(audio.getparams())
                clip.writeframes(frames)
            temporary.replace(destination/name)
            records.append(dict(course=number, start_sample=start, end_sample=end,
                                sample_rate_hz=rate, file=name, sha256=digest(destination/name),
                                human_attack_labels_seconds=None, paired_tuning_verified=None))
            tuning = html.escape(' / '.join(config['tuning'][number-1]))
            cards.append(f'<section><h2>Par {number}</h2><p>Afinación que declaraste: {tuning}.</p>'
                         f'<audio controls preload="none" src="{name}"></audio>'
                         '<p>Escucha: ¿hay tres golpes separados? ¿Es el par indicado?</p></section>')
    evidence = dict(schema_version=1, review_version=VERSION, calibration_id=config['calibration_id'],
                    take_id=take, timeline_hash=config['timeline_hash'], clips=records,
                    status='awaiting_human_review', automatic_progression_enabled=False,
                    performance_continuity='unverified', pitch_accuracy=None,
                    absolute_latency_ms=None)
    atomic(destination/'review.json', evidence)
    page = '''<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Escuchar calibración</title>
<style>body{font:18px system-ui;max-width:760px;margin:32px auto;padding:0 20px;line-height:1.6}
section{border:1px solid #aaa;border-radius:12px;padding:16px;margin:18px 0}audio{width:100%}</style>
<h1>Revisemos tus cinco pares</h1>
<p>No necesitas grabar otra vez por ahora. Pulsa reproducir en cada par.</p>
<p>Al terminar, dime: «Escucho tres golpes en cada par», o indica cuál suena distinto.
Si recuerdas haber tocado otro par, indícalo también.</p>
<p>Esto es una primera revisión de escucha. Todavía faltan las etiquetas de ataques y la
comprobación de las dos cuerdas; escuchar los clips no valida automáticamente el detector.</p>
''' + ''.join(cards) + '''<p>Los recortes conservan las muestras originales, sin normalización ni efectos.
El WAV completo sigue guardado. No se envía audio a Internet.</p></html>'''
    atomic(destination/'ESCUCHAR.html', page)
    return destination/'ESCUCHAR.html'
