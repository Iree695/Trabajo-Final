# Bitácora del proyecto

**PracticeMate es un proyecto conjunto de Gemelos Digitales y Sistemas Interactivos Inteligentes.** El gemelo representa el Yamaha y registra la interpretación por MIDI. La misma toma alimenta el análisis de PracticeMate, que muestra la evolución entre intentos y ayuda al estudiante a decidir qué repetir. Las referencias se conservan en [Fuentes de PracticeMate](Fuentes%20de%20PracticeMate.md).

## 21 de noviembre de 2026

### Estado comprobado

- El modo libre incluye un teclado virtual de 88 teclas, selección de entrada USB/MIDI, demo, grabación y reproducción visual de archivos MIDI. En una prueba en memoria del 21 de noviembre, ocho eventos de la demo pasaron por grabación, reapertura y reproducción. El teclado terminó sin notas activas. [Código y estado del prototipo](Fuentes%20de%20PracticeMate.md#evidencia-del-repositorio)
- La enumeración local devolvió cero entradas MIDI durante la revisión. La prueba con el Yamaha está prevista para la tarde del 21 de noviembre. Su modelo y los resultados quedan por registrar. [Prueba del instrumento en el README](../README.md#probar-la-demo-y-el-yamaha)
- En la revisión `019f94f`, **Abrir MIDI** abre el archivo y arranca su reproducción. El modo ejercicio aún requiere cargar una referencia por separado, comparar tomas y guardar resultados. [Acciones de la ventana](../piano_twin/window.py)

### Diseño propuesto para PracticeMate

1. Cargar un MIDI de referencia y conservarlo separado de la última toma. Mostrar su nombre, comprobar que tiene notas y preservar la selección anterior si se cancela el selector o falla la carga.
2. Empezar con un ejercicio de cuatro compases en 4/4 a tempo fijo. Comparar un intento con la referencia e indicar en qué compás aparecen las omisiones, notas extra, adelantos y retrasos. Usar ±100 ms como tolerancia inicial de la propuesta y contrastarla con tomas reales.
3. Medir el mismo compás de dos maneras y al mismo tempo. En la primera toma, el músico toca el compás aislado. En la segunda, llega desde el compás anterior. Si el mismo error aparece en ambas, sugerir el compás aislado. Si aparece de forma repetida solo al enlazar, sugerir practicar la unión. Si los intentos son inconsistentes, pedir una nueva toma.
4. Volver a medir la transición al tempo inicial después de practicar. Guardar la referencia, los intentos, el tempo, las métricas y la recomendación para poder revisar el resultado y comparar sesiones.

Ejemplo propuesto para la demostración. Si el compás 4 sale bien aislado y el fallo se repite al tocar 3–4, la aplicación explica el patrón y sugiere practicar el final del 3 con el principio del 4. La comprobación final repite 3–4 al tempo inicial. [Precedentes del diagnóstico propuesto](Fuentes%20de%20PracticeMate.md#precedentes-cercanos-a-la-propuesta-diferencial)

### Evidencias para Gemelos Digitales

- Identificar el modelo del Yamaha y verificar que una nota, una tecla negra y un acorde se reflejan al pulsar y liberar. Comparar una pulsación suave y una fuerte si el modelo transmite velocidades distintas. Guardar una toma real, reabrirla y comprobar la desconexión.
- Validar el comparador con tomas anotadas que incluyan errores conocidos. Registrar detecciones correctas, errores omitidos y falsas detecciones. Utilizar tomas distintas para ajustar la tolerancia y comprobarla.
- Documentar la interfaz MIDI, el modelo, la regla de recomendación y la matriz requisito–prueba–resultado. Para medir evolución, comparar la misma transición al mismo tempo. El 20 % de reducción tras cinco sesiones sigue siendo la hipótesis inicial de la propuesta.
- Ensayar una demostración que vaya del Yamaha físico al nuevo intento y probar el arranque en otro equipo con el README. [Propuesta de Gemelos Digitales](PDF/Gemelo_digital_Irene_Valle-2.pdf) · [Guía de la asignatura](PDF/Guia_construccion_gemelo_digital.pdf)

### Evidencias para Sistemas Interactivos Inteligentes

- Irene ya comunicó al profesor el cambio a una interacción basada en la toma MIDI del Yamaha. Si el profesor concreta la modalidad o el alcance del trabajo previo que puede reutilizarse, registrar su respuesta.
- Llevar a revisión los mockups y diagramas iniciales. Conservar la versión final y explicar los cambios con observaciones. Cubrir el recorrido guiado y los casos de error, como desconexión del Yamaha o toma vacía.
- Observar a al menos tres personas ajenas al grupo durante 10–15 minutos por persona. Darles una tarea y observar sin ayudar. Recoger si saben iniciar el ejercicio, interpretar la comparación y aplicar la recomendación en un segundo intento. Documentar los cambios hechos a partir de lo observado. Para grabar a un participante, el enunciado exige mayoría de edad y consentimiento explícito.
- Preparar una memoria propia de 2.000–5.000 palabras, código reproducible y materiales de diseño revisados. La demo y la ronda de preguntas representan el 55 % de la nota de exposición. El enunciado fija la entrega para el 4 de diciembre de 2026 a las 23:59 y reserva al alumnado la autoría del código y los materiales entregados. [Enunciado y rúbrica](PDF/proyecto.pdf)

## Orden de trabajo

1. **Cerrar la prueba física.** Identificar el Yamaha, comprobar la entrada MIDI, guardar y reproducir una toma real y verificar la desconexión. Conservar el resultado de cada comprobación.
2. **Completar la carga de referencia.** El primer hito se cumple cuando se puede cargar un MIDI, grabar otra toma y conservar ambos por separado. Comprobar también la cancelación del selector y un archivo inválido.
3. **Validar un intento.** Preparar cuatro compases a tempo fijo y comparar una toma correcta con otras que tengan errores intencionados. Verificar que se señala el compás correcto y se distingue una omisión de una nota tardía.
4. **Cerrar el bucle de práctica.** Comparar el compás aislado con la transición, justificar qué tramo se recomienda y guardar el resultado de la comprobación al tempo inicial.
5. **Probar la entrega de Gemelos.** Contrastar el modelo con tomas reales y revisar la trazabilidad.

## Redacción de Sistemas

Se pausa el desarrollo para trabajar la memoria de Sistemas Interactivos Inteligentes sección por sección. El primer paso es definir el perfil de usuario, cómo practica actualmente por su cuenta y cómo comprueba el resultado de cada intento. La autoría del texto de entrega corresponde al alumnado. [Enunciado de Sistemas, secciones 7.1 y 10](PDF/proyecto.pdf)

- **Propuesta inicial y respuesta del profesor.** Irene presentó un entrenador de ritmo por aplausos mediante micrófono. Para esa versión, el profesor consideró viable en principio la Vía B y aconsejó profundizar en el análisis más allá de la detección de picos. Esta respuesta se conserva como antecedente del alcance.
- **Alcance actualizado por Irene y comunicado al profesor.** PracticeMate se plantea como un proyecto conjunto de las dos asignaturas. Recibe y analiza lo que el gemelo graba del Yamaha. La comparación con el intento anterior será el primer resultado visible.
- **Motivación aportada por Irene.** Facilitar la práctica entre clases a su propio ritmo. El estudiante puede comprobar su interpretación, elegir qué repetir y ajustar el siguiente intento. La elección del perfil y el ejemplo de cómo practica sin la aplicación quedan por redactar.
- **Estado comunicado.** Irene indica que todavía está por realizar la prueba con el Yamaha y que aún no dispone de resultados de usuarios ni de un borrador de la memoria de Sistemas.

### Seguimiento de las dos asignaturas

| Bloque | Estado comprobado | Evidencia para cerrarlo |
| --- | --- | --- |
| Sistemas · Problema y usuarios | Motivación definida y referencias sobre práctica autónoma incorporadas. | Describir en palabras propias qué hace hoy un estudiante en una sesión real en casa. Apoyar el contexto con los estudios sin generalizar más allá de sus muestras. |
| Sistemas · Diseño de interacción | PracticeMate usa la toma MIDI del gemelo. El resultado empieza con la comparación con el intento anterior. | Definir qué información se muestra en la primera toma, qué hace el usuario con la recomendación y cómo se recupera de un fallo. Revisar los mockups y diagramas propios con el profesor. |
| Sistemas · Validación del alcance | Irene comunicó el proyecto conjunto centrado en el Yamaha. El profesor revisó el diseño y pidió profundizar en el diagnóstico y corregir varios diagramas. | Revisar el diseño con los comentarios de la entrada del 22 de noviembre. |
| Sistemas · Evaluación con usuarios | Sesiones pendientes. | Con al menos tres personas ajenas al grupo, observar si pueden iniciar el ejercicio en el Yamaha, entender el resultado y repetir por su cuenta. |
| Gemelos · Activo físico | Modo libre comprobado con demo y puerto simulado. | Registrar el modelo del Yamaha y conservar una toma real con el resultado de la comprobación de conexión, grabación, reproducción y desconexión. |
| Gemelos · Análisis y cierre del bucle | Comparación de notas y ritmo y recomendación planteadas en el diseño. | Contrastar el análisis con errores conocidos. Guardar qué recomendó el sistema y qué cambió al repetir el mismo pasaje al mismo tempo. |

Para Sistemas, se distinguirá la **usabilidad**, que observa si la persona entiende y usa el resultado, de la **prueba técnica**, que comprueba la lectura MIDI y la comparación de las tomas. [Enunciado de Sistemas, secciones 7 y 8](PDF/proyecto.pdf)

### Diseño previo a la programación de Sistemas

Irene preparará la memoria en Word y completará una primera versión de los mockups y diagramas antes de comenzar a programar. El enunciado recomienda mockups, casos de uso o especificación equivalente, flujo y secuencia. Los materiales se muestran en las revisiones en clase. Se guarda la versión inicial y, si cambia, la final con el motivo del cambio. [Enunciado de Sistemas, secciones 6.3.1, 7 y 8](PDF/proyecto.pdf)

- **Recorrido integrado propuesto.** Seleccionar el ejercicio, tocarlo en el Yamaha, visualizarlo y grabarlo con el gemelo, recibir el análisis de PracticeMate y volver a tocar. Para relacionar la recomendación con la partitura se propone usar un MIDI de referencia.
- **Resultado elegido por Irene.** Mostrar primero la comparación con el intento anterior. La propuesta inicial de diseño es comparar tomas del mismo pasaje al mismo tempo. La primera toma se puede guardar como punto de partida y mostrar su resultado frente a la referencia.
- **Una demostración para ambas asignaturas.** Mostrar la sincronización y la trazabilidad de la toma para Gemelos. Mostrar cómo el estudiante entiende el análisis y usa la recomendación para su siguiente intento para Sistemas.
- **Casos que conviene discutir antes de dibujar.** Yamaha desconectado, toma sin notas y primer intento sin historial comparable. Decidir qué se comunica, cuándo se guarda un resultado válido y cómo se reanuda el ejercicio.

### Evidencia revisada del prototipo MIDI

Esta evidencia corresponde al prototipo de Gemelos Digitales. Se conserva para la revisión técnica del Yamaha.

- **Arquitectura actual.** Mido y RtMidi reciben eventos MIDI. El programa les añade una marca temporal monotónica y los pasa al hilo de PySide6 mediante una señal encolada. La sesión actualiza el estado del teclado y permite guardar la toma en un archivo MIDI local. La demo alimenta la misma sesión con eventos generados. El análisis contra una referencia y la recomendación siguen en el diseño. [Evidencia del repositorio](Fuentes%20de%20PracticeMate.md#evidencia-del-repositorio)
- **Comprobación de navegación.** En una prueba automatizada de Qt, Tab recorrió **Actualizar**, **Iniciar demo** y **Abrir MIDI** en espera, y **Actualizar**, **Detener demo**, **Grabar** y **Abrir MIDI** en la demo. Se comprobó el nombre accesible del selector y del teclado virtual, y el texto de la última nota y su velocidad. Queda por probar el uso con lector de pantalla y el recorrido completo en Windows con el dispositivo conectado. [Ventana](../piano_twin/window.py) · [Teclado virtual](../piano_twin/keyboard.py)
- **Datos.** Las tomas del prototipo MIDI se guardan en local mediante un diálogo que permite elegir destino. [Grabación local](../piano_twin/recording.py)

## 22 de noviembre de 2026

### Revisión del profesor de Sistemas

David Rivas considera interesante la comparación con el MIDI de referencia y pide que las recomendaciones se basen en lo que ocurre dentro del pasaje. Sugiere localizar errores y seguirlos entre intentos, medir la evolución del tempo durante la interpretación y advertir cuando el análisis de una toma resulta poco fiable. También señala bucles abiertos en el flujo, salidas que no coinciden con el mockup, criterios por definir para validar y comparar tomas y la dirección de la actualización visual. El diagrama de integración es opcional. Fuente: respuesta del profesor compartida por Irene en el chat.

### Cambios de diseño propuestos

- **Resultados por momento musical.** Asociar cada observación a un compás y pulso para indicar si el mismo error se corrigió, persiste o es nuevo respecto al último intento comparable. La recomendación señala dónde empezar y qué practicar.
- **Tempo por tramos.** Estimar el BPM a partir de intervalos entre notas alineadas con la referencia en cada tramo con datos suficientes. Comparar el inicio y el final para detectar aceleración o desaceleración. Recomendar el metrónomo cuando la desviación o irregularidad se mantenga a lo largo de un tramo.
- **Validez, fiabilidad y comparación.** Considerar técnicamente apta una toma cerrada normalmente con notas registradas. Como criterio inicial para el ejercicio de demostración, probar si se pueden emparejar en orden al menos el 70 % de las notas esperadas y si hay coincidencias en ambas mitades del pasaje. Si la relación es incierta, mostrar un aviso y permitir reintentar sin usar esa toma para medir progreso. Comparar intentos fiables del mismo ejercicio, fragmento y tempo objetivo, e indicar si se usó el metrónomo en cada uno. El umbral es una propuesta por comprobar con tomas reales y fragmentos distintos.
- **Flujo y mockup.** Llevar «Conectar y volver a comprobar» de vuelta al rombo de conexión y «Mostrar motivo y reintentar» al recorrido de grabación. La desconexión durante la toma pasa por reconexión antes de regrabar. En resultados, hacer coincidir las tres acciones del boceto: repetir con metrónomo, repetir sin metrónomo o cambiar de ejercicio.
- **Secuencia y arquitectura.** Dibujar el estado de las teclas desde el gemelo hacia la interfaz. Dibujar la toma desde el gemelo hacia el análisis al terminar. El grabador actual genera un objeto `mido.MidiFile` de tipo 0, que puede guardarse como `.mid`. La duración de cada nota se puede reconstruir a partir de los eventos de pulsación y liberación. [Grabación](../piano_twin/recording.py) · [Entrega de la toma](../piano_twin/session.py)

## 25 de noviembre de 2026

### Estado de cierre de Gemelos Digitales

- **Implementado.** Entrada MIDI con marcas temporales, teclado virtual, modo libre, demo y grabación y reproducción. El cambio más reciente del repositorio afecta a `.gitignore`. [Memoria técnica](../ENTREGA_GEMELO.md) · [README](../README.md)
- **Falta verificar el Yamaha real.** La comprobación de puertos del 25 de noviembre devolvió una lista vacía. Si la prueba se realizó en otro momento o equipo, incorporar el modelo, la toma MIDI y la evidencia de sincronización, reproducción y desconexión.
- **Falta completar el modo ejercicio.** Cargar la referencia, comparar notas y ritmo, localizar errores, generar la recomendación de fragmento y tempo, y guardar el historial para contrastar intentos comparables. Cerrar el bucle mostrando qué cambia tras aplicar la recomendación.
- **Falta validar y preparar la entrega.** Contrastar el análisis con tomas reales anotadas y declarar una métrica de detección. La mejora del 20 % después de cinco sesiones es una hipótesis del proyecto. Completar la ficha del modelo y la matriz de verificación, comprobar el arranque en otro equipo y preparar una demostración de extremo a extremo. [Propuesta](PDF/Gemelo_digital_Irene_Valle-2.pdf) · [Guía, sección 7](PDF/Guia_construccion_gemelo_digital.pdf)

## 30 de noviembre de 2026

- **Activo identificado.** La fotografía muestra un Yamaha **PSR-E343**. La documentación del fabricante confirma las 61 teclas y USB TO HOST. La maqueta usa el rango nominal 36–96 y conserva una vista de 88 teclas para archivos externos. Falta medir los extremos emitidos por esta unidad con transposición a cero. [Fuentes oficiales de Yamaha](Fuentes%20de%20PracticeMate.md#documentación-del-yamaha-psr-e343)
- **Modo ejercicio integrado.** La versión `91028b3` conecta la captura con el análisis. Guarda la toma antes de evaluarla y presenta incidencias, tempo, cambios, recomendación y opciones de repetición. Una toma interrumpida conserva su estado y queda fuera del histórico comparable. [Memoria del gemelo](../ENTREGA_GEMELO.md)
- **Verificación automatizada.** Los casos sintéticos cubren la detección y corrección de un Mi4 omitido, la estimación de tempo, las tomas poco fiables, la interrupción, la reproducción del fragmento y el perfil de teclado. En esta revisión no se detectó una entrada MIDI. Quedan por registrar las pruebas físicas F1–F3 y la instalación en otra máquina F4. [Protocolo y guion](../VALIDACION_GEMELO.md)
