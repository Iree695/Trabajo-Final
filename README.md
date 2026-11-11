# PracticeMate · Gemelo digital de piano

Primera etapa del proyecto. La aplicación muestra un teclado de 88 teclas, de La0 a Do8, que se ilumina al recibir notas MIDI. La velocidad MIDI modula la intensidad del resaltado. El modo demo anima notas y acordes sin necesidad de conectar un instrumento. La interfaz y la demo son visuales.

## Ejecutar en Windows

Abre PowerShell y entra en la carpeta del proyecto:

```powershell
Set-Location -LiteralPath 'C:\00 UNIVERSIDAD - GISI\CURSOS\004\Trabajo Final'
```

El entorno `.venv` de esta carpeta ya está preparado. Para iniciar la aplicación:

```powershell
.\.venv\Scripts\python.exe -m piano_twin
```

En una copia nueva del proyecto, crea el entorno e instala las dependencias una vez. Usa Python 3.12 de 64 bits, la versión con la que se probó esta etapa.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m piano_twin
```

## Probar la demo y el Yamaha

1. Pulsa **Iniciar demo**. Comprueba que se iluminan teclas individuales y acordes, que las teclas vuelven a su color al soltarse y que cambia la última nota. Pulsa **Detener demo** para volver al estado de espera.
2. Si tu modelo dispone de **USB TO HOST**, conecta ese puerto al ordenador con un cable USB de datos y enciende el instrumento. Pulsa **Actualizar**, selecciona la entrada correspondiente al Yamaha y pulsa **Conectar**. [Guía de conexión de Yamaha](https://manual.yamaha.com/mi/common/computer/en/computer_en_rm_y0_04.htm)
3. Toca el Do central, luego una tecla negra y finalmente un acorde. Comprueba que las teclas correctas se iluminan juntas y se apagan al soltar cada una. Prueba una pulsación suave y otra fuerte para comprobar si tu modelo transmite distintas velocidades. El pedal puede prolongar el sonido del instrumento mientras la interfaz refleja qué teclas siguen físicamente pulsadas.
4. Pulsa **Desconectar** antes de cerrar la sesión. Puedes volver a seleccionar el dispositivo o iniciar la demo.

Si el puerto no aparece, revisa el cable y prueba una conexión USB directa. Consulta el manual del modelo para saber qué controlador necesita y cómo activar su salida MIDI. Si el puerto aparece pero no se abre, cierra otras aplicaciones que lo estén usando y vuelve a pulsar **Conectar**. Este comando lista los puertos que ve el mismo backend de la aplicación:

```powershell
.\.venv\Scripts\python.exe -c "from piano_twin.midi import MidiInput; print(MidiInput().names())"
```

## Plan de cuatro semanas

| Semana | Entrega | Comprobación |
| --- | --- | --- |
| 1 | Gemelo PySide6, selección de puerto, entrada MIDI en directo y demo visual | Comparar las teclas virtuales con notas y acordes del Yamaha |
| 2 | Grabar sesiones en archivos `.mid` y reproducirlas en el teclado virtual | Guardar y reabrir una interpretación corta conservando el orden, las duraciones y los acordes |
| 3 | PracticeMate con una pieza de referencia en MIDI y comparación de notas y ritmo | Tocar un fragmento corto introduciendo una nota errónea, una omitida y un retraso para comprobar su detección |
| 4 | Mostrar errores por compás, sugerir fragmentos o tempo de práctica y guardar el historial | Repetir una pieza después del feedback y comparar dos sesiones |

Para la semana 2, conecta el grabador a `PianoSession.event_received` en `piano_twin/session.py`. Tanto la demo como el puerto USB entregan un `MidiEvent` con mensaje inmutable y marca monotónica en nanosegundos. Calcula los intervalos a partir de esa marca y conviértelos a ticks al guardar el MIDI. Al detener la grabación, cierra las notas que sigan activas. Para la reproducción, programa los eventos del archivo como una tercera fuente de la sesión, siguiendo el patrón de `piano_twin/demo.py`. Para la semana 3, usa los mensajes de la sesión y la referencia para comparar las ejecuciones fuera del widget del teclado.
