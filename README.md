# VJ Visuals Generator

Generador de visuales audio-reactivos en tiempo real para VJing. Corre 100%
en el navegador (sin instalar nada) y reacciona al audio que se esté
reproduciendo en la PC en ese momento — no a un archivo de música cargado a
mano.

## Uso rápido

No requiere build ni dependencias. Solo hace falta servir la carpeta como
sitio estático (los módulos ES no funcionan con `file://`):

```bash
python3 -m http.server 8000
# o: npx serve .
```

Abrí `http://localhost:8000` en Chrome o Edge.

En el panel:
1. Elegí la fuente de audio (ver abajo).
2. `Connect` y aceptá el permiso del navegador.
3. Elegí el modo visual (`1` `2` `3` o los botones) y `Fullscreen` (`F`).
4. `H` oculta/muestra el panel de control.

## Cómo "se conecta a la tarjeta de sonido"

Un navegador no puede leer el mezclador de salida del sistema operativo
directamente por seguridad. Hay dos formas de conseguir el mismo resultado
(reaccionar a *cualquier* audio que suene en la PC, venga de Spotify,
YouTube, un DJ software, etc.), y esta app soporta ambas:

### Opción A — Audio de pantalla/pestaña (recomendado, sin instalar nada)

Elegí **"System / tab audio"** y conectá. Chrome/Edge te van a mostrar el
selector de "Compartir pantalla": elegí **"Toda la pantalla"** (o la
pestaña donde suena la música) y marcá la casilla **"Compartir audio del
sistema"** (en Windows y ChromeOS esto captura *todo* el audio de salida
del equipo, no solo del navegador). En macOS este modo solo captura audio
de pestañas de Chrome, no del sistema completo (limitación del propio SO).

### Opción B — Dispositivo de loopback como "micrófono"

Elegí **"Microphone / line-in"**. Ahí podés seleccionar cualquier
dispositivo de entrada de audio del sistema — incluido un dispositivo
virtual de loopback si lo instalás, que hace que el navegador "escuche" la
salida de audio como si fuera un micrófono:

- **Windows**: activá "Stereo Mix" en Sonidos → Grabación, o instalá
  [VB-CABLE](https://vb-audio.com/Cable/) / VoiceMeeter y seteá esa entrada
  como dispositivo de salida y grabación por defecto.
- **macOS**: instalá [BlackHole](https://existential.audio/blackhole/) (o
  Loopback de Rogue Amoeba), creá un Dispositivo Agregado en Audio MIDI
  Setup y seleccionalo como salida del sistema; el navegador lo va a listar
  como entrada de "micrófono".
- **Linux (PulseAudio/PipeWire)**: usá el "Monitor" de tu salida por
  defecto (`pactl load-module module-loopback` o simplemente elegí el
  dispositivo `Monitor of ...` en el selector de micrófono del navegador /
  `pavucontrol`).

## Qué hace por dentro

- **`src/audio-engine.js`** — captura el `MediaStream` (mic o
  pantalla/pestaña), lo mete en un `AudioContext` con dos `AnalyserNode`
  (uno suavizado para espectro/nivel, otro sin suavizar para detectar
  ataques), separa la señal en bandas (graves/medios/agudos) por rango de
  frecuencia, y corre un detector de beats por energía con umbral
  adaptativo + periodo refractario, del cual deriva una estimación de BPM.
- **`src/visuals.js`** — renderer en Canvas2D con tres modos (espectro de
  barras, anillos radiales, partículas) que mapean nivel/graves/medios/
  agudos/beat a tamaño, velocidad y color (hue rotante, con salto en cada
  beat).
- **`src/main.js`** — conecta la UI (selección de fuente, medidores en
  vivo, BPM, cambio de modo, fullscreen) con el motor de audio y el
  renderer en un loop de `requestAnimationFrame`.

## Notas

- La app nunca reconecta el audio capturado a los parlantes (evita eco):
  solo lo analiza.
- Si cerrás el diálogo de "compartir pantalla" sin audio, o el navegador no
  soporta captura de audio del sistema, la app te avisa con un mensaje de
  error en el panel.
