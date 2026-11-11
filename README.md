# PracticeMate · Gemelo digital de piano

El modo libre muestra un teclado de 88 teclas, de La0 a Do8, que se ilumina al recibir notas MIDI. La velocidad MIDI modula la intensidad del resaltado. Puedes grabar una interpretación, guardarla como archivo MIDI y reproducirla en el teclado virtual. La demo permite recorrer ese mismo flujo sin conectar un instrumento. La reproducción es visual.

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
| 2 | Grabación y reproducción visual de sesiones `.mid` en modo libre | Guardar y reabrir una interpretación corta conservando el orden, las duraciones y los acordes |
| 3 | PracticeMate con una pieza de referencia en MIDI y comparación de notas y ritmo | Tocar un fragmento corto introduciendo una nota errónea, una omitida y un retraso para comprobar su detección |
| 4 | Mostrar errores por compás, sugerir fragmentos o tempo de práctica y guardar el historial | Repetir una pieza después del feedback y comparar dos sesiones |

## Grabar y reproducir una sesión

1. Conecta el Yamaha o pulsa **Iniciar demo**. Pulsa **Grabar** y deja que pasen algunas notas. Si usas el Yamaha, toca un acorde, deja una pausa y toca otra nota.
2. Pulsa **Detener grabación**. Usa **Guardar MIDI** y elige dónde conservar el archivo de la sesión.
3. Pulsa **Reproducir toma** para revisar la última grabación. En una sesión posterior, pulsa **Abrir MIDI** para seleccionar el archivo guardado y reproducirlo. Comprueba que se mantienen el orden de las teclas, los acordes, las duraciones y las pausas.
4. Para volver a tocar tras la reproducción, vuelve a conectar la entrada MIDI o inicia la demo.

El grabador usa las marcas monotónicas de los mensajes de entrada y conserva notas, velocidades, canales y controles MIDI recibidos. Si se corta la conexión o se detiene la grabación con teclas pulsadas, la toma se cierra con los eventos de liberación necesarios. Guarda cada toma con un nombre distinto para conservar varias sesiones. La aplicación abre archivos MIDI de tipo 0 y 1 con tiempos definidos en pulsos.

El modo ejercicio de PracticeMate podrá reutilizar estas tomas para compararlas con la referencia. La propuesta fija ±100 ms como tolerancia inicial que se debe calibrar con datos reales y plantea una reducción del 20 % en errores de nota y ritmo tras cinco sesiones como hipótesis a validar.
