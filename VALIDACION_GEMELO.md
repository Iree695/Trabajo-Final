# Protocolo de validación y demostración

La suite verifica la captura simulada, el análisis, la recomendación y el histórico. Las filas físicas se reservan para observaciones del Yamaha PSR-E343. Apunta fecha, revisión Git, máquina, puerto MIDI y nombre del archivo para poder repetir cada comprobación.

## Pruebas de entrega

| Prueba | Pasos y criterio de aceptación | Estado |
| --- | --- | --- |
| F1 · Entrada real y exportación | Enciende el PSR-E343 en modo piano, con transposición cero y sin acompañamiento. Conecta **USB TO HOST** y pulsa **Conectar piano** en la web. Toca la primera y última tecla, un acorde y dos pulsaciones de distinta intensidad. Apunta los extremos MIDI observados en **Estado del teclado**. Graba, verifica la reproducción automática, guarda un archivo como `F1_PSR-E343.mid` y vuelve a abrirlo. | Modelo identificado por fotografía y por ficha de Yamaha. Grabación, exportación y reapertura comprobadas en la web con el teclado virtual. Falta registrar el recorrido con el PSR-E343. |
| F2 · Desconexión | En **Gemelo**, inicia una toma, deja una tecla pulsada y retira el USB. Comprueba que se apagan las teclas, aparece el aviso y el resumen muestra **Interrumpida**. Reconecta y graba de nuevo. En modo ejercicio comprueba también que una toma interrumpida queda fuera de las comparaciones. | Limpieza, interrupción y reconexión comprobadas con MIDI simulado. Retirada del USB físico pendiente. |
| F3 · Diagnóstico real | Graba y anota tomas del ejercicio de abajo. Ejecuta la métrica con una partición independiente. Enseña una recomendación, repite en las mismas condiciones y muestra el cambio por compás. | Diagnóstico y comparación verificados con entradas sintéticas. Tomas físicas anotadas pendientes. |
| F4 · Segunda máquina | Copia o clona el repositorio en otro Windows con Python 3.12. Sigue el README en un entorno nuevo. Guarda la salida de la suite y comprueba la demo con audio. Si el Yamaha está disponible, repite F1. | Sin ejecutar en otra máquina. |

## Ejercicio de dos compases

Carga [Ejercicio_de_validacion.mid](tests/fixtures/Ejercicio_de_validacion.mid) desde **Cargar referencia MIDI** en la web. Elige los compases 1 y 2 a **100 BPM**, un pulso por nota. Puedes pulsar **Escuchar fragmento** antes de grabar.

| Compás | Pulso 1 | Pulso 2 | Pulso 3 | Pulso 4 |
| --- | --- | --- | --- | --- |
| 1 | Do4 (60) | Re4 (62) | Mi4 (64) | Fa4 (65) |
| 2 | Sol4 (67) | Fa4 (65) | Re4 (62) | Do4 (60) |

Para la demostración, omite **Mi4 en compás 1, pulso 3**. Deja pasar ese pulso para mantener el ritmo. El resultado debería recomendar practicar el primer compás. Usa **Repetir con metrónomo** para conservar los dos compases y el tempo, vuelve a tocar el fragmento completo y comprueba si la incidencia figura como corregida. Si cambias el tramo para practicar únicamente el compás recomendado, la próxima toma pertenece a otro grupo de comparación.

## Calibración y validación del modelo

