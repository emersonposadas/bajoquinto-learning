"""Offline Spanish speech through the installed eSpeak NG retrieval API.
Audio is synthesized to memory; this module never opens an audio device.
"""
import array
import ctypes as C
import ctypes.util


class Speaker:
    def __init__(self):
        library = ctypes.util.find_library('espeak-ng')
        if not library:
            raise ValueError('Falta eSpeak NG para generar la guía hablada local.')
        self.lib = C.CDLL(library)
        self.lib.espeak_Initialize.argtypes = [C.c_int,C.c_int,C.c_char_p,C.c_int]
        self.lib.espeak_Initialize.restype = C.c_int
        self.rate = self.lib.espeak_Initialize(2, 0, None, 0x8000)
        if self.rate <= 0:
            raise ValueError('No se pudo iniciar la voz local.')
        self.callback_type = C.CFUNCTYPE(C.c_int,C.POINTER(C.c_short),C.c_int,C.c_void_p)
        self.chunks = []
        def capture(data, count, events):
            if data and count > 0:
                self.chunks.append(C.string_at(data, count*2))
            return 0
        self.callback = self.callback_type(capture)
        self.lib.espeak_SetSynthCallback.argtypes = [self.callback_type]
        self.lib.espeak_SetSynthCallback(self.callback)
        self.lib.espeak_SetVoiceByName.argtypes = [C.c_char_p]
        if self.lib.espeak_SetVoiceByName(b'es') != 0:
            raise ValueError('No está disponible la voz española local.')
        self.lib.espeak_SetParameter.argtypes = [C.c_int,C.c_int,C.c_int]
        self.lib.espeak_SetParameter(1, 160, 0)
        self.lib.espeak_Synth.argtypes = [C.c_char_p,C.c_size_t,C.c_uint,C.c_int,C.c_uint,C.c_uint,C.c_void_p,C.c_void_p]

    def say(self, text, rate):
        self.chunks = []
        message = text.encode('utf-8')
        if self.lib.espeak_Synth(message,len(message)+1,0,1,0,1,None,None) != 0:
            raise ValueError('Falló la generación de un aviso hablado.')
        source = array.array('h'); source.frombytes(b''.join(self.chunks))
        if not source:
            raise ValueError('El aviso hablado no contiene audio.')
        # Resampling applies ONLY to newly synthesized guidance, never performance.
        output = array.array('h')
        for i in range(round(len(source)*rate/self.rate)):
            position = i*self.rate/rate
            left = min(int(position),len(source)-1)
            right = min(left+1,len(source)-1)
            output.append(round(source[left]+(source[right]-source[left])*(position-left)))
        return output

    def close(self):
        self.lib.espeak_Terminate()
