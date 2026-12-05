# PracticeMate y gemelo digital de piano

La aplicación representa el **Yamaha PSR-E343**, con 61 teclas, conectado por USB/MIDI. La velocidad MIDI modula la intensidad del resaltado. Puedes grabar una interpretación, guardarla como archivo MIDI y reproducirla con sonido en el ordenador. Un selector permite ver un teclado completo de 88 teclas. La demo permite probar el modo libre sin instrumento.

En **PracticeMate** puedes practicar un fragmento, comparar la interpretación con una referencia MIDI y consultar qué corregir en el siguiente intento. Las dos partes se pueden abrir desde la misma aplicación web.

Las memorias, los diagramas y las evidencias de las pruebas se adjuntan a la entrega académica de cada asignatura.

## Carpetas del proyecto

| Carpeta | Contenido |
| --- | --- |
| [`piano_twin/`](piano_twin/) | Gemelo y recursos MIDI compartidos. Ventana principal, captura, maqueta Yamaha, demo, grabación y reproducción. El botón **PracticeMate** abre la otra ventana y le da acceso a la misma sesión MIDI. |
| [`practice_mate/`](practice_mate/) | Ventana con **Preparar ejercicio**, **Grabando ejercicio** y **Resultados**. Contiene el análisis, el historial, las recomendaciones y el metrónomo. |
| [`practice_web/`](practice_web/) | Versión para navegador del Gemelo y PracticeMate. Reutiliza el análisis de Python y recibe el MIDI del ordenador que abre la web. |
| [`referencias_midi/`](referencias_midi/) | Biblioteca de ejercicios MIDI que se pueden cargar desde ambas ventanas. |

## Arrancar la web en Windows

Instala Python 3.12 de 64 bits y comprueba con `python --version` que PowerShell ejecuta esa versión. Abre PowerShell en la carpeta del repositorio, donde se encuentra `requirements.txt`. En una copia nueva, prepara el entorno una sola vez.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Inicia el servidor desde esa misma carpeta.

```powershell
.\.venv\Scripts\python.exe -m practice_web.server
```

