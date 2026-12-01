# Fuentes de PracticeMate

Registro de consulta para el proyecto final. Reúne documentos de la asignatura, evidencia del repositorio y referencias sobre pianos conectados, análisis MIDI y práctica guiada. La [bitácora](Bit%C3%A1cora%20del%20proyecto.md) relaciona estas fuentes con las decisiones y las pruebas del proyecto.

## Documentos académicos

| Fuente | Información que aporta |
| --- | --- |
| [Propuesta de Gemelos Digitales](PDF/Gemelo_digital_Irene_Valle-2.pdf) | Alcance del Yamaha por USB/MIDI, teclado virtual, modo libre y modo ejercicio. Define el retorno mediante una recomendación al músico, una tolerancia inicial de ±100 ms y la hipótesis del 20 % de reducción de errores tras cinco sesiones. |
| [Guía para la construcción de un gemelo digital](PDF/Guia_construccion_gemelo_digital.pdf) | Definiciones de sombra y gemelo digital, concepto de operación, interfaces, modelo, validación, trazabilidad y demostración. Las secciones 2 y 7 explican el retorno de valor y los criterios de cierre. |
| [Rúbrica de evaluación de Gemelos Digitales](PDF/Rubrica_proyecto_gemelo_digital_UIE.pdf) | Condiciones mínimas, criterios A1–A9 y B1–B5, pesos y niveles de evaluación. |
| [Enunciado de Sistemas Interactivos Inteligentes](PDF/proyecto.pdf) | Mínimos y vías de modalidad (§3), revisiones y diseño (§6), memoria y evaluación (§7), rúbrica (§8), autoría e IA (§10), entrega (§11) y permiso previo para reutilizar trabajo de otra asignatura (§12). |

## Documentación del Yamaha PSR-E343

