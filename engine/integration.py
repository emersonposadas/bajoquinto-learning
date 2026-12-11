"""Ardour 9 / XML 7003 adapter, based on the audited recording-kit contract.
Never writes to the kit, preferences, or an existing session.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from .storage import atomic


def inspect(kit):
    routing_path = Path(os.environ.get('STUDIO_ROUTING_CONFIG', str(kit / 'config/routing.json')))
    routing = json.loads(routing_path.read_text())
    if routing.get('backend') != 'ALSA':
        raise ValueError('Esta primera versión requiere el backend ALSA guardado del kit; no se cambia el backend.')
    device = routing.get('device')
    outputs = routing.get('master_outputs', [])
    if not isinstance(device, str) or not device or ';' in device or routing.get('calibration'):
        raise ValueError('Configuración ALSA del kit inválida o contiene compensación legacy.')
    if not re.fullmatch(r'system:capture_[1-9][0-9]*', routing.get('instrument_input', '')) or len(outputs) != 2 or len(set(outputs)) != 2 or any(not re.fullmatch(r'system:playback_[1-9][0-9]*', p) for p in outputs):
        raise ValueError('Revisa los puertos ALSA en la configuración privada del kit.')
    config = Path(os.environ.get('STUDIO_ARDOUR_CONFIG', str(Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config')) / 'ardour9/config')))
    states = ET.parse(config).findall('.//AudioMIDISetup/EngineStates/State')
    states = [s for s in states if s.get('active') == '1' and s.get('backend') == 'ALSA' and s.get('input-device') == device and s.get('output-device') == device]
    if len(states) != 1:
        raise ValueError('Guarda en Ardour la misma interfaz ALSA de entrada/salida que usa studio y vuelve a intentar.')
    settings = {}
    for key in ('sample-rate', 'buffer-size', 'n-periods', 'input-latency', 'output-latency'):
        settings[key] = int(states[0].get(key, '-1'))
        if settings[key] < (0 if 'latency' in key else 1):
            raise ValueError('Ajuste guardado ausente o inválido: ' + key)
    if not 8000 <= settings['sample-rate'] <= 192000:
        raise ValueError('Frecuencia fuera del rango implementado.')
    return {'routing': routing, 'saved_settings': settings, 'effective_settings_verified': False,
            'absolute_latency_verified': False}


def run(args, log):
    utility_config = log.parent / '.utility-config'
    utility_config.mkdir(exist_ok=True)
    env = dict(os.environ, XDG_CONFIG_HOME=str(utility_config))
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=120, env=env)
    with log.open('a') as stream:
        stream.write(result.stdout + result.stderr)
    if result.returncode:
        raise ValueError('Falló una utilidad de Ardour. Consulta preparation.log; se conserva la carpeta parcial.')
    return result.stdout


def create(project, context):
    session_dir = project / 'session'
    if session_dir.exists():
        raise ValueError('Ya existe session/. No se modifica; conserva la carpeta parcial o elige otro destino.')
    for tool in ('ardour9-new_session', 'ardour9-lua'):
        if not shutil.which(tool):
            raise ValueError('Falta la utilidad ' + tool)
    log = project / 'preparation.log'
    rate = context['saved_settings']['sample-rate']
    run(['ardour9-new_session', '-s', rate, '-m', '2', session_dir, 'Calibration'], log)
    session = session_dir / 'Calibration.ardour'
    if not session.is_file():
        raise ValueError('Ardour no creó la sesión; consulta preparation.log (posible restricción del entorno).')
    script = Path(__file__).with_name('session.lua')
    guided = (project/'Guide.wav').exists()
    mode = 'guided' if guided else 'basic'
    references = ('Click 1', 'Exercise_Reference') + (('Guide',) if guided else ())
    if 'LEARNING_SESSION_OK' not in run(['ardour9-lua', script, session_dir, 'create', mode], log):
        raise ValueError('Ardour no confirmó la creación de pistas.')
    tree = ET.parse(session)
    root = tree.getroot()
    if root.get('version') != '7003' or int(root.get('sample-rate', '0')) != rate:
        raise ValueError('Versión XML o frecuencia de Ardour no compatible; no se importa.')
    shutil.copy2(session, session.with_suffix('.before-import.bak'))
    media_dirs = list((session_dir / 'interchange').glob('*/audiofiles'))
    if len(media_dirs) != 1:
        raise ValueError('Directorio de medios ambiguo.')
    next_id = max(int(e.get('id')) for e in root.iter() if e.get('id', '').isdigit()) + 100
    for name in references:
        route = root.find(f"./Routes/Route[@name='{name}']")
        if route is None:
            raise ValueError('Ardour no creó la pista esperada: ' + name)
        playlist = root.find(f"./Playlists/Playlist[@id='{route.get('audio-playlist')}']")
        if playlist is None or playlist.findall('Region'):
            raise ValueError('La referencia no está vacía.')
        media = media_dirs[0] / ('Click.wav' if name == 'Click 1' else name + '.wav')
        shutil.copy2(project / media.name, media)
        ET.SubElement(root.find('Sources'), 'Source', {'id': str(next_id), 'name': media.name,
            'type': 'audio', 'channel': '0', 'flags': '', 'natural-position': 'a0'})
        ET.SubElement(playlist, 'Region', {'id': str(next_id + 1), 'name': name, 'type': 'audio',
            'channels': '1', 'start': 'a0', 'length': 'a0@a0', 'source-0': str(next_id), 'master-source-0': str(next_id)})
        next_id += 2
    root.set('id-counter', str(next_id))
    atomic(session, ET.tostring(root, encoding='unicode'))
    if 'LEARNING_SESSION_OK' not in run(['ardour9-lua', script, session_dir, 'finalize', mode], log):
        raise ValueError('Ardour no confirmó duración/origen de referencias.')
    # Routing bootstrap mirrors recording-kit configure_inputs, on this NEW session only.
    root = ET.parse(session).getroot()
    routing = context['routing']
    backend = 'ALSA;;' + routing['device']
    for port in root.findall('.//IO/Port'):
        for connection in list(port):
            if connection.tag in ('Connection', 'ExtConnection'):
                port.remove(connection)
    master = root.find("./Routes/Route[@name='Master']")
    inputs = master.findall("./IO[@direction='Input']/Port")
    outputs = master.findall("./IO[@direction='Output']/Port")
    if len(inputs) != 2 or len(outputs) != 2:
        raise ValueError('Master estéreo requerido.')
    for port, target in zip(outputs, routing['master_outputs']):
        ET.SubElement(port, 'ExtConnection', {'for': backend, 'other': target})
    for name in (*references, 'Bajo_Quinto'):
        route = root.find(f"./Routes/Route[@name='{name}']")
        if route.findall("./Processor[@type='lv2']"):
            raise ValueError('La sesión de calibración debe estar libre de efectos.')
        ports = route.findall("./IO[@direction='Input']/Port")
        if len(ports) != 1:
            raise ValueError('Entrada mono requerida.')
        if name == 'Bajo_Quinto':
            ET.SubElement(ports[0], 'ExtConnection', {'for': backend, 'other': routing['instrument_input']})
        ports = route.findall("./IO[@direction='Output']/Port")
        if len(ports) != 2:
            raise ValueError('Salida estéreo requerida.')
        for port, target in zip(ports, inputs):
            ET.SubElement(port, 'Connection', {'other': target.get('name')})
            ET.SubElement(target, 'Connection', {'other': port.get('name')})
    for tag in ('EngineHints', 'EngineState'):
        old = root.find(tag)
        if old is not None:
            root.remove(old)
    hints = {'backend': 'ALSA', 'input-device': routing['device'], 'output-device': routing['device']}
    ET.SubElement(root, 'EngineHints', hints)
    ET.SubElement(ET.SubElement(root, 'EngineState'), 'PortEngine', dict(hints, driver=''))
    option = root.find("./Config/Option[@name='default-time-domain']")
    if option is not None:
        option.set('value', 'AudioTime')
    atomic(session, ET.tostring(root, encoding='unicode'))
    (session_dir / 'export').mkdir(exist_ok=True)
    verify_routing(session, context)
    return session


def verify_routing(session, context):
    """Verify saved links, including both ends of internal links. Not a live test."""
    root = ET.parse(session).getroot()
    routing = context['routing']
    backend = 'ALSA;;' + routing['device']
    errors = []
    routes = {route.get('name'):route for route in root.findall('./Routes/Route')}
    master = routes.get('Master')
    if master is None or 'Bajo_Quinto' not in routes:
        raise ValueError('Faltan Master o Bajo_Quinto en la sesión seleccionada.')
    def links(port):
        return [(e.tag,e.get('for'),e.get('other')) for e in port if e.tag in ('Connection','ExtConnection') and e.get('other')]
    for direction, expected in (('Output',routing['master_outputs']),):
        ports = master.findall(f"./IO[@direction='{direction}']/Port")
        if len(ports)!=2 or [links(p) for p in ports] != [[('ExtConnection',backend,target)] for target in expected]:
            errors.append('Master no sale exclusivamente a las salidas L/R del kit.')
    master_inputs = master.findall("./IO[@direction='Input']/Port")
    if len(master_inputs)!=2:
        errors.append('Master no tiene dos entradas.')
    else:
        reverse = [[],[]]
        for name, route in routes.items():
            if name=='Master': continue
            ports=route.findall("./IO[@direction='Input']/Port")
            expected = [[('ExtConnection',backend,routing['instrument_input'])]] if name=='Bajo_Quinto' else [[]]
            if [links(p) for p in ports] != expected:
                errors.append('Entrada incorrecta: '+name)
            outputs=route.findall("./IO[@direction='Output']/Port")
            if [links(p) for p in outputs] != [[('Connection',None,p.get('name'))] for p in master_inputs]:
                errors.append('Salida incorrecta: '+name)
            for i,port in enumerate(outputs[:2]):
                reverse[i].append(('Connection',None,port.get('name')))
        if any(sorted(links(p))!=sorted(expected) for p,expected in zip(master_inputs,reverse)):
            errors.append('Conexiones de entrada a Master incompletas.')
    hints=root.find('EngineState/PortEngine')
    if hints is None or any(hints.get(k)!=v for k,v in {'backend':'ALSA','input-device':routing['device'],'output-device':routing['device']}.items()):
        errors.append('La sesión solicita otro dispositivo o backend.')
    if errors:
        raise ValueError(' '.join(errors))
    return {'saved_routing_matches_kit':True,'live_connections_verified':False}


def prepare_input_meter(session):
    """For a CLOSED managed session: display input without software monitoring.
    Caller must check that Ardour is closed. No audio, IO or gain changes.
    Ardour's Route::set_state applies this field with set_meter_point on load.
    """
    from datetime import datetime, timezone
    tree = ET.parse(session)
    root = tree.getroot()
    route = root.find("./Routes/Route[@name='Bajo_Quinto']")
    if root.get('version') != '7003' or route is None:
        raise ValueError('Sesión no compatible para configurar el medidor de entrada.')
    if route.get('meter-point') == 'MeterInput':
        return False
    backup = session.with_name(session.name + '.before-input-meter-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f') + '.bak')
    shutil.copy2(session,backup)
    route.set('meter-point','MeterInput')
    atomic(session,ET.tostring(root,encoding='unicode'))
    return True
