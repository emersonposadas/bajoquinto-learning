"""Spoken directions and all reference events share the saved Ardour timeline."""
import array
import sys
import wave
from .speech import Speaker
from .references import pitch


def timeline(tuning, fretted):
    blocks = [dict(id='silence',start=0,end=5,instruction='Espera sin tocar.')]
    cues = [dict(start=5,end=15,text='Vamos a empezar. Escucha las instrucciones. Toca solamente cuando lleguen los tonos. Usa los dos hilos de cada par juntos.')]
    events, clicks = [], []
    cursor = 15
    def block(name, text, length, offsets, frets=None, course=1, paced=False):
        nonlocal cursor
        cues.append(dict(start=cursor,end=cursor+8,text=text))
        blocks.append(dict(id='instruction_'+name,start=cursor,end=cursor+8,instruction=text))
        count = cursor+8
        blocks.append(dict(id='count_'+name,start=count,end=count+4,instruction='Escucha: uno, dos, tres, cuatro. Después empieza.'))
        for i,word in enumerate(('uno','dos','tres','cuatro')):
            cues.append(dict(start=count+i,end=count+i+1,text=word))
        start=count+4
        blocks.append(dict(id=name,start=start,end=start+length,instruction=text))
        clicks.extend(range(start,start+length) if paced else (start+offset for offset in offsets))
        for i,offset in enumerate(offsets):
            fret=frets[i % len(frets)] if frets else 0
            pair=[pitch(p) for p in tuning[course-1]]
            events.append(dict(block=name,time_seconds=start+offset,course=course,fret=fret,
                               pitches_midi=[p+fret if p is not None else None for p in pair]))
        cursor=start+length
    for course,word in enumerate(('uno','dos','tres','cuatro','cinco'),1):
        block('open_'+str(course),f'Par {word}, sin pisar trastes. Toca una vez con cada tono. Deja sonar y apaga antes del siguiente.',10,[0,3,6],course=course)
    block('quarters','Vuelve al par uno. Sin pisar trastes. Toca una vez con cada clic. Son ocho veces.',8,list(range(8)),paced=True)
    block('eighths','Mismo par. Ahora toca dos veces por clic, durante ocho clics.',8,[i/2 for i in range(16)],paced=True)
    block('articulation','Par uno. Alterna: deja sonar, apaga pronto. Repite con los cuatro tonos.',12,[0,3,6,9])
    if fretted:
        block('chromatic','Par uno. Trastes uno, dos, tres, cuatro. Una nota por tono. Repite dos veces.',16,list(range(0,16,2)),[1,2,3,4])
        block('root_fifth','Par uno. Alterna al aire y traste siete. Una nota por tono. Cuatro notas.',8,[0,2,4,6],[0,7])
        block('transition','Par uno. Alterna al aire y traste dos. Una nota por tono. Cuatro notas.',8,[0,2,4,6],[0,2])
    cues.append(dict(start=cursor,end=cursor+5,text='Terminamos. Ya puedes detener y guardar la grabación.'))
    return dict(schema_version=1,version='calibration-spoken-2',bpm=60,duration_seconds=cursor+5,
                blocks=blocks,events=events,click_seconds=clicks,fretted_enabled=fretted,speech_cues=cues)


def render(project, rate, plan):
    samples=array.array('h',[0])*(rate*plan['duration_seconds'])
    speaker=Speaker()
    try:
        for cue in plan['speech_cues']:
            audio=speaker.say(cue['text'],rate)
            if len(audio) > round((cue['end']-cue['start'])*rate):
                raise ValueError('El aviso hablado no cabe en su intervalo; no se recorta ni acelera: '+cue['text'])
            offset=round(cue['start']*rate)
            samples[offset:offset+len(audio)]=audio
    finally:
        speaker.close()
    if sys.byteorder!='little': samples.byteswap()
    with wave.open(str(project/'Guide.wav'),'wb') as wav:
        wav.setparams((1,2,rate,0,'NONE','not compressed'))
        wav.writeframes(samples.tobytes())
