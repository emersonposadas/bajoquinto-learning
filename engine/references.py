"""One timeline generates the text guide, click, and paired-pitch reference."""
import array
import math
import re
import sys
import wave
from .storage import atomic, digest


def pitch(value):
    if value == '?':
        return None
    if not re.fullmatch(r'[A-G](?:#|b)?[0-8]', value):
        raise ValueError('Usa notas con octava, por ejemplo A2, D#3, Bb2, o ?.')
    semitone = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}[value[0]]
    return 12 * (int(value[-1]) + 1) + semitone + (1 if '#' in value else -1 if 'b' in value else 0)


def timeline(tuning, fretted=False):
    blocks = [{'id': 'silence', 'start': 0, 'end': 5, 'instruction': 'No toques; apaga las cuerdas. Sin click.'}]
    events = []
    clicks = []
    def add(name, start, end, instruction, times, course=1, frets=None):
        blocks.append(dict(id=name, start=start, end=end, instruction=instruction))
        for i, time in enumerate(times):
            fret = frets[i % len(frets)] if frets else 0
            pair = [pitch(p) for p in tuning[course - 1]]
            events.append(dict(block=name, time_seconds=time, course=course, fret=fret,
                               pitches_midi=[p + fret if p is not None else None for p in pair]))
    for course in range(1, 6):
        start = 5 + (course - 1) * 10
        add('open_' + str(course), start, start + 10,
            f'Orden {course} al aire: ataques en {start}, {start+3}, {start+6} s. Deja sonar; apaga antes del siguiente.',
            [start, start+3, start+6], course)
    for start in (55, 71, 83):
        blocks.append(dict(id='count_' + str(start), start=start, end=start+4, instruction='Cuenta de entrada: 1, 2, 3, 4.'))
    clicks.extend(range(55, 67)); clicks.extend(range(71, 99))
    add('quarters', 59, 67, 'Orden 1 al aire: 8 negras a 60 BPM (un ataque por pulso).', range(59, 67))
    add('eighths', 75, 83, 'Orden 1 al aire: 16 corcheas en 8 pulsos; alterna púa si es cómodo.', [75 + n/2 for n in range(16)])
    add('articulation', 87, 99, 'Orden 1: deja sonar en 87 y 93; apaga deliberadamente en 90 y 96.', [87, 90, 93, 96])
    if fretted:
        for name, count, start, end, frets, instruction in (
            ('chromatic', 99, 103, 119, [1,2,3,4], 'Orden 1, trastes 1-2-3-4; un ataque cada 2 s, dos vueltas.'),
            ('root_fifth', 119, 123, 131, [0,7], 'Orden 1, trastes 0-7: fundamental y quinta, cada 2 s.'),
            ('transition', 131, 135, 143, [0,2,0,2], 'Orden 1, transición sencilla entre trastes 0 y 2, cada 2 s.')):
            blocks.append(dict(id='count_'+str(count), start=count, end=start, instruction='Cuenta de entrada: 1, 2, 3, 4.'))
            clicks.extend(range(count, end))
            add(name, start, end, instruction, range(start, end, 2), frets=frets)
    return dict(schema_version=1, version='calibration-timeline-1', bpm=60,
                duration_seconds=147 if fretted else 103, blocks=sorted(blocks, key=lambda b:b['start']),
                events=events, click_seconds=clicks, fretted_enabled=fretted)


def render(path, rate, duration, tones):
    # Bounded by the short calibration timeline; no input audio is transformed.
    samples = array.array('h', [0]) * (rate * duration)
    for time, frequencies, seconds, amplitude in tones:
        count = int(rate * seconds)
        for n in range(count):
            offset = round(time * rate) + n
            if offset >= len(samples):
                break
            envelope = min(1, n / max(1, rate * .003)) * math.exp(-n / (rate * seconds / 4))
            value = sum(math.sin(2 * math.pi * f * n / rate) for f in frequencies) / len(frequencies)
            samples[offset] += int(amplitude * 32767 * envelope * value)
    if sys.byteorder != 'little':
        samples.byteswap()
    with wave.open(str(path), 'wb') as wav:
        wav.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
        wav.writeframes(samples.tobytes())


