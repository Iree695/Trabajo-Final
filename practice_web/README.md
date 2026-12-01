# PracticeMate web

La web reúne el Gemelo y PracticeMate en dos secciones. El navegador recibe el MIDI del instrumento conectado al ordenador que abre la página. El usuario concede acceso al pulsar **Conectar piano**. **Usar teclado virtual** permite probar la grabación con el ratón o con las letras A S D F G H J K.

El Gemelo reproduce y exporta tomas MIDI. PracticeMate permite elegir ejercicios de ejemplo o cargar una referencia propia, escuchar el fragmento, grabar con metrónomo y comparar dos tomas. **Nueva sesión de práctica** inicia un historial separado en el mismo navegador.

## Ejecutar en local

Desde la carpeta raíz del proyecto con el entorno Python preparado:

```powershell
.\.venv\Scripts\python.exe -m practice_web.server
```

Abre [PracticeMate en localhost](http://localhost:8766/) y deja abierta la terminal. La comprobación de la API está en [localhost:8766/api/health](http://localhost:8766/api/health). El navegador envía las operaciones MIDI a `POST /api/midi`. El servidor escucha en el propio ordenador y guarda los historiales en `practice_web/.local-data/history/`.

Vuelve a generar el paquete del análisis para el alojamiento estático cuando cambie el motor:

```powershell
.\.venv\Scripts\python.exe .\practice_web\build_engine.py
```

## Publicar con una dirección HTTPS

Para usar GitHub Pages, copia el contenido de `practice_web/dist/`, incluido `.nojekyll`, a la raíz de un repositorio público independiente para la web. En **Settings → Pages**, elige **Deploy from a branch** y selecciona la rama publicada y la carpeta **/(root)**. La página de configuración muestra el enlace público cuando termina el despliegue. [Crear un sitio de GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site) · [HTTPS en GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/securing-your-github-pages-site-with-https)

El sitio publicado ejecuta el análisis en el navegador de cada visitante. El contenido de `dist/` incluye la aplicación y los MIDI de ejemplo generados. Las memorias, las fichas de observación y las tomas personales quedan fuera de esa carpeta.

## Arquitectura

`dist/` contiene la interfaz y el audio del navegador. La ejecución local usa la API de Python. En el enlace alojado, un Web Worker carga Pyodide 0.27.7 y el motor de análisis Python empaquetado con Mido. El archivo `engine.zip` reúne los módulos de lectura MIDI, análisis e historial del repositorio. En ese modo, las bases de datos del historial se guardan en IndexedDB si el navegador permite almacenamiento.

La publicación incluye dos ejercicios de ejemplo generados desde `build_engine.py`. Las referencias y tomas que se abren durante el uso se leen en la sesión del navegador. La descarga de Pyodide se realiza desde el CDN indicado por su documentación. [Documentación de Pyodide](https://pyodide.org/en/0.27.7/usage/downloading-and-deploying.html)
