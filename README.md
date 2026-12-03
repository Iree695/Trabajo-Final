# Gemelo digital de piano

La aplicación representa el **Yamaha PSR-E343**, con 61 teclas, conectado por USB/MIDI. La velocidad MIDI modula la intensidad del resaltado. Puedes grabar una interpretación, guardarla como archivo MIDI y reproducirla con sonido en el ordenador. Un selector permite ver un teclado completo de 88 teclas. La demo permite probar el modo libre sin instrumento.

La [memoria del gemelo](ENTREGA_GEMELO.md) recoge el alcance, la arquitectura y el estado de las pruebas.

## Carpetas del proyecto

| Carpeta | Contenido |
| --- | --- |
| [`piano_twin/`](piano_twin/) | Gemelo y recursos MIDI compartidos. Ventana principal, captura, maqueta Yamaha, demo, grabación y reproducción. El botón **PracticeMate** abre la otra ventana y le da acceso a la misma sesión MIDI. |
| [`practice_mate/`](practice_mate/) | Ventana con **Preparar ejercicio**, **Grabando ejercicio** y **Resultados**. Contiene el análisis, el historial, las recomendaciones y el metrónomo. |
| [`practice_web/`](practice_web/) | Versión para navegador del Gemelo y PracticeMate. Reutiliza el análisis de Python y recibe el MIDI del ordenador que abre la web. |
| [`referencias_midi/`](referencias_midi/) | Biblioteca de ejercicios MIDI que se pueden cargar desde ambas ventanas. |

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

1. Pulsa **Iniciar demo**. La secuencia se oye por la salida de audio predeterminada del ordenador mientras se iluminan las teclas. Comprueba que se ven teclas blancas y negras, notas individuales y acordes. Pulsa **Detener demo** para volver al estado de espera.
2. Si tu modelo dispone de **USB TO HOST**, conecta ese puerto al ordenador con un cable USB de datos y enciende el instrumento. Pulsa **Actualizar**, selecciona la entrada correspondiente al Yamaha y pulsa **Conectar**. [Guía de conexión de Yamaha](https://manual.yamaha.com/mi/common/computer/en/computer_en_rm_y0_04.htm)
3. Toca el Do central, luego una tecla negra y finalmente un acorde. Comprueba que las teclas correctas se iluminan juntas y se apagan al soltar cada una. Prueba una pulsación suave y otra fuerte para comprobar si tu modelo transmite distintas velocidades. El pedal puede prolongar el sonido del instrumento mientras la interfaz refleja qué teclas siguen físicamente pulsadas.
4. Pulsa **Desconectar** antes de cerrar la sesión. Puedes volver a seleccionar el dispositivo o iniciar la demo.

Si el puerto no aparece, revisa el cable y prueba una conexión USB directa. Consulta el manual del modelo para saber qué controlador necesita y cómo activar su salida MIDI. Si el puerto aparece pero no se abre, cierra otras aplicaciones que lo estén usando y vuelve a pulsar **Conectar**. Este comando lista los puertos que ve el mismo backend de la aplicación:

```powershell
.\.venv\Scripts\python.exe -c "from piano_twin.midi import MidiInput; print(MidiInput().names())"
```

## Grabar y reproducir una sesión

1. Conecta el Yamaha o pulsa **Iniciar demo**. Pulsa **Grabar** y deja que pasen algunas notas. Si usas el Yamaha, toca un acorde, deja una pausa y toca otra nota.
2. Pulsa **Detener grabación**. Cuando la toma contiene notas, se reproduce automáticamente. Usa **Guardar MIDI** para conservar el archivo de la sesión.
3. Pulsa **Reproducir toma** para volver a escuchar la última grabación. Para escuchar un archivo guardado, pulsa **Abrir MIDI** y selecciónalo. El sintetizador **Microsoft GS Wavetable Synth** de Windows genera el sonido y las teclas virtuales siguen la interpretación. Si el sintetizador está ausente, la ventana avisa y mantiene la reproducción visual.
4. Tras la reproducción automática puedes volver a tocar con el Yamaha que estaba conectado al grabar. Si grabaste con la demo, pulsa **Iniciar demo** para volver a usarla.

El grabador usa las marcas monotónicas de los mensajes de entrada y conserva notas, velocidades, canales y controles MIDI recibidos. Si se corta la conexión o se detiene la grabación con teclas pulsadas, la toma se cierra con los eventos de liberación necesarios. Guarda cada toma con un nombre distinto para conservar varias sesiones. La aplicación abre archivos MIDI de tipo 0 y 1 con tiempos definidos en pulsos.

## Usar el modo ejercicio

1. Pulsa **Cargar referencia** y selecciona un MIDI. El [ejercicio de validación](tests/fixtures/Ejercicio_de_validacion.mid) está en `tests/fixtures/`. Pulsa **Configurar ejercicio** y activa el fragmento y el tempo que quieras practicar. **Escuchar fragmento** reproduce la selección al tempo objetivo.
2. Con el Yamaha conectado, pulsa **Grabar**, toca los compases elegidos y pulsa **Detener grabación**. La última toma se reproduce automáticamente y el análisis se muestra en una ventana de resultados.
3. Revisa los errores por compás y pulso, el tempo y la recomendación. **Aplicar recomendación** prepara el fragmento indicado. **Repetir con metrónomo** y **Repetir sin metrónomo** conservan el fragmento y el tempo para comparar los intentos. Pulsa **Grabar** para iniciar la repetición.
4. **Salir del ejercicio** vuelve al modo libre. Las tomas de ejercicio y el historial se guardan en una base SQLite local. En Windows se crea `intentos.sqlite3` en la ruta de datos de PracticeMate dentro de `%LOCALAPPDATA%`.

## Verificación de la entrega

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

El [protocolo de validación](VALIDACION_GEMELO.md) contiene el ejercicio, la prueba del PSR-E343, los comandos para medir el modelo y el guion de la demostración.
