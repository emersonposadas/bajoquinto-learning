# BajoQuintoLearning

Vamos a hacer una grabación corta para comprobar que el programa recibe bien el sonido de tu bajo quinto. No es un examen y no tienes que tocar perfecto.

## Empieza aquí

1. Conecta el bajo quinto a Scarlett y ponte los auriculares, como cuando grabas normalmente.
2. Si tienes Ardour abierto, guarda lo que estés haciendo y ciérralo.
3. Abre una terminal, escribe esto y pulsa **Enter**:

```bash
learning setup
```

En este equipo el comando ya está instalado. No tienes que instalar nada más para empezar.

## Qué responder

- **Carpeta del recording kit:** pulsa Enter si aparece una ruta.
- **Tu afinación guardada:** pulsa Enter para usarla. Escribe `cambiar` si necesitas corregirla.
- **Ejercicios con trastes:** responde `no` para empezar con la prueba sencilla.
- **Conector y perilla de Scarlett:** pulsa Enter si no sabes describirlos.
- **Ardour cerrado:** escribe `si` cuando lo hayas cerrado.

Espera mientras se prepara la sesión. Abre el archivo **Calibration.ardour** que te indique y sigue **GUIA.txt**. Solo tienes que grabar en `Bajo_Quinto` y tocar lo que diga la guía.

La afinación predeterminada se guarda en tu configuración privada, fuera del repositorio. Se usa al preparar una calibración nueva; una calibración existente conserva sus datos originales.

## Grabar sin contar segundos

Cierra Ardour y ejecuta:

```bash
learning open
```

Este comando abre **tu sesión actual**, sin elegir otra llamada Calibration en la lista de recientes.

1. Ponte auriculares y pulsa reproducir. Tras cinco segundos de silencio, debes oír una voz.
2. Vuelve al principio y activa la grabación solo en **Bajo_Quinto**.
3. Empieza a grabar. La voz te dirá qué par tocar, contará «uno, dos, tres, cuatro» y después tocarás con los tonos.
4. Cuando diga **«Terminamos»**, detén y guarda.

No necesitas mirar el reloj. **Guide** contiene la voz y **Click 1** los tonos. No grabes en esas pistas. La pista `Exercise_Reference` contiene notas de ejemplo; puedes silenciarla si te distrae. Desactiva el metrónomo interno de Ardour.

Si no oyes la voz o no entra el instrumento, no empieces la toma: falta comprobar las conexiones activas. El programa verifica que las conexiones guardadas coincidan con el kit, pero eso no confirma sonido real.

Las sesiones anteriores sin pista `Guide` conservan su guía original. La nueva guía tiene otro rango de grabación: usa siempre el final que indica su propio `GUIA.txt`.

## Cuando termines de tocar

Guarda la sesión en Ardour. El programa todavía necesita que guardes la grabación del instrumento como un archivo WAV. A ese paso Ardour lo llama **exportar**; aún no lo hacemos automáticamente.

Sigue [Guardar l/home/eposadas/.local/share/bajoquinto-learning/calibration-guided/session/Calibration.ardoura grabación para revisarla](CALIBRACION.md). Después vuelve a ejecutar `learning setup` para revisar ese archivo.

Si aparece «necesita revisión», **no significa que hayas tocado mal**. Significa que todavía falta comprobar la grabación y la afinación.

Los detalles de instalación en otros equipos, opciones, mediciones y recuperación están en [la documentación técnica](docs/setup-details.md). No necesitas leerla para empezar.

Después de analizar tu WAV, ejecuta `learning review`. Abre el archivo
`ESCUCHAR.html` indicado: podrás escuchar cada par por separado, sin buscar
segundos en Ardour. Comprueba si hay tres golpes en cada uno y comunica cualquier
diferencia. Conservamos el audio original; esta revisión sigue siendo local.
