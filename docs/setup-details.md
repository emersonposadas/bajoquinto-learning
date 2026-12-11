# Actualización: guía hablada

Las nuevas calibraciones añaden `Guide.wav`, voz española generada localmente con la biblioteca eSpeak NG instalada. No se usa un servicio ni se abre el dispositivo de audio para sintetizar. No se instala ningún paquete automáticamente. Si falta la biblioteca/voz, la preparación falla con un mensaje; no presenta una guía muda como terminada.

Los avisos, cuentas de cuatro pulsos y eventos esperados comparten la misma línea temporal. Se conserva el silencio inicial de cinco segundos. Cada bloque tiene tiempo para escuchar instrucciones antes de tocar. El rango total depende de si se incluyen ejercicios con trastes: consultar `GUIA.txt`; los rangos de la versión anterior descritos más abajo solo corresponden a sesiones antiguas. La voz no debe entrar en la señal seca; usar auriculares.

`learning open` comprueba las conexiones guardadas y abre el archivo de la calibración actual por su ruta completa. Si Ardour ya está abierto, pide guardarlo y cerrarlo para no abrir una sesión distinta. No cambia preferencias ni aplica latencia. La entrada y L/R siguen la configuración privada del kit. Falta la comprobación física de entrada y salida; el diagnóstico del archivo no certifica el estado del motor.

La actualización de una sesión anterior se prepara en otra carpeta, con otro calibration_id y timeline_hash. No se reescriben tomas ni se analizan WAV antiguos contra la nueva referencia. El almacenamiento privado conserva la versión previa y el puntero anterior. Para abrir una versión anterior, seleccionar su proyecto con `learning setup --project CARPETA`.

---

# BajoQuintoLearning

Calibración local guiada de bajo quinto, usando Ardour y la configuración Scarlett de `bajoquinto-recording-kit`. Primera fase: preparar, grabar y revisar evidencia. No necesita Internet ni API key y no envía datos.

## Empezar

Requiere Python 3.10+, FFmpeg/ffprobe y las utilidades de Ardour 9 (`ardour9-new_session`, `ardour9-lua`). No hay dependencias Python de audio adicionales. Se utiliza la configuración privada ALSA del kit y los ajustes guardados de Ardour, sin cambiarlos.

Desde este repositorio puedes ejecutar `./learning setup`. Para usar `learning` desde cualquier carpeta, instala el paquete con tu herramienta habitual, por ejemplo `pip install --user --no-build-isolation .`, o crea un enlace al ejecutable `learning` en una carpeta de tu `PATH`. No necesitas instalar ni modificar el recording kit.

```bash
learning setup
```

La primera vez:

1. Guarda y cierra Ardour. Conserva la configuración de Scarlett que ya funciona.
2. El asistente localiza `studio` o pregunta dónde está el recording kit.
3. Indica las dos notas **con octava** de cada orden, del par más grave al más agudo. Escribe `? ?` si no las conoces; no inventes valores. Confirma la numeración local.
4. Confirma los ejercicios con trastes solo si has revisado las posiciones y te resultan cómodas. Puedes dejarlos pendientes.
5. Abre la sesión que indica el asistente y sigue `GUIA.txt`. Tiene tiempos exactos, cuentas de cuatro pulsos y click a 60 BPM.
6. Graba únicamente `Bajo_Quinto`. Guarda la sesión y exporta esa pista mono, seca, desde cero hasta el final de la guía a `session/export/calibration.wav`.
7. Ejecuta otra vez `learning setup` y confirma las condiciones de exportación. Lee `INFORME.txt`.

La carpeta se recuerda. Por defecto está en `$XDG_DATA_HOME/bajoquinto-learning/calibration` (o `~/.local/share/bajoquinto-learning/calibration`); el puntero está en `$XDG_STATE_HOME/bajoquinto-learning` (o `~/.local/state/bajoquinto-learning`). Los datos deben estar **fuera de cualquier repositorio Git**. Los archivos nuevos son privados para el usuario.

Opciones para la primera configuración o una toma en otra ubicación:

```bash
learning setup --kit '/ruta/bajoquinto-recording-kit' --project '/ruta privada/Calibración ñ'
learning setup --recording '/otra carpeta/toma seca.wav'
```

`--recording` declara que el WAV es únicamente el instrumento seco, con origen cero, frecuencia y rango de la guía. No uses una mezcla Master, audio recortado ni una toma sin origen conocido. La herramienta verifica formato, frecuencia y duración; **no puede demostrar el origen temporal ni la ausencia de procesamiento solo por el WAV**. La selección/exportación de la toma en Ardour es manual en esta fase. No se resuelven todavía regiones, capas o punches automáticamente.

Respeta `STUDIO_ROUTING_CONFIG` y `STUDIO_ARDOUR_CONFIG` del kit. `LEARNING_RECORDING_KIT` permite indicar su ubicación inicial. No se llama a comandos de descarga, PipeWire ni aplicación de latencia. La creación no requiere abrir el dispositivo físico.

## Qué se graba

La guía generada es la autoridad para los tiempos; todos los WAV empiezan en cero.

| Tiempo | Acción |
|---|---|
| 0–5 s | Silencio, cuerdas apagadas; sin click ni referencia |
| 5–55 s | Cinco órdenes al aire: 10 s por orden, ataques al inicio, +3 y +6 s |
| 55–59 s | Cuenta de cuatro pulsos |
| 59–67 s | Ocho negras al aire en el orden 1 |
| 71–75 s | Cuenta de cuatro pulsos |
| 75–83 s | Dieciséis corcheas en ocho pulsos |
| 83–87 s | Cuenta de cuatro pulsos |
| 87–99 s | Alternar notas que dejas sonar y notas que apagas |
| 99–143 s, opcional | Cuentas, cromático 1-2-3-4, fundamental/quinta 0-7 y transición 0-2, siempre en el orden 1 |

