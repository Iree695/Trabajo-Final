# PracticeMate web

[Abrir PracticeMate por HTTPS](https://practicemate-midi.p-arescampos.chatgpt.site/)

La web reúne el Gemelo y PracticeMate en dos secciones. El navegador recibe el MIDI del instrumento conectado al ordenador que abre la página. El usuario concede acceso al pulsar **Conectar piano**. **Usar teclado virtual** permite probar la grabación con el ratón o con las letras A S D F G H J K.

El Gemelo reproduce y exporta tomas MIDI. PracticeMate permite elegir ejercicios de ejemplo o cargar una referencia propia, escuchar el fragmento, grabar con metrónomo y comparar dos tomas. **Nueva sesión de práctica** inicia un historial separado en el mismo navegador.

## Ejecutar en local

Desde la carpeta raíz del proyecto con el entorno Python preparado:

```powershell
.\.venv\Scripts\python.exe .\practice_web\build_engine.py
.\.venv\Scripts\python.exe -m http.server 8766 --bind 127.0.0.1 --directory practice_web/dist
```

Abre `http://127.0.0.1:8766/`. En un despliegue compartido, sirve `dist/` por HTTPS para que el navegador pueda solicitar el permiso MIDI.

## Arquitectura

`dist/` es una aplicación estática. La interfaz y el audio se ejecutan en el navegador. Un Web Worker carga Pyodide 0.27.7 y el motor de análisis Python empaquetado con Mido. El archivo `engine.zip` reúne los módulos de lectura MIDI, análisis e historial del repositorio. El trabajo de análisis se ejecuta en el Worker y las bases de datos del historial se guardan en IndexedDB si el navegador permite almacenamiento.

La publicación incluye dos ejercicios de ejemplo generados desde `build_engine.py`. Las referencias y tomas que se abren durante el uso se leen en la sesión del navegador. La descarga de Pyodide se realiza desde el CDN indicado por su documentación. [Documentación de Pyodide](https://pyodide.org/en/0.27.7/usage/downloading-and-deploying.html)