Deja la terminal abierta y entra en [http://localhost:8766/](http://localhost:8766/) en Chrome. Desde ahí puedes abrir **Gemelo** y **PracticeMate**.

- Para probar con el Yamaha, conéctalo por USB al ordenador, pulsa **Conectar piano** y concede el permiso MIDI en el navegador.
- Para probar sin instrumento, pulsa **Usar teclado virtual**. En **PracticeMate**, elige un ejercicio, pulsa **Empezar intento** y termina la grabación para ver el resultado.

Pulsa **Ctrl+C** en la terminal para detener el servidor. Puedes comprobar que la API responde en [localhost:8766/api/health](http://localhost:8766/api/health).

### Usar el Gemelo y PracticeMate en el navegador

- **Gemelo.** Puedes tocar, grabar, reproducir y exportar tomas MIDI. Si usas el teclado del ordenador, las teclas blancas son **A S D F G H J K** y las negras son **W E T Y U**. Pulsa **Z** para bajar una octava o **X** para subirla. Mantén varias letras pulsadas para tocar un acorde. También puedes tocar con el ratón.
- **PracticeMate.** En **Ejercicio** puedes elegir un MIDI de `referencias_midi/` o cargar una referencia propia. Selecciona los compases y el tempo, escucha el fragmento y graba el intento. **Nueva sesión de práctica** inicia un historial separado en el mismo navegador.
- **Metrónomo.** Antes de grabar suena un compás de entrada. Marca **Al escuchar y durante la toma** para oír el metrónomo al reproducir la referencia y al grabar. Sigue el compás del MIDI, acentúa el primer pulso y usa el tempo objetivo.
- **Resultados.** Puedes tocar una parte de la referencia. Si el sistema reconoce una pista MIDI o una secuencia suficientemente larga de la obra, muestra **Parte reconocida** y evalúa las notas y el ritmo de esa interpretación. Para medir el progreso se comparan tomas con el mismo fragmento, tempo y conjunto de notas de referencia evaluadas.

## Arrancar la web con Docker Compose

Con Docker Desktop abierto y el motor de contenedores Linux activo, ejecuta desde la raíz del repositorio:

```powershell
docker compose up --build --wait
```

Abre [PracticeMate y el Gemelo en localhost](http://localhost:8768/). El puerto `8768` se publica solo en el propio ordenador y permite usar el contenedor mientras el servidor de Python ocupa el `8766`. La [API de estado](http://localhost:8768/api/health) confirma que el servicio responde.

El navegador recibe las notas del Yamaha conectado al ordenador por USB. Pulsa **Conectar piano** y concede el permiso MIDI. La detección automática de desconexión dentro de este modo depende de los avisos MIDI del navegador. La ejecución local de Python permite cotejar además la lista de dispositivos MIDI del ordenador.

El volumen `history` conserva los intentos guardados por el contenedor entre arranques. Para parar el servicio y conservar ese historial, ejecuta `docker compose down`. La primera construcción descarga las dependencias de Python.

## Arrancar la aplicación de escritorio en Windows

Utiliza el mismo entorno de Python preparado en la sección anterior.

```powershell
.\.venv\Scripts\python.exe -m piano_twin
```

### Probar la demo y el Yamaha

1. Pulsa **Iniciar demo**. La secuencia se oye por la salida de audio predeterminada del ordenador mientras se iluminan las teclas. Comprueba que se ven teclas blancas y negras, notas individuales y acordes. Pulsa **Detener demo** para volver al estado de espera.
2. Si tu modelo dispone de **USB TO HOST**, conecta ese puerto al ordenador con un cable USB de datos y enciende el instrumento. Pulsa **Actualizar**, selecciona la entrada correspondiente al Yamaha y pulsa **Conectar**. [Guía de conexión de Yamaha](https://manual.yamaha.com/mi/common/computer/en/computer_en_rm_y0_04.htm)
3. Toca el Do central, luego una tecla negra y finalmente un acorde. Comprueba que las teclas correctas se iluminan juntas y se apagan al soltar cada una. Prueba una pulsación suave y otra fuerte para comprobar si tu modelo transmite distintas velocidades. El pedal puede prolongar el sonido del instrumento mientras la interfaz refleja qué teclas siguen físicamente pulsadas.
4. Pulsa **Desconectar** antes de cerrar la sesión. Puedes volver a seleccionar el dispositivo o iniciar la demo.

Si el puerto no aparece, revisa el cable y prueba una conexión USB directa. Consulta el manual del modelo para saber qué controlador necesita y cómo activar su salida MIDI. Si el puerto aparece pero no se abre, cierra otras aplicaciones que lo estén usando y vuelve a pulsar **Conectar**. Este comando lista los puertos que ve el mismo backend de la aplicación:

```powershell
.\.venv\Scripts\python.exe -c "from piano_twin.midi import MidiInput; print(MidiInput().names())"
```

### Grabar y reproducir una sesión

1. Conecta el Yamaha o pulsa **Iniciar demo**. Pulsa **Grabar** y deja que pasen algunas notas. Si usas el Yamaha, toca un acorde, deja una pausa y toca otra nota.
2. Pulsa **Detener grabación**. Cuando la toma contiene notas, se reproduce automáticamente. Usa **Guardar MIDI** para conservar el archivo de la sesión.
3. Pulsa **Reproducir toma** para volver a escuchar la última grabación. Para escuchar un archivo guardado, pulsa **Abrir MIDI** y selecciónalo. El sintetizador **Microsoft GS Wavetable Synth** de Windows genera el sonido y las teclas virtuales siguen la interpretación. Si el sintetizador está ausente, la ventana avisa y mantiene la reproducción visual.
4. Tras la reproducción automática puedes volver a tocar con el Yamaha que estaba conectado al grabar. Si grabaste con la demo, pulsa **Iniciar demo** para volver a usarla.

El grabador usa las marcas monotónicas de los mensajes de entrada y conserva notas, velocidades, canales y controles MIDI recibidos. Si se corta la conexión o se detiene la grabación con teclas pulsadas, la toma se cierra con los eventos de liberación necesarios. Guarda cada toma con un nombre distinto para conservar varias sesiones. La aplicación abre archivos MIDI de tipo 0 y 1 con tiempos definidos en pulsos.

### Usar el modo ejercicio

1. Pulsa **Cargar referencia** y selecciona un MIDI. El [ejercicio de validación](tests/fixtures/Ejercicio_de_validacion.mid) está en `tests/fixtures/`. Pulsa **Configurar ejercicio** y activa el fragmento y el tempo que quieras practicar. **Escuchar fragmento** reproduce la selección al tempo objetivo.
2. Con el Yamaha conectado, pulsa **Grabar**, toca los compases elegidos y pulsa **Detener grabación**. La última toma se reproduce automáticamente y el análisis se muestra en una ventana de resultados.
3. Revisa los errores por compás y pulso, el tempo y la recomendación. **Aplicar recomendación** prepara el fragmento indicado. **Repetir con metrónomo** y **Repetir sin metrónomo** conservan el fragmento y el tempo para comparar los intentos. Pulsa **Grabar** para iniciar la repetición.
4. **Salir del ejercicio** vuelve al modo libre. Las tomas de ejercicio y el historial se guardan en una base SQLite local. En Windows se crea `intentos.sqlite3` en la ruta de datos de PracticeMate dentro de `%LOCALAPPDATA%`.

## Verificación de la entrega

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

El MIDI de validación se conserva en `tests/fixtures/Ejercicio_de_validacion.mid`.

## Mantenimiento y despliegue de la web

Desde la raíz del proyecto, vuelve a generar los archivos de la web si cambian las referencias MIDI o el motor de análisis. Después, recarga la página.

```powershell
.\.venv\Scripts\python.exe -m practice_web.build_engine
```

`practice_web/dist/` contiene la interfaz, el audio del navegador y las copias de las referencias MIDI del selector. En local, el navegador envía las operaciones MIDI a `POST /api/midi` y el servidor Python guarda los historiales en `practice_web/.local-data/history/`.

### Publicación opcional con HTTPS

Para desplegar la web con GitHub Pages, copia el contenido de `practice_web/dist/`, incluido `.nojekyll`, a la raíz de un repositorio público independiente para la web. En **Settings → Pages**, elige **Deploy from a branch** y selecciona la rama publicada y la carpeta **/(root)**. La página de configuración muestra el enlace público al terminar el despliegue. [Crear un sitio de GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site) · [HTTPS en GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/securing-your-github-pages-site-with-https)

En ese modo, un Web Worker carga Pyodide 0.27.7 desde su CDN y ejecuta el motor de análisis en el navegador. `engine.zip` incluye Mido y los módulos de lectura MIDI, análisis e historial del repositorio. El historial se guarda en IndexedDB si el navegador permite el almacenamiento. Los archivos que abras como referencia o toma se leen en la sesión del navegador. Las memorias, las fichas de observación y las tomas personales quedan fuera de `dist/`. [Documentación de Pyodide](https://pyodide.org/en/0.27.7/usage/downloading-and-deploying.html)