Final: 103 s sin ejercicios con trastes; 147 s con ellos. Los huecos son descanso. Los patrones con trastes avanzan a un ataque cada dos segundos. Si no resulta cómodo, detente y deja el bloque pendiente; todavía no hay regeneración automática a otro tempo.

Usa auriculares. El click no debe entrar en la señal del instrumento. No armes las pistas de referencia. Desactiva el metrónomo interno de Ardour. `Exercise_Reference` contiene tonos sintéticos de las alturas confirmadas, preservando ambas cuerdas; una afinación no confirmada deja esa referencia en silencio. No imita el timbre real ni mide afinación. Puedes silenciarla. No uses efectos, normalización, cuantización ni estiramiento. La sesión nueva tiene monitorización de disco; escucha la entrada con el Direct Monitor habitual de Scarlett, sin duplicación.

Graba los pares normalmente; no se exige aislar cada cuerda. No necesitas grabar video ni conectar un loopback. Las sesiones de canciones del kit permanecen independientes.

## Informe y límites honestos

`INFORME.txt` resume la evidencia; `report.json` conserva estructura y condiciones. Mide pico de muestra, RMS, ruido durante los primeros cinco segundos y muestras cercanas/a escala completa. La medida de ruido solo tiene sentido si ese tramo realmente es silencio. Silencio digital se representa con `null`, no como 0 dBFS. Los valores no descartan saturación analógica previa ni demuestran señal utilizable por sí solos.

Los candidatos de ataque (envolvente en ventanas de 10 ms y separación mínima de 150 ms) son **etiquetas para revisar**, no notas contadas ni puntuaciones de precisión. Los umbrales de este detector exploratorio no son criterios de aprobación. Las cuerdas dobles pueden producir falsos candidatos. No se publican exactitud de afinación, errores de tiempo, articulación ni puntuaciones de ejecución: siguen como `null`.

El informe permanece en **necesita revisión**. La progresión automática está bloqueada, incluso tras confirmar afinación. Falta validar con grabaciones reales anotadas y revisar eventos representativos en Ardour. Los valores de latencia guardados no certifican latencia física; tocar a click no permite medirla. No se suman ni reaplican compensaciones. Calibración no equivale a nivel musical; la línea base con varias tomas pertenece a la siguiente fase.

## Repetir, recuperar y respaldar

- Repite solo los bloques dudosos en la misma sesión, conservando las tomas anteriores. Exporta el rango completo con el mismo origen y otro nombre. El informe muestra medidas por bloque; los bloques no interpretados quedan pendientes y no se mezclan automáticamente con otras tomas.
- Cada WAV analizado se copia intacto a `takes/` con SHA-256. `evaluations/` conserva registros por toma, calibración y versión de detector. Repetir el mismo archivo no cuenta como otra interpretación. `report.json` e `INFORME.txt` son vistas actuales reemplazables; el historial no se borra.
- Si cambian los ajustes guardados, o declaras un cambio de afinación, ganancia o conexión física, se invalida la calibración. El historial queda intacto. Prepara otra versión con `--project CARPETA_NUEVA`; en esta fase la nueva versión usa una sesión independiente para no alterar la anterior. Puedes repetir únicamente las condiciones afectadas, pero la aceptación seguirá pendiente. La migración selectiva de métricas entre versiones todavía no está implementada.
- No se detectan automáticamente movimientos de la perilla de ganancia ni cambios de afinación: decláralos al reanudar. Si usas `--recording`, eres responsable de conservar las condiciones; la opción evita esa pregunta interactiva.
- Si falla la preparación, conserva la carpeta parcial y `preparation.log`, y elige una carpeta nueva. Nunca se reescribe una sesión existente. El bootstrap XML de la sesión nueva guarda un respaldo `Calibration.before-import.bak`.
- Copia toda la carpeta privada para respaldar sesión, medios, referencias, registros y afinación. Para restaurar o moverla, pasa su nueva ruta con `--project`; no depende de la ubicación anterior de la sesión. No hay un servicio de backup automático.
- Las escrituras JSON/texto son atómicas; un bloqueo impide dos operaciones simultáneas sobre el mismo proyecto. Una interrupción conserva medios y archivos parciales para inspección. No hay reparación automática de datos corruptos ni migración de esquemas desconocidos.

## Desarrollo y validación

```bash
python3 -m unittest discover -s tests -v
LEARNING_TEST_ARDOUR=1 python3 -m unittest discover -s tests -v
```

La segunda orden ejecuta utilidades reales de Ardour sobre sesiones temporales sintéticas a 44,1 y 48 kHz. Puede requerir un entorno que permita los recursos del motor dummy de Ardour. No abre Scarlett ni utiliza grabaciones personales. Ver [contrato de integración](integration.md).

`learning practice`, `learning evaluate` de uso cotidiano, catálogo completo de ejercicios, baseline, coach IA y despliegue no están implementados. El análisis de calibración se realiza reanudando `learning setup`. Estado local, push, IA y despliegue se muestran por separado. Todo permanece local.

Nota de Ardour: la pista de click aparece como **`Click 1`**, porque `Click` está reservado para el metrónomo interno. Es la pista que reproduce `Click.wav`.
