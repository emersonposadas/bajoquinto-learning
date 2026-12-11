"""Spanish, offline calibration wizard. No external processing or publication."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import subprocess
import uuid
import xml.etree.ElementTree as ET
from . import integration, references
from .analysis import measure, VERSION
from .storage import atomic, digest, locked, read


def ask(question, default=''):
    answer = input(question + (f' [{default}]' if default else '') + ': ').strip()
    return answer or default


def yes(question):
    return ask(question + ' (sí/no)', 'no').lower() in ('sí', 'si', 's')


def collect_tuning():
    print('PASO 1 — Las cuerdas de tu instrumento')
    print('Un par son las dos cuerdas que tocas juntas. Aquí llamamos orden a ese par.')
    print('Empezamos por el par que suena más grave y terminamos por el más agudo.')
    defaults_path = Path(os.environ.get('XDG_CONFIG_HOME', Path.home()/'.config'))/'bajoquinto-learning/instrument.json'
    tuning = []
    using_defaults = False
    if defaults_path.exists():
        defaults = read(defaults_path).get('tuning')
        if not isinstance(defaults, list) or len(defaults) != 5:
            raise ValueError('La afinación guardada debe contener cinco pares.')
        for pair in defaults:
            if not isinstance(pair, list) or len(pair) != 2 or any(not isinstance(note, str) for note in pair):
                raise ValueError('Cada par guardado debe contener dos notas.')
            for note in pair:
                references.pitch(note)
        print('Tu afinación guardada:')
        for number, pair in enumerate(defaults, 1):
            print(f'  Par {number}: {" / ".join(pair)}')
        while True:
            choice = ask('Pulsa Enter para usarla, o escribe cambiar', 'usar').lower()
            if choice in ('usar', 'cambiar'):
                break
        if choice == 'usar':
            tuning = defaults
            using_defaults = True
    if not using_defaults:
        print('Escribe las dos notas con octava, o pulsa Enter si no las sabes.')
    for course in range(1,6) if not tuning else ():
        while True:
            pair = ask(f'Par {course} de 5: notas de sus dos cuerdas (Enter si no sabes)' , '? ?').split()
            try:
                if len(pair) != 2:
                    raise ValueError('Indica dos notas separadas por un espacio.')
                for value in pair:
                    references.pitch(value)
                tuning.append(pair)
                break
            except ValueError as error:
                print(error)
    confirmed = (using_defaults or yes('¿Estás seguro de las notas y octavas que escribiste y del orden de los pares? Si faltan datos, responde no')) and all('?' not in p for p in tuning)
    fretted = False
    if confirmed:
        print('En el orden 1: cromático trastes 1-2-3-4; fundamental/quinta 0-7; transición 0-2.')
        print('Son ejercicios opcionales. Responde no si todavía no has comprobado esos trastes y sus notas.')
        fretted = yes('¿Has comprobado esas posiciones y son cómodas a un ataque cada 2 segundos?')
    return tuning, confirmed, fretted


def report(project, config, metrics=None, take_id=None, invalidated=False):
    pending = ['Revisar afinación de ambos componentes del par y etiquetas representativas de ataques en Ardour.',
               'Validar detección con grabaciones reales anotadas; descartar armónicos y ataques dobles falsos.',
               'Verificar señal física, ausencia de efectos/filtración de click, ganancia, Direct Monitor y XRUNs.',
               'Latencia absoluta sin verificar; tocar con click no mide la latencia del dispositivo.',
               'Establecer después una línea base independiente con varias tomas comparables.']
    if not config['tuning_confirmed']:
        pending.insert(0, 'Confirmar afinación/octavas y numeración; los valores desconocidos siguen pendientes.')
    if metrics and metrics['samples_near_full_scale']:
        pending.insert(0, 'Revisar posibles muestras saturadas; reducir ganancia si corresponde y repetir los bloques afectados.')
    if metrics and metrics['sample_peak_dbfs'] is None:
        pending.insert(0, 'No hay señal: revisar la entrada y repetir el bloque de órdenes al aire.')
    if invalidated:
        pending.insert(0, 'Cambió la configuración o se declaró un cambio físico: las métricas anteriores no son comparables. Recalibrar condiciones afectadas.')
    value = dict(schema_version=1, calibration_id=config['calibration_id'], calibration_version=1,
                 status='needs_review', automatic_progression_enabled=False, take_id=take_id,
                 tuning=config['tuning'], tuning_confirmed=config['tuning_confirmed'],
                 conditions=config['context'], gain_description=config['gain_description'],
                 timeline_hash=config['timeline_hash'], detector_version=VERSION, metrics=metrics,
                 invalidated=invalidated, pending=pending,
                 statuses={'local_analysis':'complete' if metrics else 'awaiting_recording',
                           'push':'disabled', 'ai_review':'disabled', 'deployment':'disabled'},
                 created_at=datetime.now(timezone.utc).isoformat())
    atomic(project/'report.json', value)
    text = '# Informe local de calibración — necesita revisión\n\n'
    text += 'No certifica nivel musical. Progresión automática desactivada.\n'
    text += f"Afinación declarada: {config['tuning']}; confirmada: {config['tuning_confirmed']}.\n"
    text += f"Ajustes GUARDADOS (no motor activo): {config['context']['saved_settings']}.\n"
    text += f"Descripción de ganancia: {config['gain_description']}.\n"
    text += 'Análisis local: ' + value['statuses']['local_analysis'] + '. Push, IA y despliegue: desactivados.\n'
    if metrics:
        for label, key in [('Pico de muestra (dBFS)','sample_peak_dbfs'),('Ruido RMS 0–5 s (dBFS)','noise_floor_dbfs'),('Muestras cerca de escala completa','samples_near_full_scale')]:
            text += f"{label}: {metrics[key] if metrics[key] is not None else 'no disponible'}.\n"
        text += 'Confianza: aritmética de muestras; condiciones de grabación pendientes de revisión humana.\n'
        text += 'Posibles ataques para revisar (segundos, resolución 10 ms; NO medidas de precisión): ' + str(metrics['onset_review_candidates_seconds']) + '\n'
        text += 'No se infiere afinación, muting limpio, digitación, púa, tensión ni latencia a partir de estos candidatos.\n'
    text += '\nPendiente:\n' + ''.join('- '+item+'\n' for item in pending)
    atomic(project/'INFORME.txt', text)
    return value


def evaluate(project, config, recording):
    timeline = read(project/'timeline.json')
    if digest(project/'timeline.json') != config['timeline_hash']:
        raise ValueError('Cambió la referencia temporal; no se analiza con otra versión.')
    for name, expected in timeline['reference_hashes'].items():
        if digest(project/name) != expected:
            raise ValueError('Cambió un WAV de referencia; conserva las evidencias y revisa la versión.')
    source_hash = digest(recording)
    identity = hashlib.sha256((source_hash + config['calibration_id'] + VERSION).encode()).hexdigest()
    records = project/'evaluations'; records.mkdir(exist_ok=True)
    record = records/(identity+'.json')
    if record.exists():
        previous = read(record)
        atomic(project/'report.json', previous)
        report(project, config, previous['metrics'], source_hash)
        print('Toma ya analizada; no se cuenta como otra interpretación.')
        return
    raw = project/'takes'; raw.mkdir(exist_ok=True)
    target = raw/(source_hash+'.wav')
    if not target.exists():
        temporary = raw/(source_hash+'.pending')
        shutil.copyfile(recording, temporary)
        if digest(temporary) != source_hash:
            raise ValueError('La grabación cambió mientras se copiaba; guarda la toma antes de analizar.')
        os.replace(temporary,target)
    elif digest(target) != source_hash:
        raise ValueError('La copia preservada no coincide con su huella; restaura el respaldo.')
    metrics = measure(target, config['context']['saved_settings']['sample-rate'], timeline['duration_seconds'], timeline['blocks'])
    value = report(project, config, metrics, source_hash)
    atomic(record,value)


def in_git_tree(path):
    # Empty sandbox guard directories named .git are not repositories.
    return any((parent/'.git').is_file() or (parent/'.git/HEAD').is_file()
               for parent in (path,*path.parents))


def setup(args):
    state_home = Path(os.environ.get('XDG_STATE_HOME', Path.home()/'.local/state'))/'bajoquinto-learning'
    state_home = state_home.expanduser().resolve()
    if in_git_tree(state_home):
        raise ValueError('XDG_STATE_HOME debe estar fuera de Git.')
    state_home.mkdir(parents=True, exist_ok=True, mode=0o700)
    pointer = state_home/'current.json'
    previous = read(pointer) if pointer.exists() else {}
    default_project = Path(os.environ.get('XDG_DATA_HOME', Path.home()/'.local/share'))/'bajoquinto-learning/calibration'
    project = Path(args.project or previous.get('project', default_project)).expanduser().resolve()
    # A private directory outside a Git working tree is mandatory, not just ignored.
    if in_git_tree(project):
        raise ValueError('Elige una carpeta privada fuera de Git para sesiones, afinación e informes.')
    with locked(project):
        config_path = project/'calibration.json'
        if config_path.exists():
            config = read(config_path)
            kit = Path(config['kit'])
            context = integration.inspect(kit)
            changed = context != config['context']
            if not changed and sys.stdin.isatty() and not args.recording:
                changed = yes('¿Cambiaste afinación, ganancia, entrada física o ruteo desde esta calibración?')
            if changed:
                value = report(project,config,invalidated=True)
                archive = project/'invalidations'; archive.mkdir(exist_ok=True)
                atomic(archive/(uuid.uuid4().hex+'.json'),value)
                raise ValueError('Calibración invalidada. Conserva esta sesión/historial; inicia otra versión con learning setup --project CARPETA_NUEVA. No se exigen retomas no afectadas; ver README.')
            if (project/'invalidations').exists():
                raise ValueError('Esta calibración está invalidada; prepara otra versión en una carpeta nueva.')
            if not (project/'report.json').exists() or not (project/'INFORME.txt').exists():
                report(project, config)
        else:
            kit_default = os.environ.get('LEARNING_RECORDING_KIT')
            studio = shutil.which('studio')
            if not kit_default and studio:
                kit_default = str(Path(studio).resolve().parent)
            if not kit_default:
                sibling = Path(__file__).resolve().parents[2]/'bajoquinto-recording-kit'
                kit_default = str(sibling) if sibling.is_dir() else ''
            kit = Path(args.kit or ask('Carpeta de bajoquinto-recording-kit',kit_default)).expanduser().resolve()
            context = integration.inspect(kit)
            print('Vamos a preparar una grabación corta para comprobar el sonido de tu bajo quinto.')
            print('Usaremos la configuración de Scarlett que ya tienes guardada en Ardour.')
            tuning, confirmed, fretted = collect_tuning()
            print('PASO 2 — Recordar cómo está conectada Scarlett')
            gain = ask('Describe el conector y la posición de la perilla de entrada; Enter si no sabes', 'desconocida')
            if not yes('PASO 3 — Guarda tu trabajo y cierra Ardour. ¿Ya está cerrado?'):
                raise ValueError('Cierra Ardour y vuelve a ejecutar learning setup.')
            if (project/'session').exists() or (project/'timeline.json').exists():
                raise ValueError('Preparación anterior incompleta: conserva la carpeta y elige otro --project.')
            references.generate(project,context['saved_settings']['sample-rate'],
                                tuning if confirmed else [['?','?']]*5,fretted,guided=True)
            integration.create(project,context)
            config = dict(schema_version=1,calibration_id=uuid.uuid4().hex,kit=str(kit),context=context,
                          tuning=tuning,tuning_confirmed=confirmed,gain_description=gain,
                          timeline_hash=digest(project/'timeline.json'))
            atomic(config_path,config)
            report(project,config)
        if digest(project/'timeline.json') == config['timeline_hash']:
            references.write_guide(project, config['context']['saved_settings']['sample-rate'], read(project/'timeline.json'))
        atomic(pointer,dict(schema_version=1,project=str(project)))
        print(f"\nAbre este archivo con Ardour:\n  {project/'session/Calibration.ardour'}")
        print(f"Antes de grabar, abre estas instrucciones:\n  {project/'GUIA.txt'}")
        print('Graba solo en Bajo_Quinto. Si hay una pista Guide, escucha su voz y sigue los tonos.')
        recording = Path(args.recording).expanduser().resolve() if args.recording else project/'session/export/calibration.wav'
        if not recording.exists() and not args.recording and sys.stdin.isatty():
            choice = ask('Si todavía no grabaste y guardaste el WAV, pulsa Enter. Si ya lo tienes, escribe la ruta del archivo')
            recording = Path(choice).expanduser().resolve() if choice else recording
        if recording.exists():
            if not args.recording and not yes('¿Guardaste solo Bajo_Quinto, sin efectos, incluyendo el silencio inicial y hasta el final de la guía, con los Hz indicados?'):
                print('Análisis pendiente; conserva la toma y revisa la exportación.')
            else:
                evaluate(project,config,recording)
        elif args.recording:
            raise ValueError('No existe el WAV indicado.')
        if not recording.exists():
            print('Siguiente paso: graba siguiendo la guía. Después guarda el WAV y vuelve a ejecutar learning setup.')
        print(f"Informe: {project/'INFORME.txt'}")
        print('Necesita revisión significa que faltan comprobaciones; no es una calificación de cómo tocas.')


def open_session():
    state_home = Path(os.environ.get('XDG_STATE_HOME', Path.home()/'.local/state'))/'bajoquinto-learning'
    pointer = state_home/'current.json'
    if not pointer.exists():
        raise ValueError('Primero ejecuta learning setup.')
    project = Path(read(pointer)['project'])
    config = read(project/'calibration.json')
    context = integration.inspect(Path(config['kit']))
    if context != config['context']:
        raise ValueError('Cambió la configuración del kit. Ejecuta learning setup para revisarla.')
    session = project/'session/Calibration.ardour'
    integration.verify_routing(session, context)
    binary = shutil.which('ardour9') or shutil.which('ardour')
    if not binary:
        raise ValueError('No se encontró Ardour para abrir la sesión.')
    # Do not let a second invocation be forwarded to an unrelated open session.
    active = subprocess.run(['pgrep','-f','/ardour-[0-9]'],capture_output=True,text=True)
    if active.returncode == 0:
        raise ValueError('Guarda y cierra Ardour; después ejecuta learning open para abrir la sesión correcta.')
    if active.returncode != 1:
        raise ValueError('No se pudo comprobar si Ardour está abierto.')
    with locked(project):
        if integration.prepare_input_meter(session):
            print('Medidor de Bajo_Quinto preparado para mostrar la entrada; respaldo guardado.')
    with (project/'launch.log').open('a') as log:
        subprocess.Popen([binary,str(session)],stdout=log,stderr=log,start_new_session=True)
    print('Abriendo tu sesión de calibración. No elijas otra de la lista de recientes.')
    print('Las conexiones guardadas coinciden con el kit. Falta comprobar sonido en Ardour.')


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description='Calibración local de bajo quinto; no envía datos.')
    commands = parser.add_subparsers(dest='command',required=True)
    wizard = commands.add_parser('setup',help='Preparar o continuar la calibración guiada')
    wizard.add_argument('--project',help='Carpeta privada; se recuerda para próximas ejecuciones')
    wizard.add_argument('--kit',help='Repositorio recording-kit; solo lectura')
    wizard.add_argument('--recording',help='WAV seco exportado desde cero; confirma esas condiciones al usar esta opción')
    commands.add_parser('validate',help='Comparar candidatos del detector con la escucha confirmada')
    commands.add_parser('review',help='Escuchar los cinco pares de la calibración analizada')
    commands.add_parser('open',help='Abrir directamente la sesión de calibración actual')
    args = parser.parse_args(argv)
    try:
        if args.command in ('review', 'validate'):
            if args.command == 'review':
                from .review import generate
            else:
                from .validation import audit as generate
            state = Path(os.environ.get('XDG_STATE_HOME', Path.home()/'.local/state'))/'bajoquinto-learning/current.json'
            project = Path(read(state)['project'])
            with locked(project):
                page = generate(project)
            print(f'Abre este archivo en tu navegador:\n{page}')
        elif args.command == 'open':
            open_session()
        else:
            setup(args)
        return 0
    except (OSError,ValueError,KeyError,TypeError,ET.ParseError,EOFError,subprocess.SubprocessError) as error:
        print('No se completó: '+str(error),file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('\nInterrumpido; archivos existentes conservados.',file=sys.stderr)
        return 130

if __name__ == '__main__':
    raise SystemExit(main())
