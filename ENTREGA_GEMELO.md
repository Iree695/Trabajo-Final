# Gemelo digital del Yamaha PSR-E343

## 1. Concepto de operación · A1

El estudiante practica entre clases y necesita saber en qué compás se desvía de la referencia y cómo preparar otra toma. PracticeMate representa lo que toca en el Yamaha, le permite escucharlo y, en modo ejercicio, compara la toma con un fragmento MIDI para sugerir qué repetir.

El activo identificado es un **Yamaha PSR-E343**, con **61 teclas**, sensibilidad a la pulsación y puerto USB TO HOST. La maqueta adopta la configuración nominal de piano sin transposición. El modelo se identificó por la serigrafía del instrumento y se contrastó con la ficha del fabricante. El número de serie, el firmware y el comportamiento de esta unidad en el puerto MIDI se registran en la prueba física. [Ficha oficial de Yamaha](https://usa.yamaha.com/musical-instruments/keyboards/products/portable-keyboards/psr-e343/specs.html)

| Prioridad | Actor | Capacidad | Decisión que permite tomar |
| --- | --- | --- | --- |
| CAP-01 · Imprescindible | Estudiante | Ver y registrar la interpretación recibida por MIDI. | Comprobar que la toma corresponde a lo tocado. |
| CAP-02 · Imprescindible | Estudiante | Escuchar una toma capturada o guardada. | Revisar la interpretación y conservar evidencia. |
| CAP-03 · Imprescindible | Estudiante | Comparar el fragmento y localizar incidencias. | Decidir qué compás y qué pulso requieren atención. |
| CAP-04 · Imprescindible | Estudiante | Recibir una recomendación y preparar la repetición. | Elegir fragmento, tempo y uso del metrónomo para el siguiente intento. |
| CAP-05 · Deseable | Estudiante | Revisar cambios frente a otro intento comparable. | Comprobar qué incidencias se corrigieron, persistieron o aparecieron. |
| CAP-06 · Imprescindible | Responsable de la entrega | Reinstalar, ejecutar y recuperar datos locales. | Repetir una prueba e identificar qué versión produjo el resultado. |

### OV-1 · Del instrumento a la siguiente interpretación

```mermaid
flowchart LR
    E[Estudiante] -->|Toca un fragmento| Y[Yamaha PSR-E343]
    Y -->|USB MIDI| G[Gemelo y grabador]
    G -->|Estado y reproducción| E
    G -->|Toma capturada| P[PracticeMate y referencia MIDI]
    P -->|Compás, pulso, tempo y recomendación| E
    E -->|Aplica el consejo y vuelve a tocar| Y
```

El objetivo de madurez es el nivel **2 (analítico)** de la guía, con indicadores e histórico de intentos. El modo libre representa el estado MIDI y se encuadra como sombra digital. En el modo ejercicio, el sistema presenta una recomendación y el estudiante la aplica en su siguiente interpretación. La demostración física de ese retorno sigue pendiente. El sonido se genera en el ordenador. El alcance se limita a la información musical que se deriva de los eventos MIDI. [Guía de la asignatura](Fuentes%20y%20bit%C3%A1cora/PDF/Guia_construccion_gemelo_digital.pdf)

## 2. Requisitos y matriz de verificación · A2 y A8

**I** indica un requisito imprescindible y **D** uno deseable. Una prueba sintética comprueba el software con entradas controladas. La columna de evidencia señala dónde falta comprobar el instrumento o el entorno real.

| ID | Capacidad | Prioridad | Requisito verificable | Componente | Método, lugar y resultado |
| --- | --- | --- | --- | --- | --- |
| REQ-01 | CAP-01 | I | Abrir el puerto Yamaha y recibir una pulsación sin introducir los datos a mano. | `midi.py`, `session.py` | Puerto simulado verificado. Yamaha físico pendiente · F1. |
| REQ-02 | CAP-01 | I | Cada tecla de la maqueta corresponde a un número MIDI del 36 al 96. | `assets/psr_e343.json`, `keyboard.py` | Geometría y extremos virtuales verificados. Extremos físicos pendientes · F1. |
| REQ-03 | CAP-01 | I | Mostrar dos notas simultáneas y apagarlas de forma independiente. | `PianoState`, `keyboard.py` | Demo y entrada simulada verificados. Comprobar acorde real · F1. |
| REQ-04 | CAP-01 | D | Dos velocidades MIDI distintas se distinguen en el estado y en la interfaz. | `midi.py`, `keyboard.py` | Entrada simulada verificada. Comprobar dos pulsaciones reales · F1. |
| REQ-05 | CAP-01 | I | Conservar orden y tiempos relativos al exportar una toma a MIDI. | `recording.py` | Prueba de grabación y reapertura verificada con demo. Archivo de prueba física pendiente · F1. |
| REQ-06 | CAP-01 | I | Ante pérdida de puerto, limpiar teclas e identificar la toma como interrumpida. | `session.py`, `window.py` | Limpieza y descarte de histórico verificados en simulación. Retirada real pendiente · F2. |
| REQ-07 | CAP-02 | I | Reproducir una toma con notas al pulsar **Detener grabación**. | `playback.py`, `window.py` | Flujo automático verificado. Se midió señal en la salida de audio de Windows. |
| REQ-08 | CAP-02 | I | Reabrir un MIDI de tipo 0 o 1 y enviarlo al sintetizador local. | `playback.py`, `window.py` | Archivo existente reabierto y señal medida en Windows. El origen del archivo no se usó como prueba física. |
| REQ-09 | CAP-02 | I | Al detener una reproducción, cerrar la salida y devolver el estado del teclado. | `session.py`, `playback.py` | Verificado tanto con sintetizador como con salida simulada ausente. |
| REQ-10 | CAP-03 | I | Una referencia ilegible o sin notas se rechaza con aviso. | `midi_notes.py`, `window.py` | Comprobaciones de carga y parsing implementadas. Cinco referencias de trabajo legibles. |
| REQ-11 | CAP-03 | I | Elegir un rango de compases con notas y un tempo objetivo entre 1 y 600 BPM. | `practice_mate/exercise.py`, `practice_mate/window.py` | Configuración de dos compases a 100 BPM verificada en Qt. |
| REQ-12 | CAP-03 | D | Escuchar solo el fragmento seleccionado al tempo objetivo. | `midi_notes.py`, `playback.py` | Segundo compás a 120 BPM verificado con notas a 0, 0,5, 1 y 1,5 s. |
| REQ-13 | CAP-03 | I | El análisis recibe la toma cerrada y devuelve compás, pulso, nota y tipo de incidencia. | `practice_mate/exercise.py`, `practice_mate/analysis.py` | Entrada simulada detectó la omisión de Mi4 en compás 1, pulso 3. |
| REQ-14 | CAP-03 | I | Estimar tempo cuando hay al menos dos intervalos emparejados en un compás. | `practice_mate/analysis.py` | Tomas sintéticas a 100 y 125 BPM estimadas en los compases correspondientes. |
| REQ-15 | CAP-03 | I | Rechazar una toma vacía, interrumpida o sin coincidencia suficiente. | `practice_mate/exercise.py`, `practice_mate/practice.py` | Interrupción y pasaje ajeno verificados en pruebas automatizadas. |
| REQ-16 | CAP-04 | I | Mostrar un fragmento y una acción concreta ante una incidencia detectable. | `practice_mate/practice.py`, `practice_mate/exercise.py` | Omisión sintética de Mi4 generó consejo asociado al compás 1. |
| REQ-17 | CAP-04 | D | Preparar una repetición con o sin metrónomo y detener el clic al cerrar la toma. | `piano_twin/window.py`, `practice_mate/metronome.py` | Controles y ciclo de grabación disponibles. Demostración con estudiante y Yamaha pendiente · F3. |
| REQ-18 | CAP-05 | I | Registrar antes del análisis la toma MIDI y sus estados de calidad y coherencia. | `PracticeTrainer.archive_capture` | Se comprobaron la captura en SQLite y su enlace con un intento válido. |
| REQ-19 | CAP-05 | D | Comparar solo intentos de la misma referencia, fragmento, tempo y tolerancia. | `practice_mate/practice.py` | Dos intentos comparables dieron una incidencia corregida. A otro tempo no se utilizó el anterior. |
| REQ-20 | CAP-06 | I | Instalar dependencias y ejecutar el proyecto con los comandos del README. | `requirements.txt`, `README.md` | Arranque y pruebas verificados en Windows. Segunda máquina pendiente · F4. |
| REQ-21 | CAP-06 | I | Contrastar el diagnóstico con tomas reales anotadas y reportar precisión, exhaustividad y F1. | `validation.py` | Herramienta verificada con una toma sintética. Conjunto real pendiente · F3. |

## 3. Arquitectura y decisiones · A3

```mermaid
flowchart LR
    subgraph F[Activo y conexión]
        Y[Yamaha USB TO HOST] --> C[Mido y RtMidi]
        S[Demo local] --> Q
    end
    subgraph D[Aplicación y datos en Windows]
        C --> Q[Cola Qt y sesión MIDI]
        Q --> V[Estado y maqueta]
        Q --> R[Grabador]
        R --> T[MIDI en memoria]
        T --> H[(SQLite: toma y estados)]
        T --> M[Exportar MIDI]
        T --> B[Reproducción]
        B --> V
        B --> W[Sintetizador local]
    end
    subgraph A[Servicio de diagnóstico]
        H --> L[Análisis de notas y tempo]
        X[Referencia y parámetros] --> L
        L --> I[Histórico comparable]
        I --> U[Resultado y recomendación]
        U --> N[Preparar siguiente intento]
    end
```

La entrada USB usa un único conector en `MidiInput`. RtMidi recibe el evento y la sesión lo entrega al hilo de Qt por una señal encolada. La reproducción del archivo sigue su mapa de tempo y mantiene su estado visual separado del teclado físico cuando la conexión se conserva durante la reproducción automática. El análisis se ejecuta en una tarea de fondo. Cuando una toma de ejercicio se cierra, la tarea escribe la entrada en SQLite antes de calcular los resultados.

La aplicación ejecuta captura, almacenamiento y análisis localmente para reducir dependencias durante la prueba en directo. Se eligió **MIDI** porque ofrece datos simbólicos de notas y tiempos sin depender de la acústica de la habitación. Se eligió **SQLite** porque una aplicación de un solo usuario puede guardar las tomas y el histórico sin administrar un servidor. Se eligió **Qt** por su soporte para dibujar el teclado, temporizar la reproducción y trabajar con audio. Se consideraron análisis por micrófono, transmisión a servicios remotos y un modelo 3D. Estos ampliarían el alcance sin aportar datos necesarios para el diagnóstico actual.

## 4. Interfaces, señales y calidad · A4

La interfaz física es **USB TO HOST con datos MIDI**. Los datos son asíncronos, por evento. Los canales de la biblioteca se numeran de 0 a 15 y corresponden a los canales MIDI 1–16. La referencia MIDI de Yamaha documenta los mensajes admitidos. [Referencia MIDI oficial](https://uk.yamaha.com/files/download/other_assets/4/329464/psre343_en_mr_a0.pdf)

| Identificador | Valor y unidad | Rango o ejemplo | Momento y origen |
| --- | --- | --- | --- |
| `yamaha.psr_e343.tecla.{n}` | Estado de pulsación | Activa o liberada. Rango nominal físico 36–96. | Cada Note On u Off. Velocidad 0 en Note On libera la tecla. |
| `yamaha.psr_e343.tecla.{n}.velocidad` | Velocidad MIDI, sin unidad física | 1–127 para pulsación. Ejemplo 72. | En el evento Note On. |
| `yamaha.psr_e343.entrada.canal` | Canal MIDI interno | 0–15. | Por mensaje. |
| `yamaha.psr_e343.pedal.sustain` | Control CC64 en valor MIDI | 0–127. Desde 64 se considera activado. | Al recibir CC64. Su presencia depende del pedal y la configuración. |
| `yamaha.psr_e343.entrada.instante` | Marca local monotónica en ns | Ejemplo: intervalo de 600 000 000 ns entre pulsaciones. | Al recibir el evento. El MIDI conserva desplazamientos relativos. |
| `practicemate.toma` | Bytes de MIDI tipo 0 y metadatos | Fuente, calidad, coherencia y fecha UTC al archivar. | Al cerrar la grabación de ejercicio. |
| `practicemate.resultado.tempo` | Negras por minuto | Configuración 1–600 BPM. Valor estimado por compás si hay evidencia. | Después de analizar una toma aceptada. |

**V/Q/K.** En el registro de toma, V son los bytes MIDI o un valor vacío si faltan eventos. Q indica cierre normal o interrupción de la adquisición. K distingue ausencia de eventos, eventos sin pulsaciones y presencia de notas. El análisis aporta aparte la fiabilidad musical según el emparejamiento del fragmento. El reloj monotónico ordena los eventos de una única máquina. UTC identifica el instante de archivo. Esta versión carece de sincronización de relojes entre equipos y de detección individual de paquetes perdidos. Al perder el puerto se detiene la captura, se limpian las notas activas y se evita comparar la toma interrumpida.

El histórico se consulta a través de la aplicación y SQLite está en la carpeta local del usuario. La aplicación usa los permisos de archivos de Windows. El flujo de trabajo actual es local y no expone un servicio de red.

## 5. Maqueta del activo · A5

La [estructura de la maqueta](piano_twin/assets/psr_e343.json) identifica el instrumento, la configuración nominal y el rango de la vista del PSR-E343. Las 61 posiciones cromáticas recorren MIDI 36–96 en orden, con **36 blancas y 25 negras**. La posición se identifica con el número MIDI y se asocia a `yamaha.psr_e343.tecla.{n}`. Por ejemplo, la nota 60 es el Do central en la numeración de la aplicación. La vista dibuja la pulsación, la liberación y la intensidad recibidas. Un selector permite ver 88 teclas para reproducir archivos que usan notas fuera del rango del Yamaha.

Quedan por registrar el número de serie, la versión de firmware si está disponible y los extremos MIDI observados con una voz de piano y transposición a cero. El modelo es una maqueta funcional en dos dimensiones con estructura JSON.

## 6. Ficha del modelo de diagnóstico · A6

| Campo | Definición |
| --- | --- |
| Servicio asociado | CAP-03 y CAP-04. Detectar qué falla y orientar la siguiente repetición. |
| Entradas | Referencia y toma MIDI tipo 0 o 1, primer y último compás, tempo objetivo constante y tolerancia temporal. |
| Alineación | Agrupa ataques próximos en la toma en una ventana de 35 ms y empareja alturas en orden con programación dinámica. El desplazamiento inicial se estima con hasta los tres primeros emparejamientos. |
| Salidas | Notas omitidas o añadidas, ataques adelantados o retrasados, posición por compás y pulso, ritmo estimado por compás y recomendación. |
| Valores iniciales | Tolerancia de ±100 ms. Se exige emparejar al menos el 70 % respecto al mayor número de notas de referencia o toma, con coincidencias a ambos lados del punto medio del pasaje. La recomendación de metrónomo se activa para desviación de tempo de al menos el 8 %. |
| Historial comparable | Misma firma de referencia, fragmento, tempo y tolerancia. El uso del metrónomo se indica junto a cada intento. |
| Límites del modelo | Los pasajes sin suficientes emparejamientos, con tiempo libre o demasiado extensos pueden ser rechazados. La duración y la velocidad se extraen o conservan como datos. El resultado de esta versión evalúa ataques, alturas y tempo. |
| Evidencia de software | En una toma sintética de ocho notas esperadas, la omisión de Mi4 se localizó en compás 1, pulso 3. En la repetición completa se registró la corrección. Otro caso verificó 100 y 125 BPM por compás. |
| Calibración y validación real | Pendientes de tomas físicas con anotaciones independientes. El [protocolo](VALIDACION_GEMELO.md) declara la métrica, las particiones y los comandos. La mejora del 20 % tras cinco sesiones se mantiene como hipótesis de la propuesta. |

## 7. Despliegue, mantenimiento y entrega · A7–A9

El [README](README.md) documenta el arranque en Windows con Python 3.12 y las versiones de bibliotecas comprobadas. El ordenador necesita un puerto USB de datos para el Yamaha y un dispositivo de audio de Windows para la escucha. Se incluye una prueba automatizada sin instrumento. Está pendiente repetir la instalación y el recorrido funcional en un segundo ordenador. El despliegue actual es el de una aplicación de escritorio con USB y audio nativos.

| Tarea | Responsable | Cuándo | Procedimiento |
| --- | --- | --- | --- |
| Respaldo | Estudiante | Después de una sesión que quieras conservar | Guarda las tomas con nombres distintos. Para copiar `intentos.sqlite3`, cierra la aplicación y guarda el archivo junto a las tomas. |
| Restauración | Responsable del repositorio | Tras reinstalar o cambiar de equipo | Con la aplicación cerrada, restaura la copia en la carpeta local e inicia el gemelo. Conserva una copia del histórico anterior si existe. |
| Incidencia de conexión | Estudiante | Si la aplicación pierde la entrada | Registra el puerto y la situación. Reconecta el Yamaha, pulsa **Actualizar** y graba una nueva toma. |
| Revalidación | Responsable del modelo | Al cambiar referencia, lector MIDI, umbral o reglas de diagnóstico | Ejecuta la suite y después la misma partición de validación. Registra versión y resultados. |

El [protocolo de verificación](VALIDACION_GEMELO.md) incluye las pruebas físicas, el despliegue en otro equipo y un guion de exposición de 15 minutos. La [bitácora](Fuentes%20y%20bit%C3%A1cora/Bit%C3%A1cora%20del%20proyecto.md) conserva decisiones e iteraciones. Las [fuentes](Fuentes%20y%20bit%C3%A1cora/Fuentes%20de%20PracticeMate.md) reúnen la propuesta, la rúbrica y los documentos técnicos.
