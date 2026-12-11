"""Compare detector candidates with independently reported counts, never infer labels."""
from datetime import datetime, timezone
import hashlib
import math
from pathlib import Path
from .storage import atomic, digest, read

VERSION = 'onset-count-audit-1'


def compare(candidates, blocks, observations):
    if any(not isinstance(t, (int, float)) or not math.isfinite(t) for t in candidates):
        raise ValueError('Tiempos de candidatos inválidos.')
    results = []
    for observation in observations:
        course = observation['course']
        block = next(b for b in blocks if b['id'] == f'open_{course}')
        found = [t for t in candidates if block['start'] <= t < block['end']]
        expected = observation['audible_attack_count']
        results.append(dict(course=course, human_count=expected, candidate_count=len(found),
                            count_matches=len(found) == expected,
                            candidates_seconds=found, exact_event_matches=None,
                            timing_accuracy_ms=None))
    return results


def audit(project):
    project = Path(project)
    config, report, timeline = [read(project/name) for name in
                                ('calibration.json', 'report.json', 'timeline.json')]
    if report.get('invalidated') or report['calibration_id'] != config['calibration_id']:
        raise ValueError('La calibración necesita actualizarse.')
    if digest(project/'timeline.json') != config['timeline_hash']:
        raise ValueError('Cambió la referencia temporal.')
    observations = []
    for path in sorted((project/'reviews').glob('*/observations/*.json')):
        value = read(path)
        if value['take_id'] != report['take_id'] or value['calibration_id'] != config['calibration_id']:
            continue
        review_path = path.parent.parent/'review.json'
        if digest(review_path) != value['review_sha256']:
            raise ValueError('La revisión cambió después de la confirmación.')
        review = read(review_path)
        for clip in review['clips']:
            if digest(review_path.parent/clip['file']) != clip['sha256']:
                raise ValueError('Cambió un recorte confirmado.')
        observations.append((path, value))
    if len(observations) != 1:
        raise ValueError('Se necesita una confirmación de escucha inequívoca para esta toma.')
    path, observation = observations[0]
    rows = compare(report['metrics']['onset_review_candidates_seconds'], timeline['blocks'], observation['courses'])
    evidence = dict(schema_version=1, audit_version=VERSION, calibration_id=config['calibration_id'],
        take_id=report['take_id'], detector_version=report['metrics']['detector_version'],
        evaluation_hash=digest(project/'report.json'), observation_hash=digest(path),
        timeline_hash=config['timeline_hash'], courses=rows,
        count_check='matches' if all(r['count_matches'] for r in rows) else 'mismatch',
        status='needs_review', detector_validated=False, automatic_progression_enabled=False,
        limitation='Matching counts do not validate event identity, timing, pitch or latency.',
        created_at=datetime.now(timezone.utc).isoformat())
    identity = hashlib.sha256((evidence['evaluation_hash']+evidence['observation_hash']+VERSION).encode()).hexdigest()
    folder = project/'validations'/identity
    folder.mkdir(parents=True, exist_ok=True)
    if not (folder/'audit.json').exists():
        atomic(folder/'audit.json', evidence)
    lines = ['REVISIÓN DEL DETECTOR — pendiente de validación', '',
             'Tu escucha confirma tres golpes separados por par.',
             'El programa produjo estos candidatos (pueden contener falsos golpes):', '']
    lines += [f"Par {r['course']}: escuchados {r['human_count']}; candidatos {r['candidate_count']}." for r in rows]
    lines += ['', 'No repetir la grabación por este resultado: primero revisar el detector.',
              'Incluso si coinciden los conteos, faltan etiquetas de tiempos independientes.',
              'Afinación, precisión temporal y latencia absoluta: sin validar.',
              'Progresión automática y maestro IA: desactivados.']
    atomic(folder/'RESULTADO.txt', '\n'.join(lines)+'\n')
    return folder/'RESULTADO.txt'