1. Graba tomas de calibración y de validación con nombres distintos. Usa el mismo ejercicio y registra la configuración. Incluye al menos una toma correcta, una con una omisión conocida y una que toque otro fragmento para comprobar el rechazo. Separa las tomas antes de ajustar parámetros.
2. Anota los errores observados por tipo, compás y nota MIDI antes de consultar los resultados de PracticeMate. Puedes apoyarte en una grabación independiente o anotar las omisiones y notas añadidas planificadas. Para anotar adelantos, retrasos o BPM, usa una referencia temporal externa. Omite ese dato si no tienes cómo medirlo.
3. Compara, por ejemplo, 100, 150 y 175 ms en calibración cuando existan anotaciones temporales. Fija el valor antes de ejecutar la partición de validación. Anota el valor y qué resultado motivó la decisión. PracticeMate muestra avisos de ritmo cuando la desviación supera 175 ms. Declara el umbral que uses en el evaluador junto al resultado.
4. Conserva los MIDI, el manifiesto y el JSON resultante junto a la revisión del código. Una tanda breve da evidencia técnica inicial. La hipótesis de mejora tras cinco sesiones necesita un seguimiento separado.

Crea un manifiesto en tu carpeta de evidencias. Los nombres de archivo y las etiquetas de este ejemplo se sustituyen por los que resulten de la prueba física.

```json
{
  "reference": "../tests/fixtures/Ejercicio_de_validacion.mid",
  "first_measure": 1,
  "last_measure": 2,
  "tempo_bpm": 100,
  "takes": [
    {
      "file": "calibracion_01.mid",
      "split": "calibration",
      "reliable": true,
      "issues": [{"kind": "missing", "measure": 1, "pitch": 64}]
    },
    {
      "file": "validacion_01.mid",
      "split": "validation",
      "reliable": true,
      "issues": [],
      "tempo_by_measure": {"1": 100, "2": 100}
    }
  ]
}
```

Los tipos de incidencia son `missing`, `extra`, `early` y `late`. Usa `"reliable": false` y `"issues": []` para una toma en la que se toca otro fragmento. Las rutas son relativas al manifiesto. Ajusta la ruta de la referencia si guardas las evidencias en otra carpeta.

```powershell
.\.venv\Scripts\python.exe -m piano_twin.validation .\evidencias\anotaciones.json --split calibration --tolerance-ms 100
.\.venv\Scripts\python.exe -m piano_twin.validation .\evidencias\anotaciones.json --split validation --tolerance-ms 100
```

**Métrica principal.** Se cuenta como acierto una detección que coincide con la anotación en tipo, compás y altura MIDI. El evaluador calcula precisión, exhaustividad y F1. Una toma correcta sin detecciones contribuye a controlar falsas alarmas y una toma fiable rechazada suma las incidencias anotadas como falsos negativos. La coincidencia a nivel de pulso se comprueba aparte. Se informa también del número de tomas cuya fiabilidad coincide con la etiqueta y, si se aportan BPM independientes, del error absoluto medio y el número de compases evaluados.

**Resultado disponible.** Las pruebas sintéticas comprobaron la detección exacta del Mi4 omitido, su corrección en otro intento, la estimación de 100 y 125 BPM por compás, el rechazo de un pasaje ajeno, el descarte de una interrupción y el vínculo del histórico con la toma capturada. La suite automatizada verifica ese comportamiento. Los valores medidos con el instrumento físico se añaden aquí tras F3.

## Exposición · 15 minutos

| Tiempo | Qué mostrar |
| --- | --- |
| 0–2 min | Problema del estudiante entre clases, objetivo y diagrama de operación. |
| 2–5 min | Yamaha, conexión USB/MIDI, marcas temporales, maqueta de 61 teclas y almacenamiento. |
| 5–10 min | Desde el Yamaha, tocar y grabar la primera toma con un error conocido. Escucharla, leer el resultado, preparar otra toma y comparar. |
| 10–12 min | Retirar y restablecer la conexión. Mostrar qué ocurre con la toma interrumpida. |
| 12–15 min | Métrica obtenida, despliegue, alcance, limitaciones y trabajo posterior. |

Para las preguntas, prepara cómo se interpreta MIDI Note On con velocidad cero, por qué se agrupan ataques próximos, cuándo se acepta una comparación y qué evidencia se midió de forma física. Conserva una toma guardada como respaldo para mostrar la reproducción.