| Fuente | Información confirmada |
| --- | --- |
| [Yamaha · Especificaciones del PSR-E343](https://usa.yamaha.com/musical-instruments/keyboards/products/portable-keyboards/psr-e343/specs.html) | 61 teclas, sensibilidad a la pulsación y USB TO HOST. Contrastado con la serigrafía de la fotografía del instrumento facilitada por Irene el 30 de noviembre de 2026. |
| [Yamaha · Manual del PSR-E343 y YPT-340](https://data.yamaha.com/files/download/other_assets/6/329476/psre343_en_om_b0.pdf) | Extensión física de cinco octavas, configuración de transposición y conexión al ordenador. |
| [Yamaha · Referencia MIDI del PSR-E343 y YPT-340](https://uk.yamaha.com/files/download/other_assets/4/329464/psre343_en_mr_a0.pdf) | Canales, mensajes, velocidades y controles admitidos. |

## Evidencia del repositorio

La revisión inicial del prototipo se hizo sobre la revisión Git `019f94f`. La matriz actual y el protocolo recogen el estado del modo ejercicio y las comprobaciones físicas pendientes.

- Instalación, operación del modo libre, prueba del Yamaha y flujo de grabación y reproducción. [README del proyecto](../README.md)
- Arquitectura, matriz de verificación y modelo de diagnóstico. [Memoria del gemelo](../ENTREGA_GEMELO.md) · [Protocolo de validación](../VALIDACION_GEMELO.md)
- Estado de entrada MIDI, gestión de fuentes, grabación, reproducción y acciones disponibles en la ventana. [Entrada y estado MIDI](../piano_twin/midi.py) · [Sesión](../piano_twin/session.py) · [Grabación](../piano_twin/recording.py) · [Reproducción](../piano_twin/playback.py) · [Interfaz](../piano_twin/window.py)
- Evidencia de accesibilidad del prototipo MIDI. La ventana asigna un nombre accesible al selector de entrada, usa botones con texto y muestra el estado, la última nota y su velocidad MIDI. El teclado pintado tiene un nombre accesible para el conjunto. [Controles y avisos](../piano_twin/window.py) · [Teclado virtual](../piano_twin/keyboard.py) · [Comprobación de navegación](Bit%C3%A1cora%20del%20proyecto.md#evidencia-revisada-del-prototipo-midi)
- El plan para ampliar el prototipo MIDI se conserva en el README de la revisión `beae83a`. Ahí aparecen la referencia MIDI, la comparación de notas y ritmo, los errores por compás, la recomendación y el historial.
- La [bitácora](Bit%C3%A1cora%20del%20proyecto.md#redacci%C3%B3n-de-sistemas) conserva la propuesta inicial que Irene comunicó al profesor de Sistemas y el cambio posterior a un entrenador que analiza lo que el gemelo graba del Yamaha.
- La [revisión del profesor de Sistemas del 22 de noviembre](Bit%C3%A1cora%20del%20proyecto.md#revisi%C3%B3n-del-profesor-de-sistemas), compartida por Irene en el chat, guía los cambios en el diagnóstico, la fiabilidad del análisis y la coherencia de los diagramas y mockups.

## Gemelos digitales y pianos conectados

| Fuente | Información que aporta |
| --- | --- |
| [Piano Digital Twin · Computational Visualization Center](https://cvc-lab.github.io/projects/piano-digital-twin/) | Proyecto de UT Austin basado en una formulación con Sony CSL. Su primera implementación se centra en el modelo pianista–instrumento y en visualizaciones y cálculos respaldados por los datos disponibles. La asistencia personalizada forma parte de una línea de investigación más amplia. |
| [Digital Twin Artist, Venue and Acoustics · DAE Research](https://daeresearch.be/digital-twin-artist-venue-and-acoustics/) | Recreación de un piano Stein a partir de CAD y animación de las teclas en Unreal Engine con los datos MIDI de una interpretación grabada. Precedente directo de la reproducción visual. |
| [Multibody-Based Piano Action · UCLouvain](https://www.mdpi.com/2075-1702/8/4/76) | Construcción y validación de una tecla háptica. Un modelo dinámico en tiempo real calcula la fuerza que aplica un actuador para reproducir el tacto del mecanismo de un piano acústico. |
| [Haptic Devices Based on Real-Time Dynamic Models](https://www.mdpi.com/1424-8220/21/14/4794) | Describe una implementación de realimentación háptica mediante un modelo multicuerpo en tiempo real y presenta mediciones del prototipo de tecla. |
| [Yamaha Disklavier ENSPIRE PRO](https://europe.yamaha.com/en/musical-instruments/pianos/products/disklavier/enspire-pro/) | Instrumento comercial que captura el movimiento de teclas, macillos y pedales y verifica y ajusta la reproducción física. Sirve como referencia de retorno directo al instrumento. |
| [Yamaha · Conexión del instrumento a un ordenador](https://manual.yamaha.com/mi/common/computer/en/computer_en_rm_y0_04.htm) | Referencia del fabricante enlazada en el README para la conexión USB. El procedimiento concreto depende del modelo del instrumento. |

## Comparación MIDI y práctica guiada

| Fuente | Información que aporta |
| --- | --- |
| [PianoBooster · Repositorio](https://github.com/pianobooster/PianoBooster) · [Funciones](https://www.pianobooster.org/) | Referencia MIDI, entrada de un teclado externo, respuesta a notas correctas e incorrectas, indicación de adelantos o retrasos y repetición de compases. |
| [Piano Marvel · Funciones](https://pianomarvel.com/en/new-features) · [Modo práctica](https://pianomarvel.com/en/feature/practice-mode) | Práctica por fragmentos, control de tempo, modalidades de práctica y puntuación, y seguimiento del progreso. |
| [Piano Practice Analyzer · Repositorio](https://github.com/fwbane/ppa) | Compara tomas MIDI con una biblioteca de referencia, identifica tomas parciales o repetidas y muestra errores de nota, ritmo y duración. Permite comparar intentos de una pieza. |
| [Bangert y Altenmüller · Mapping perception to action in piano practice](https://doi.org/10.1186/1471-2202-4-26) | Estudio con principiantes que repetían melodías. El análisis MIDI del intento determinaba el tempo y la complejidad del siguiente ejercicio. |
| [Terada, Takegawa y Tsukamoto · A Piano Learning Support System Considering Rhythm](https://quod.lib.umich.edu/cgi/p/pod/dod-idx/piano-learning-support-system-considering-rhythm.pdf?c=icmc%3Bidno%3Dbbp2372.2012.061%3Bformat%3Dpdf) | Prototipo evaluado que proyecta ayudas sobre el teclado y comprueba el ritmo, incluido el momento de pulsar y soltar las teclas. |
| [P.I.A.N.O. · Universidad de Ulm](https://www.uni-ulm.de/fileadmin/website_uni_ulm/iui.inst.100/institut/Papers/Prof_Rukzio/2013/2013-ubicomp-weing.pdf) | Prototipo que utiliza un teclado USB/MIDI y una proyección sobre las teclas para guiar el aprendizaje y señalar notas equivocadas. |
| [Moringen y colaboradores · Generating Piano Practice Policy with a Gaussian Process](https://proceedings.mlr.press/v257/moringen24a.html) | Marco de selección de ejercicios y tempo según el estado del aprendiz. Mide utilidad mediante el error antes y después de practicar. |
| [Pianobot · Universidad de Augsburgo](https://opus.bibliothek.uni-augsburg.de/opus4/frontdoor/deliver/index/docId/77697/file/Pianobot_HRI_2020_Workshop_Creative_Content_Social_Robotics.pdf) | Tutor robótico adaptativo que usa la interpretación para seleccionar sugerencias, incluidas indicaciones de tempo. |
| [PianoMentor · Universidad de Auburn](https://etd.auburn.edu/bitstream/handle/10415/9401/Fatemeh_Jamshidi_PianoMentor_Dissertation.pdf?isAllowed=y&sequence=2) | Prototipo descrito en una tesis. Permite practicar a distintos tempos, revisar cada interpretación y comparar varias grabaciones para observar el progreso. |

## Precedentes cercanos a la propuesta diferencial

| Fuente | Qué conviene comparar con PracticeMate |
| --- | --- |
| [Orphia · Funciones](https://orphiamusic.com/) | Según su descripción pública, detecta patrones de error por compás, indica su grado de confianza, crea ejercicios con progresión de tempo y vuelve a colocar el pasaje dentro de la pieza. |
| [Virtu · Funciones](https://virtu-oso.com/features) · [Práctica de pasajes difíciles](https://virtu-oso.com/blog/piano/how-to-practice-difficult-piano-passages) | Describe selección de pasajes, progreso automático de tempo y comparación de intentos comparables. Su material sobre práctica también explica cómo trabajar conexiones entre compases. |
| [Melovance · Funciones](https://www.melovance.com/en) · [Interpretación del feedback](https://www.melovance.com/en/guides/understand-piano-practice-feedback) | Describe recomendaciones sobre pasaje, mano y tempo a partir del MIDI. Señala los límites de inferir digitación o la causa física de un error a partir de esos eventos. |
| [AnyScore](https://anyscore.app/) | Describe detección de zonas débiles, repeticiones guiadas y seguimiento de precisión y tempo. |
| [PianoKite · Funciones](https://pianokite.com/features/) | Describe resultados por compás, un plan de práctica con tempo progresivo y la conservación de tomas para revisión y exportación. |
| [PianoTrace · Ficha del producto](https://apps.apple.com/us/app/pianotrace-pro-piano-practice-app/id6766024272) | Describe análisis de interpretación MIDI contra la partitura, observaciones sobre continuidad y sugerencias de práctica. |
| [Diamond Piano · Guía docente](https://diamondpiano.com/TeacherGuide.pdf) | Documenta evaluación de nota y ritmo, práctica por sección y una repetición de la prueba con el mismo tempo y la misma selección de manos. |

La aportación que se estudia es usar dos condiciones al mismo tempo para decidir qué practicar. Se mide el mismo compás cuando se toca aislado y cuando se llega desde el compás anterior. La documentación pública revisada deja sin confirmar si estos productos usan esa comparación específica como prueba diagnóstica.

## Evidencia sobre la práctica entre clases

| Fuente | Hallazgo aplicable y alcance |
| --- | --- |
| [Pike (2017) · Self-regulation of teenaged pianists during at-home practice](https://journals.sagepub.com/doi/10.1177/0305735617690245) | Estudió a nueve adolescentes de nivel intermedio que practicaban en casa. Seis tendían a tocar su repertorio de principio a fin y tres intentaban aplicar estrategias deliberadas. Aporta un ejemplo observado de las distintas maneras de practicar sin profesor en ese momento. |
| [Duke, Simmons y Cash (2009) · It's Not How Much; It's How](https://journals.sagepub.com/doi/10.1177/0022429408328851) | Siguió a 17 pianistas avanzados durante la práctica de un pasaje breve y una prueba de retención al día siguiente. La calidad de la interpretación se asoció con cómo habían practicado. En esa muestra, el tiempo total de práctica y el número total de intentos carecieron de una asociación estadísticamente significativa con la clasificación final. |
| [Nusseck, Wild, Sischka y Spahn (2025) · Effects of audio feedback interventions with the Disklavier on the performance of piano students](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2025.1568021/full) | Comparó intervenciones breves de escucha de la propia interpretación en 25 estudiantes avanzados. Se observaron diferencias en algunas valoraciones de los estudiantes, mientras que las valoraciones de pianistas externos fueron similares entre condiciones. Esto orienta la distinción entre mejora percibida y un cambio medido. |

Estos estudios ayudan a justificar la práctica autónoma y la revisión de intentos. La mejora con PracticeMate se tendría que medir en el propio proyecto.

## Archivos MIDI de referencia

| Fuente | Uso en el proyecto |
| --- | --- |
| [Mutopia Project · Preludio en do mayor, BWV 846](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=5) | Edición para teclado con partitura PDF y archivo MIDI. La ficha de Mutopia identifica la edición como de dominio público. Sirve para probar la carga con un archivo externo. |
| [Mutopia Project · Minueto en sol mayor, BWV Anh. 114](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=75) | Edición para piano o clave de un minueto atribuido a Christian Petzold. Incluye partitura PDF y archivo MIDI. La edición figura como de dominio público. |
| [MuseScore Studio · Exportación de archivos](https://handbook.musescore.org/file-management/file-export#midi) | Explica cómo exportar una partitura propia como MIDI. Una melodía breve escrita con compás y tempo fijos permite comprobar el análisis con notas y duraciones esperadas conocidas. |

## Conexión MIDI desde una web

| Fuente | Uso en el proyecto |
| --- | --- |
| [W3C · Web MIDI API](https://www.w3.org/TR/webmidi/) | El navegador puede recibir los mensajes del dispositivo MIDI conectado al equipo del estudiante. La API requiere un contexto seguro y expone eventos de entrada y cambios de conexión. |
| [W3C · Métodos de AudioParam](https://www.w3.org/TR/webaudio/#AudioParam-methods) | Describe cómo cancelar cambios de volumen programados y fijar un valor de partida para atenuar una nota al soltarla. |
| [Chrome for Developers · Permiso para dispositivos MIDI](https://developer.chrome.com/blog/web-midi-permission-prompt?hl=en) | Chrome solicita permiso para la entrada MIDI, incluso para mensajes normales de nota. Un sitio que captura la interpretación debe contemplar el estado pendiente y el permiso denegado. |
| [Pyodide · Descarga y despliegue](https://pyodide.org/en/0.27.7/usage/downloading-and-deploying.html) | El motor Python se carga en el navegador. La distribución versionada se sirve desde el CDN documentado por el proyecto. |
| [GitHub Docs · Crear un sitio de GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site) | Describe cómo servir una carpeta de archivos estáticos desde un repositorio independiente y usar `.nojekyll` para publicarla directamente. |
| [GitHub Docs · HTTPS en GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/securing-your-github-pages-site-with-https) | Confirma que las páginas alojadas en `github.io` se sirven por HTTPS. |

## Registro de nuevas referencias

Al incorporar una fuente, anotad título, autores u organización, enlace o archivo, fecha si consta y qué afirmación sustenta. Para código, pruebas o decisiones del proyecto, apuntad también la revisión, el archivo o la entrada de bitácora donde se pueda recuperar la evidencia.
