# Gemelo digital de piano

## Propósito y alcance

El prototipo representa las pulsaciones y liberaciones de un piano o teclado Yamaha con salida USB/MIDI. El usuario puede observar el estado del instrumento en un teclado virtual de 88 teclas, capturar una sesión y volver a visualizarla. La demo integrada genera notas, acordes y distintas velocidades para mostrar el flujo cuando el instrumento no está disponible.

La sincronización actual va del instrumento al ordenador. En la terminología de la guía de la asignatura, este flujo unidireccional corresponde a una sombra digital. Si se exige un lazo de retorno hacia el activo, queda pendiente incorporar y verificar esa capacidad. La representación se limita al rango La0–Do8 del teclado y a las señales MIDI recibidas. La velocidad MIDI controla el resaltado. La dinámica acústica, el recorrido de las teclas y la fuerza del mecanismo quedan fuera del modelo.

## Arquitectura

```mermaid
flowchart LR
    A[Yamaha por USB/MIDI] --> C[Sesión de entrada MIDI]
    B[Demo de notas y acordes] --> C
    C --> D[Estado por canal y nota]
    D --> E[Teclado virtual de 88 teclas]
    C --> F[Grabación con marcas temporales]
    F --> G[Archivo MIDI]
    G --> H[Reproducción MIDI]
    H --> D
    H --> I[Sintetizador MIDI de Windows]
```

| Componente | Implementación |
| --- | --- |
| Entrada | Mido y RtMidi abren el puerto seleccionado. Cada mensaje se sella con el reloj monotónico a su llegada al callback. Una señal encolada entrega el evento al hilo de la interfaz. |
| Estado | El modelo mantiene las notas activas por canal y altura. Si una altura suena en varios canales, el teclado muestra la mayor velocidad activa. Al perderse el puerto se limpia el estado y se descartan los eventos pendientes de esa conexión. |
| Representación | PySide6 dibuja 52 teclas blancas y 36 negras. Cada tecla se asocia con una nota entre 21 y 108. El resaltado se atenúa al liberarla. |
| Grabación | Las marcas relativas se convierten en deltas de un MIDI tipo 0. Al cerrar la toma se añaden liberaciones para las notas que siguen activas. |
| Reproducción | Un temporizador sigue el mapa de tempo del MIDI para actualizar el teclado y enviar las notas y los controles al sintetizador local de Windows. Si la salida de audio no está disponible, se mantiene la visualización. |

| Señal | Uso |
| --- | --- |
| `note_on` con velocidad de 1 a 127 | Activa la nota del canal y determina la intensidad del resaltado. |
| `note_off` o `note_on` con velocidad cero | Libera la nota del canal. |
| `control_change` | Se conserva en la toma. Los controles 120 y 123 limpian las notas activas de su canal. El pedal puede sostener el sonido físico mientras la vista sigue las teclas pulsadas. |
| Marca temporal local | Permite reconstruir la duración y los intervalos de los mensajes recibidos. Se genera en el ordenador. |

## Verificación

| Requisito | Evidencia del 16 de noviembre de 2026 |
| --- | --- |
| Mostrar el estado de las teclas y la intensidad MIDI | La demo activó teclas negras y acordes. Un puerto simulado verificó los dos extremos del teclado, velocidades distintas y la liberación mediante velocidad cero. |
| Guardar y reproducir una sesión | Se grabaron 18 eventos en una toma de 1,813 s. Al reabrir el MIDI desde la interfaz, se reprodujeron los mismos eventos en orden y el teclado quedó libre al terminar. |
| Recuperar el estado al desconectar | Al retirar el puerto simulado, la aplicación informó de la pérdida, cerró la toma con las liberaciones necesarias y descartó un evento de la conexión anterior. |
| Sincronizar con el Yamaha físico | Pendiente. La enumeración local de RtMidi devolvió cero entradas. |

## Demostración y cierre con el Yamaha

El prototipo está listo para la demostración con la demo integrada. El cierre como prototipo de representación y registro del instrumento físico queda sujeto a la prueba con el Yamaha de los pasos 3 y 4.

1. Arranca la aplicación con las instrucciones del [README](README.md) y pulsa **Iniciar demo**. Muestra una tecla negra y un acorde. Graba unos segundos y guarda la toma.
2. Pulsa **Abrir MIDI** y selecciona la toma guardada. Comprueba que se oyen las notas, que el teclado refleja las pulsaciones y que las teclas se liberan al terminar.
3. Con el Yamaha disponible, registra el modelo, conéctalo por USB y selecciónalo en la aplicación. Toca el Do central, una tecla negra y un acorde. Comprueba la correspondencia al pulsar y soltar, y el cambio de intensidad entre una pulsación suave y otra fuerte si el instrumento transmite velocidad variable.
4. Graba una toma del Yamaha, guárdala y reprodúcela. Comprueba que al desconectar el instrumento se limpian las teclas. Conserva el MIDI de la prueba como evidencia.
