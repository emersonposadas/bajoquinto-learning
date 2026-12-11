# Contrato de integración — fase 1

Auditoría de solo lectura del recording kit local, commit `99d2e078d075aba16969589f66b396cd89bc9ad1`: AGENTS.md, README, `studio.py`, `routing.py`, `calibration.py`, scripts Lua y pruebas. Utilidades locales inspeccionadas mediante `--help`/`--version`: `ardour-utils 9.0.0~ds`, XML de sesión 7003. No se modificó el kit. Los valores personales de dispositivo, puertos y latencias quedan exclusivamente en almacenamiento privado, no en esta documentación.

## Reutilizado y adaptado

- Se lee la configuración que utiliza `studio`: `config/routing.json` o `STUDIO_ROUTING_CONFIG`, y el estado ALSA activo **guardado** de Ardour 9 (`STUDIO_ARDOUR_CONFIG` o XDG). Se exige la misma interfaz guardada de entrada/salida. No implica que el motor esté activo ni que el hardware esté comprobado.
- `studio new`/`finish` existen, pero crean sesiones de canciones: 48 kHz, acompañamiento a 5 s y ACE EQ activo. No sirven directamente para calibración seca. `studio setup` no está implementado. No se llama a comandos propuestos inexistentes.
- La sesión técnica usa las mismas utilidades oficiales `ardour9-new_session` y `ardour9-lua` y el patrón probado de creación de pistas/MonitorDisk. Se conserva la frecuencia guardada, sin imponer 48 kHz. No se importa el paquete Python interno `src` del kit ni se alteran sus funciones.
- La API Lua headless auditada del kit no ofrece importación de archivos. Se adapta su bootstrap XML **solo sobre la sesión nueva generada por Ardour**, comprobando versión 7003, pistas vacías y frecuencia. Ardour carga y guarda las regiones por Lua para establecer/verificar origen cero y longitud real. Se copian referencias a `interchange/.../audiofiles`.
- El ruteo nuevo sigue `configure_inputs` del kit: entrada física mono exclusivamente en `Bajo_Quinto`, referencias sin entrada física, pistas a Master y Master solo a L/R configuradas. No se añaden plugins. El metrónomo interno queda sin conexiones; la guía pide desactivarlo.
- Los offsets guardados se registran como evidencia, no se aplican al audio ni se interpretan como una medición. No se ejecutan comandos PipeWire/JACK ni cambios de preferencias, servicios o hardware.
- WAV originales de Ardour permanecen intactos. El análisis actual recibe una exportación seca de la pista elegida por el músico, no un render Master. No automatiza resolución de regiones, comping, offsets de fuente o relocación de fuentes externas. El origen temporal exige declaración humana además de verificar duración/frecuencia.

## Dependencias y compatibilidad

Python 3.10+ estándar (sin NumPy/librosa); FFmpeg y ffprobe externos para decodificar PCM/float sin remuestreo. El algoritmo tiene versión explícita y tolerancias sintéticas comprobadas. No se afirma reproducibilidad bit a bit entre versiones no probadas de FFmpeg. Ardour 9/XML 7003 es el único adaptador de sesión implementado; otras versiones se rechazan. La comprobación de puertos sigue el contrato ALSA del kit; JACK no está implementado en learning.

## Aceptación pendiente con el músico

Abrir la sesión generada en la GUI y comprobar entradas/salidas, nivel real, ausencia de doble monitorización y efectos, aislamiento del click, continuidad y XRUNs. Confirmar afinación de ambos componentes y convención de órdenes. Grabar y anotar ejemplos de ataques/armónicos dobles, con muestras de silencio, sustain y apagado. Medir cobertura y errores antes de fijar tolerancias de detector o habilitar aceptación/progresión. No se dispone aún de estas grabaciones: no se inventan fixtures reales ni resultados.

Ardour reserva el nombre `Click` para su metrónomo interno: al solicitar esa pista, Ardour 9 la crea como **`Click 1`**. El adaptador valida ese nombre real; el archivo sigue siendo `Click.wav`. Las utilidades de preparación usan un `XDG_CONFIG_HOME` privado dentro del proyecto (`.utility-config/`) para no heredar conexiones auxiliares ni escribir preferencias personales. La configuración de dispositivo se lee antes, desde la configuración real; no se sustituye la configuración de la GUI.

## Verificación realizada

Pruebas sintéticas de lectura ALSA sin cambios, frecuencia guardada distinta de 48 kHz, referencias desconocidas/silenciosas, mapeo de octavas/pares y trastes, click/cuentas, detección de silencio, PCM/float por encima de escala, rangos/frecuencias incompatibles, deduplicación, mismatch de referencias, versiones de esquema y bloqueo concurrente. El flujo guiado se prueba con entrada sintética para reanudación, traslado e invalidación persistente.

La integración **real** con las utilidades Ardour pasó a 44,1 y 48 kHz, comprobando tres pistas y Master, origen/duración de ambas referencias, playlist de instrumento vacía, entrada mono, monitorización de disco, ausencia de plugins y rechazo de sobrescritura. La ejecución inicial dentro del aislamiento no creó sesión; se verificó fuera de él con motor dummy y sesiones sintéticas temporales. No se verificó la GUI ni el hardware y no se ejecutó una grabación humana.


## Guía hablada y comprobación ampliada

La versión `calibration-spoken-2` añade una pista mono `Guide` sin entrada física, conectada exclusivamente a Master. Conserva cinco segundos de silencio inicial. Las instrucciones y cuentas se sintetizan localmente mediante la [API de recuperación de eSpeak NG](https://github.com/espeak-ng/espeak-ng/blob/master/src/include/espeak-ng/speak_lib.h), sin reproducción ni envío de texto. Solo se remuestrea la voz sintética al sample rate de la sesión; nunca audio del instrumento.

`verify_routing` comprueba entrada física de instrumento, ausencia de entradas en referencias, ambos extremos de conexiones a Master, salidas L/R exclusivas y selección de interfaz. No certifica conexiones activas ni señal. Se mantiene la codificación `ExtConnection` del kit, contrastada con [Port::set_state de Ardour](https://github.com/Ardour/ardour/blob/master/libs/ardour/port.cc). No se encontró una diferencia de puertos entre el archivo inicial de calibración y el kit; sigue pendiente identificar el fallo reportado en la GUI. Las sesiones de prueba en recientes también se llaman Calibration; `learning open` evita esa ambigüedad mediante la ruta completa.

La prueba real de utilidades pasó incluyendo importación de voz, longitudes y conexiones a 48 kHz, además del caso anterior a 44,1 kHz. No equivale a una prueba física con Scarlett.