def generate(project, rate, tuning, fretted, guided=False):
    if guided:
        from . import guidance
        plan = guidance.timeline(tuning, fretted)
        guidance.render(project, rate, plan)
    else:
        plan = timeline(tuning, fretted)
    render(project/'Click.wav', rate, plan['duration_seconds'], [(t,[1000],.035,.18) for t in plan['click_seconds']])
    tones = []
    for event in plan['events']:
        pair = event['pitches_midi']
        if all(p is not None for p in pair):
            tones.append((event['time_seconds'], [440 * 2 ** ((p-69)/12) for p in pair], .3, .12))
    render(project/'Exercise_Reference.wav', rate, plan['duration_seconds'], tones)
    names = ['Click.wav','Exercise_Reference.wav'] + (['Guide.wav'] if guided else [])
    plan['reference_hashes'] = {name:digest(project/name) for name in names}
    atomic(project/'timeline.json', plan)
    write_guide(project, rate, plan)
    return plan


def write_guide(project, rate, plan):
    if 'speech_cues' in plan:
        guide = ('GRABACIÓN GUIADA POR VOZ\n\n'
                 '1. Abre Calibration.ardour de la carpeta session y ponte auriculares.\n'
                 '2. Pulsa reproducir una vez: debes oír una voz tras el silencio inicial.\n'
                 '3. Vuelve al inicio. Activa grabación solo en Bajo_Quinto y empieza.\n'
                 '4. Escucha la voz: te dirá qué par tocar. Espera la cuenta y toca con los tonos.\n'
                 '5. Cuando diga Terminamos, detén y guarda. No necesitas mirar los segundos.\n\n'
                 'Guide es la voz; Click 1 marca cuándo tocar. Nunca grabes en esas pistas.\n'
                 'Desactiva el metrónomo interno. Puedes silenciar Exercise_Reference.\n'
                 'Usa Direct Monitor como en tu kit. No añadas efectos al instrumento.\n\n')
        guide += f"Para analizar: exporta solo Bajo_Quinto, mono, WAV PCM24, {rate} Hz, desde 0 hasta {plan['duration_seconds']} segundos.\n"
        guide += 'Sin normalizar ni recortar silencios. Guarda en session/export/calibration.wav.\n'
        guide += 'Después ejecuta learning setup.\n'
        atomic(project/'GUIA.txt',guide)
        return
    guide = 'GUÍA PARA GRABAR\n\n'
    guide += '1. Abre Calibration.ardour y ponte auriculares.\n'
    guide += '2. Activa la grabación SOLO en Bajo_Quinto. No añadas efectos.\n'
    guide += '3. Desactiva el metrónomo de Ardour: la pista Click 1 ya marca el pulso.\n'
    guide += '4. Vuelve al segundo 0 y empieza a grabar.\n\n'
    guide += 'Toca las dos cuerdas de cada par juntas, sin pisar trastes salvo que se indique.\n'
    guide += 'Par 1 es el más grave; par 5, el más agudo. Apagar significa detener la vibración.\n'
    guide += 'Escucha por auriculares para que el click no entre en la grabación.\n\n'
    guide += 'QUÉ TOCAR (mira el reloj de Ardour)\n'
    for block in plan['blocks']:
        instruction = block['instruction'].replace('Orden ', 'Par ').replace('ataques en', 'toca una vez en').replace('al aire', 'sin pisar trastes')
        instruction = instruction.replace('8 negras a 60 BPM (un ataque por pulso)', 'toca una vez con cada click, 8 veces')
        instruction = instruction.replace('16 corcheas en 8 pulsos; alterna púa si es cómodo', 'toca dos veces por click durante 8 clicks')
        instruction = instruction.replace('Cuenta de entrada: 1, 2, 3, 4.', 'Espera y escucha los cuatro clicks: 1, 2, 3, 4.')
        guide += f"{block['start']:03d}–{block['end']:03d} s: {instruction}\n"
    guide += '\nEn los huecos, descansa. Puedes silenciar Exercise_Reference si las notas de ejemplo te distraen.\n'
    guide += f"\nAL TERMINAR: detén en {plan['duration_seconds']} segundos y guarda la sesión.\n"
    guide += '\nGUARDAR EL AUDIO PARA REVISARLO\n'
    guide += 'En Ardour, exportar significa guardar el sonido en un archivo. Elige:\n'
    guide += '- Pista: Bajo_Quinto solamente (no Master).\n'
    guide += f"- Desde 0 hasta {plan['duration_seconds']} segundos, incluido el silencio inicial.\n"
    guide += f'- WAV, mono, PCM de 24 bits, {rate} Hz.\n'
    guide += '- Sin normalizar, recortar silencios ni cambiar la velocidad.\n'
    guide += f'- Guardar en: {project / "session/export/calibration.wav"}\n'
    guide += 'Si ya existe ese archivo, usa otro nombre para conservar la toma anterior.\n'
    guide += '\nDespués escribe en la terminal: learning setup\n'
    atomic(project/'GUIA.txt', guide)
