import json
import math
import os
from pathlib import Path
import shutil
import struct
import tempfile
import unittest
from unittest.mock import patch
import wave
import xml.etree.ElementTree as ET
from engine import integration, references
from engine.analysis import measure
from engine.cli import evaluate, report
from engine.storage import atomic, digest, locked, read


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='calibración ñ ')
        self.root = Path(self.temp.name)
        self.tuning = [['A2','A3'], ['D3','D3'], ['G3','G3'], ['C4','C4'], ['F4','F4']]

    def tearDown(self):
        self.temp.cleanup()

    def settings(self, rate=48000):
        routing = {'backend':'ALSA','device':'Synthetic device','instrument_input':'system:capture_1','master_outputs':['system:playback_1','system:playback_2']}
        atomic(self.root/'routing.json', routing)
        (self.root/'config').write_text(f'<Ardour><AudioMIDISetup><EngineStates><State active="1" backend="ALSA" input-device="Synthetic device" output-device="Synthetic device" sample-rate="{rate}" buffer-size="256" n-periods="2" input-latency="23" output-latency="27"/></EngineStates></AudioMIDISetup></Ardour>')
        with patch.dict(os.environ, STUDIO_ROUTING_CONFIG=str(self.root/'routing.json'), STUDIO_ARDOUR_CONFIG=str(self.root/'config')):
            return integration.inspect(self.root)

    def test_settings_read_only_and_non_48k(self):
        context = self.settings(44100)
        self.assertEqual(context['saved_settings']['sample-rate'],44100)
        self.assertFalse(context['absolute_latency_verified'])
        before = digest(self.root/'config')
        self.settings(44100)
        self.assertEqual(before,digest(self.root/'config'))

    def test_unknown_backend_rejected(self):
        self.settings()
        atomic(self.root/'routing.json',{'backend':'unknown'})
        with patch.dict(os.environ, STUDIO_ROUTING_CONFIG=str(self.root/'routing.json')):
            with self.assertRaises(ValueError):
                integration.inspect(self.root)

    def test_pitch_and_gate(self):
        self.assertEqual(references.pitch('A2'),45)
        self.assertEqual(references.pitch('Bb2'),46)
        self.assertIsNone(references.pitch('?'))
        with self.assertRaises(ValueError): references.pitch('A')
        plan = references.timeline(self.tuning)
        self.assertFalse(plan['fretted_enabled'])
        self.assertEqual(len([e for e in plan['events'] if e['block'].startswith('open_')]),15)
        self.assertEqual(plan['events'][0]['pitches_midi'],[45,57])
        self.assertEqual(len([e for e in plan['events'] if e['block']=='eighths']),16)
        self.assertNotIn(0,plan['click_seconds'])
        fretted = references.timeline(self.tuning,True)
        self.assertEqual(next(e for e in fretted['events'] if e['block']=='root_fifth' and e['fret']==7)['pitches_midi'],[52,64])

    def test_references_unknown_and_timeline(self):
        plan = references.generate(self.root,8000,[['?','?']]*5,False)
        with wave.open(str(self.root/'Exercise_Reference.wav')) as wav:
            self.assertEqual(wav.getnframes(),8000*103)
            self.assertEqual(set(wav.readframes(wav.getnframes())),{0})
        with wave.open(str(self.root/'Click.wav')) as wav:
            self.assertEqual(set(wav.readframes(55*8000)),{0})
            self.assertNotEqual(set(wav.readframes(8000)),{0})
        self.assertEqual(plan['reference_hashes']['Click.wav'],digest(self.root/'Click.wav'))

    def fixture(self, float_audio=False, silent=False):
        source = self.root/'toma ñ.wav'
        rate=8000
        with wave.open(str(source),'wb') as wav:
            wav.setparams((1,2,rate,0,'NONE','not compressed'))
            wav.writeframes(b'\0\0'*(rate*5))
            wav.writeframes(b''.join(struct.pack('<h',0 if silent else round(12000*math.sin(2*math.pi*220*i/rate))) for i in range(rate)))
        if float_audio:
            import subprocess
            target = self.root/'float.wav'
            subprocess.run(['ffmpeg','-v','error','-i',str(source),'-af','volume=4','-c:a','pcm_f32le',str(target)],check=True)
            return target
        return source

    def test_measurement_and_float_clipping(self):
        for float_audio in (False,True):
            source = self.fixture(float_audio)
            before = digest(source)
            m = measure(source,8000,6,[dict(id='silence',start=0,end=5)])
            self.assertEqual(m['sample_count'],48000)
            self.assertIsNone(m['noise_floor_dbfs'])
            self.assertIsNone(m['timing_error_ms'])
            self.assertIsNone(m['pitch_accuracy'])
            self.assertEqual(bool(m['samples_at_or_above_full_scale']),float_audio)
            self.assertEqual(before,digest(source))
            self.assertEqual(m['onset_review_candidates_seconds'],[5.0])

    def test_silence_unavailable_not_zero(self):
        m=measure(self.fixture(silent=True),8000,6,[dict(id='silence',start=0,end=5)])
        self.assertIsNone(m['sample_peak_dbfs'])
        self.assertEqual(m['onset_review_candidates_seconds'],[])

    def test_bad_rate_and_range(self):
        source=self.fixture()
        for rate,duration in ((44100,6),(8000,5)):
            with self.assertRaises(ValueError): measure(source,rate,duration,[])

    def test_schema_and_lock(self):
        atomic(self.root/'future.json',dict(schema_version=9))
        with self.assertRaises(ValueError): read(self.root/'future.json')
        with locked(self.root):
            with self.assertRaises(ValueError):
                with locked(self.root): pass

    def test_history_dedup_and_reference_mismatch(self):
        timeline=dict(schema_version=1,duration_seconds=6,blocks=[dict(id='silence',start=0,end=5)],reference_hashes={})
        atomic(self.root/'timeline.json',timeline)
        context=self.settings(8000)
        config=dict(calibration_id='synthetic',tuning=self.tuning,tuning_confirmed=True,context=context,gain_description='fixture',timeline_hash=digest(self.root/'timeline.json'))
        source=self.fixture()
        evaluate(self.root,config,source)
        evaluate(self.root,config,source)
        self.assertEqual(len(list((self.root/'evaluations').glob('*.json'))),1)
        self.assertEqual(len(list((self.root/'takes').glob('*.wav'))),1)
        result=read(self.root/'report.json')
        self.assertFalse(result['automatic_progression_enabled'])
        self.assertEqual(result['status'],'needs_review')
        timeline['duration_seconds']=7
        atomic(self.root/'timeline.json',timeline)
        with self.assertRaises(ValueError): evaluate(self.root,config,source)

    def test_private_tuning_defaults_preserve_pair_order(self):
        from engine.cli import collect_tuning
        folder = self.root/'preferences/bajoquinto-learning'
        folder.mkdir(parents=True)
        tuning = [list(reversed(pair)) for pair in self.tuning]
        atomic(folder/'instrument.json', dict(schema_version=1, tuning=tuning))
        with patch.dict(os.environ, XDG_CONFIG_HOME=str(folder.parent)), patch('builtins.input', side_effect=['', 'no']):
            actual, confirmed, fretted = collect_tuning()
        self.assertEqual(actual, tuning)
        self.assertTrue(confirmed)
        self.assertFalse(fretted)

    def test_spoken_timeline_preserves_silence_and_counts(self):
        from engine import guidance
        plan=guidance.timeline(self.tuning,False)
        self.assertEqual(len([e for e in plan['events'] if e['block'].startswith('open_')]),15)
        self.assertTrue(all(cue['start']>=5 for cue in plan['speech_cues']))
        self.assertEqual(plan['blocks'][0]['end'],5)
        counts=[b for b in plan['blocks'] if b['id'].startswith('count_')]
        self.assertEqual(len(counts),8)
        self.assertTrue(all(b['end']-b['start']==4 for b in counts))
        for block in counts:
            cues=[c for c in plan['speech_cues'] if block['start']<=c['start']<block['end']]
            self.assertEqual([c['text'] for c in cues],['uno','dos','tres','cuatro'])

    def test_input_meter_upgrade_preserves_audio_routing_and_backup(self):
        session=self.root/'Calibration.ardour'
        session.write_text('<Session version="7003"><Sources><Source name="original.wav"/></Sources><Routes><Route name="Bajo_Quinto" meter-point="MeterPostFader"><IO direction="Input"><Port><ExtConnection for="ALSA;;fixture" other="system:capture_1"/></Port></IO><Controllable name="monitor" value="2"/></Route></Routes></Session>')
        original=session.read_bytes()
        self.assertTrue(integration.prepare_input_meter(session))
        root=ET.parse(session).getroot()
        self.assertEqual(root.find('./Routes/Route').get('meter-point'),'MeterInput')
        root.find('./Routes/Route').set('meter-point','MeterPostFader')
        self.assertEqual(ET.tostring(root),ET.tostring(ET.fromstring(original)))
        backups=list(self.root.glob('*.bak'))
        self.assertEqual(len(backups),1)
        self.assertEqual(backups[0].read_bytes(),original)
        self.assertFalse(integration.prepare_input_meter(session))
        self.assertEqual(len(list(self.root.glob('*.bak'))),1)

    def test_open_uses_current_session_and_refuses_running_ardour(self):
        from engine.cli import open_session
        import subprocess
        state=self.root/'state/bajoquinto-learning'; state.mkdir(parents=True)
        project=self.root/'private calibration'; project.mkdir()
        atomic(state/'current.json',dict(schema_version=1,project=str(project)))
        context=self.settings()
        atomic(project/'calibration.json',dict(schema_version=1,kit=str(self.root),context=context))
        with patch.dict(os.environ,XDG_STATE_HOME=str(state.parent)), patch('engine.integration.inspect',return_value=context), patch('engine.integration.verify_routing') as verify, patch('engine.integration.prepare_input_meter',return_value=False), patch('engine.cli.shutil.which',return_value='/usr/bin/ardour'), patch('engine.cli.subprocess.run',return_value=subprocess.CompletedProcess([],1)), patch('engine.cli.subprocess.Popen') as launch:
            open_session()
            self.assertEqual(launch.call_args.args[0],['/usr/bin/ardour',str(project/'session/Calibration.ardour')])
            verify.assert_called_once_with(project/'session/Calibration.ardour',context)
            launch.reset_mock()
            with patch('engine.cli.subprocess.run',return_value=subprocess.CompletedProcess([],0)):
                with self.assertRaises(ValueError): open_session()
            launch.assert_not_called()

    def test_wizard_resume_relocation_and_invalidation(self):
        from engine.cli import main
        from contextlib import redirect_stdout, redirect_stderr
        import io
        context = self.settings(8000)
        project = self.root/'proyecto privado'
        def create(folder, settings):
            (folder/'session/export').mkdir(parents=True)
            (folder/'session/Calibration.ardour').write_text('synthetic session placeholder')
        env = dict(XDG_STATE_HOME=str(self.root/'state'), XDG_CONFIG_HOME=str(self.root/'preferences'))
        errors = io.StringIO()
        with patch.dict(os.environ,env), patch('engine.integration.inspect',return_value=context), patch('engine.integration.create',side_effect=create) as creation, patch('sys.stdin.isatty',return_value=False), redirect_stdout(io.StringIO()), redirect_stderr(errors):
            with patch('builtins.input',side_effect=['? ?']*5+['no','fixture gain','si']):
                self.assertEqual(main(['setup','--project',str(project),'--kit',str(self.root)]),0,errors.getvalue())
            before = digest(project/'session/Calibration.ardour')
            self.assertEqual(main(['setup']),0)
            self.assertEqual(creation.call_count,1)
            relocated = self.root/'sesión trasladada'
            project.rename(relocated)
            self.assertEqual(main(['setup','--project',str(relocated)]),0)
            self.assertEqual(before,digest(relocated/'session/Calibration.ardour'))
            updated = json.loads(json.dumps(context))
            updated['saved_settings']['input-latency'] += 1
            with patch('engine.integration.inspect',return_value=updated):
                self.assertEqual(main(['setup']),1)
            self.assertTrue(read(relocated/'report.json')['invalidated'])
            self.assertEqual(main(['setup']),1)
            self.assertEqual(before,digest(relocated/'session/Calibration.ardour'))

    @unittest.skipUnless(os.environ.get('LEARNING_TEST_ARDOUR')=='1','Opt-in real Ardour utilities, synthetic private session')
    def test_real_ardour_session(self):
        for rate in (44100,48000):
            project=self.root/str(rate); project.mkdir()
            context=self.settings(rate)
            plan=references.generate(project,rate,self.tuning,True,guided=(rate==48000))
            session=integration.create(project,context)
            root=ET.parse(session).getroot()
            self.assertEqual(root.get('sample-rate'),str(rate))
            self.assertEqual({r.get('name') for r in root.findall('./Routes/Route')},{'Master','Click 1','Exercise_Reference','Bajo_Quinto'} | ({'Guide'} if rate==48000 else set()))
            self.assertFalse(root.findall(".//Processor[@type='lv2']"))
            for name in ('Click 1','Exercise_Reference') + (('Guide',) if rate==48000 else ()):
                route=root.find(f"./Routes/Route[@name='{name}']")
                self.assertFalse(route.findall("./IO[@direction='Input']/Port/ExtConnection"))
                region=root.find(f"./Playlists/Playlist[@id='{route.get('audio-playlist')}']/Region")
                self.assertEqual(region.get('position','a0'),'a0')
                self.assertEqual(region.get('length'),f"a{plan['duration_seconds']*282240000}@a0")
            instrument=root.find("./Routes/Route[@name='Bajo_Quinto']")
            self.assertFalse(root.find(f"./Playlists/Playlist[@id='{instrument.get('audio-playlist')}']").findall('Region'))
            self.assertEqual(instrument.find("./IO[@direction='Input']/Port/ExtConnection").get('other'),'system:capture_1')
            self.assertEqual(instrument.find("./Controllable[@name='monitor']").get('value'),'2')
            self.assertEqual(instrument.get('meter-point'),'MeterInput')
            self.assertTrue(integration.verify_routing(session,context)['saved_routing_matches_kit'])
            before=digest(session)
            with self.assertRaises(ValueError): integration.create(project,context)
            self.assertEqual(before,digest(session))

if __name__=='__main__': unittest.main()
