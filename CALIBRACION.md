# Guardar la grabación para revisarla

Haz esto después de grabar siguiendo `GUIA.txt`. Si aún no preparaste la sesión, empieza por [README.md](README.md).

## 1. Guarda lo que acabas de tocar

Detén la grabación en Ardour y guarda la sesión. Así conservas el original, aunque necesites repetir la exportación.

## 2. Crea el archivo que leerá el programa

Exportar significa guardar el sonido en un archivo WAV. Para esta prueba queremos escuchar **solo tu instrumento**, sin los sonidos que marcan el pulso ni las notas de ejemplo.

En la ventana de exportación de Ardour, comprueba estos valores. Los nombres de los controles pueden variar según el idioma de Ardour:

| Qué elegir | Valor |
|---|---|
| Pista que vas a guardar | `Bajo_Quinto`, no la mezcla `Master` |
| Canales | Mono: un solo canal de audio |
| Inicio | 0 segundos, incluyendo el silencio inicial |
| Final | El que indica `GUIA.txt` de esta sesión; la guía hablada dura más que la anterior |
| Formato de archivo | WAV |
| Calidad | PCM de 24 bits o float de 32 bits |
| Frecuencia | El número de Hz indicado en `GUIA.txt`; conserva el de la sesión |
| Normalizar / recortar silencios | Desactivado |

No añadas efectos a la pista. Guarda el archivo con el nombre **calibration.wav**, dentro de la carpeta **export** de esa sesión. La guía generada muestra la ruta completa.

Si no encuentras cómo elegir únicamente `Bajo_Quinto`, detente en ese paso: no elijas `Master` para salir del paso, porque incluiría los sonidos de referencia y el análisis sería incorrecto.

No necesitas exportar también el click: el programa ya creó su archivo.

## 3. Pide la revisión

En la terminal, vuelve a escribir:

```bash
learning setup
```

Si pregunta por cambios, responde `no` solo si mantuviste la afinación, la perilla de entrada y las conexiones. Si cambiaste algo, responde `si`.

Si encuentra el WAV, te pedirá confirmar que contiene solo el instrumento. Si lo guardaste en otra carpeta, puedes indicar dónde está cuando te lo pregunte.

Al terminar, abre **INFORME.txt** en la ruta que muestra el programa. Comprobará el nivel del sonido y el ruido. Todavía no califica tu forma de tocar ni confirma automáticamente la afinación.

## Si necesitas repetir

Conserva la grabación anterior. Puedes repetir solo la parte que salió mal, pero guarda el nuevo WAV con otro nombre y mantén el inicio y final de la guía. No cambies la velocidad de las referencias: si el ejercicio es incómodo, deja esa parte pendiente.

## Ya grabé: escuchar los cinco pares

Ejecuta `learning review` y abre en tu navegador el archivo `ESCUCHAR.html`
que aparece. Tiene un botón de audio por par. No necesitas buscar segundos ni
abrir Ardour. Escucha si hay tres golpes separados en cada uno y si tocaste el
par indicado. Comunica qué par suena distinto, si lo hay; no repitas toda la
calibración antes de revisar.

Los recortes son copias exactas de las muestras del WAV analizado. El original
se conserva. Esta escucha no confirma por sí sola las octavas de ambas cuerdas
ni valida el detector: aún hacen falta etiquetas manuales de ataques y comparar
sus resultados. No habilita progresión ni el maestro de IA.

## Comprobar el detector

Después de guardar la confirmación de escucha, `learning validate` compara los
candidatos del detector con los golpes escuchados y guarda un informe privado.
Una diferencia puede ser un error del detector: no significa que tocaste mal
ni exige repetir la toma. Que coincidan los conteos tampoco demuestra que los
tiempos sean correctos. La validación temporal necesita etiquetas independientes.
