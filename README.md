# VJ Visuals Generator

Programa de escritorio que se conecta al audio que esté sonando en la PC
en este momento (la tarjeta de sonido que se esté usando, sin importar de
dónde venga: Spotify, YouTube, un reproductor local, un DJ software) y
genera visuales que reaccionan en tiempo real al ritmo de la música.

Corre como una ventana nativa (no en el navegador), usando Python.

## .exe listo para usar (Windows)

No hace falta instalar Python para *usarlo* si conseguís el `.exe`
compilado:

- **Descargarlo ya compilado**: cada vez que hay cambios, GitHub Actions
  compila automáticamente `VJVisualsGenerator.exe` en un runner de Windows
  real. Andá a la pestaña **Actions** del repo → el run más reciente de
  "Build Windows EXE" → bajá el artifact `VJVisualsGenerator-windows`
  (es un .zip con el .exe adentro).
- **Compilarlo vos mismo**: si ya tenés el proyecto funcionando con
  `python main.py`, corré `powershell -ExecutionPolicy Bypass -File
  build_exe.ps1` y te deja `dist\VJVisualsGenerator.exe`, un único archivo
  que podés mover a cualquier lado y ejecutar con doble clic.

Windows SmartScreen puede avisar "editor desconocido" la primera vez
(porque no está firmado digitalmente) — es normal para un .exe
autocompilado, click en "Más información" → "Ejecutar de todas formas".

## Instalación (para desarrollar / correr con `python main.py`)

Requiere Python 3.9+ (recomendado 3.11 o 3.12 — versiones muy nuevas como
3.14 pueden no tener todavía instaladores precompilados de `pygame-ce`).

**Windows — automático:**
```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1
```
o con `cmd`:
```cmd
setup.bat
```
Esto crea el entorno virtual, instala todo, y si tu versión de Python es
demasiado nueva para tener instaladores precompilados te avisa exactamente
qué hacer (instalar Python 3.12 y recrear el entorno).

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Uso

```bash
python main.py
```

Por defecto se conecta al **audio de salida del sistema** (loopback de la
tarjeta de sonido en uso) y arranca en el preset "Classic". Controles en la
ventana:

- `1`-`9` — cambiar de modo visual (9 en total, ver abajo)
- `C` — mostrar/ocultar el **panel de controles** (colores, velocidad,
  frecuencias, y la lista de presets)
- `[` / `]` — preset anterior / siguiente (sin necesidad de abrir el panel)
- `F` — pantalla completa
- `H` — mostrar/ocultar el panel de medidores (nivel, graves/medios/agudos, BPM)
- `Q` / `Esc` — salir

### Los 10 modos visuales

Además de los tres originales (**bars** = espectro de barras, **radial** =
anillos concéntricos, **particles** = partículas flotantes), hay siete más,
cada uno un algoritmo de render distinto — no son variaciones de color de
los mismos tres:

- **kaleidoscope** — formas reactivas al audio espejadas y rotadas en
  segmentos simétricos alrededor del centro.
- **halftone** — grid de puntos tipo VU-meter/impresión offset, cada
  columna "prendida" según su banda de frecuencia.
- **thermal** — espectrograma (waterfall) coloreado con paleta térmica
  (negro → púrpura → rojo → naranja → blanco), como una cámara de calor.
- **ferrofluid** — un **modelo 3D real**: una malla de esfera icosaédrica
  (642 vértices, 1280 triángulos) cuyos vértices se desplazan en 3D según
  ~42 "ejes de púa" repartidos por toda la superficie (cada uno reacciona
  a graves/medios/agudos), gira sobre su eje de forma continua, se proyecta
  con perspectiva de cámara real, y se rasteriza triángulo por triángulo
  con normal e iluminación por cara (`vj_visuals/mesh3d.py` genera la
  malla; no usa OpenGL, todo corre por software con `numpy`+`pygame`).
  Material oscuro/casi negro con brillos especulares nítidos en dos capas
  (sheen ancho + glint puntual) y una textura rugosa por cara — no un
  color plano parejo — para leerse como líquido metálico mojado en vez de
  una gema. Sobre **fondo blanco**, como una escultura de ferrofluido bajo
  luz de estudio, girando y erizándose con púas afiladas al ritmo de la
  música.
- **metaballs** — blobs orgánicos que se estiran y se funden entre sí
  (campo escalar sumado, técnica clásica de "molecules"/metaballs).
- **mosaic** — grid de bloques grandes y contrastados (estilo brutalista/
  pixelado) en vez de una fila de barras.
- **sand** — una **simulación física real de cimática** (patrones de
  Chladni): 5000 granos de arena migran sobre la ecuación real de una
  placa vibrante, `A(x,y) = sin(mπx)sin(nπy) − sin(nπx)sin(mπy)`, alejándose
  de las zonas ruidosas (antinodos) y asentándose en las líneas donde la
  placa queda quieta (nodos) — el mismo fenómeno del clásico experimento
  de "arena sobre un parlante". No se reduce la canción a dos números
  (graves/agudos): el espectro completo se separa en 7 bandas (de graves a
  agudos, espaciadas logarítmicamente), cada una atada a su propio par de
  modos (m, n) — de gruesos/simples a finos/intrincados — y la placa que
  "ve" la arena es la **suma de esos 7 modos, pesados por la energía real
  de cada banda en cada instante**. Un tema con más contenido en agudos
  literalmente agrega líneas nodales más finas al dibujo; uno solo con
  graves da un patrón más simple y grueso — la forma sigue de verdad la
  textura de frecuencias de lo que está sonando, no solo el volumen.

(Inspirados en las categorías reales de herramientas del sitio de
referencia — Kaleidoscope, Halftone, Ferrofluid/Ferrofluid Spikes,
Metaball/Molecules, Thermal, Pixelator/Brutalist — reimplementadas acá
desde cero en `pygame`/`numpy` en vez de sus shaders WebGL originales,
más `sand`, que no está en el sitio de referencia.)

### Transiciones entre visuales

Cada vez que cambia el modo (tecla `1`-`9`, botón de forma en el panel,
`[`/`]`, o al aplicar un preset), la app hace un **crossfade** de ~0.2-0.3s
entre lo que se veía y el nuevo modo, en vez de un corte seco — se ve el
visual anterior desvanecerse mientras el nuevo aparece encima. Los cambios
de color/velocidad/frecuencia (sliders) siguen siendo instantáneos, ya que
esos no cortan la continuidad visual.

### Panel de controles (`C`)

Arriba de todo, una grilla **Shape** con los 10 modos — click en cualquiera
para cambiar la forma al instante, sin tocar el audio ni el resto de la
configuración. Debajo, sliders para **Hue Speed**, **Saturation**,
**Brightness** (color), **Motion Speed**, **Reactivity** (velocidad/
sensibilidad de respuesta), **Gain** (ganancia de entrada), **Bass/Mid
Hz** y **Mid/Treble Hz** (dónde se cortan las bandas de frecuencia que
alimentan los visuales), y **Beat Sensitivity**. Forma y color son
totalmente independientes: podés dejar un preset y cambiarle solo la
forma, solo el color, o ambos, en cualquier momento, en vivo.

Más abajo, una lista scrolleable con **40 presets** (4 por cada uno de
los 10 modos — Neon Pulse, Deep Bass Ocean, Strobe Riot, Acid Rave,
Monochrome Pulse, Rainbow Storm, Nebula Bloom, Aurora Borealis, Prism
Break, Cymatics, etc.), cada uno con un pequeño círculo de color como
identificador visual — cada preset define modo visual + toda la
combinación de sliders de una. Click en uno de la lista, o `[`/`]` para
ir pasando; una vez aplicado, seguís pudiendo retocarlo con los botones
de forma y los sliders sin perder el resto.

El panel y el HUD de medidores tienen bordes redondeados, jerarquía
tipográfica y estados de hover — no son solo funcionales, están pensados
para verse como parte de la app y no como una capa de debug encima.

Otras opciones:

```bash
python main.py --list-devices          # ver parlantes/micrófonos disponibles
python main.py --source mic --device "nombre"   # usar un micrófono/línea específico
python main.py --fullscreen --preset "Neon Pulse"
python main.py --fps 144               # subir/bajar el tope de FPS (default: 120)
```

## Cómo se conecta a la tarjeta de sonido

El programa usa la librería [`soundcard`](https://github.com/bastibe/SoundCard),
que habla directamente con la API de audio del sistema operativo:

- **Windows**: graba en modo *loopback* vía WASAPI — capta automáticamente
  todo lo que sale por los parlantes/auriculares por defecto. No hace
  falta instalar nada extra.
- **Linux (PulseAudio/PipeWire)**: usa el "monitor" del dispositivo de
  salida por defecto — también automático, requiere que haya una sesión
  de PulseAudio/PipeWire corriendo (lo normal en cualquier escritorio).
- **macOS**: CoreAudio no permite loopback directo por seguridad. Instalá
  un dispositivo virtual como [BlackHole](https://existential.audio/blackhole/),
  seteálo como salida de audio del sistema (o en un Dispositivo Agregado
  junto a tus parlantes reales para seguir escuchando), y corré:
  ```bash
  python main.py --source mic --device "BlackHole"
  ```

Si preferís usar el micrófono en vez del audio del sistema (por ejemplo,
para reaccionar a un instrumento en vivo), corré con `--source mic`.

## Qué hace por dentro

- **`vj_visuals/audio_capture.py`** — captura el audio (loopback del
  parlante en uso o un dispositivo de entrada) en un hilo aparte, en
  bloques de 1024 muestras, sin tocar la salida de audio (solo analiza).
- **`vj_visuals/analyzer.py`** — FFT en tiempo real sobre una ventana
  deslizante (2048 muestras, ventana de Hann), separa la señal en
  graves/medios/agudos por rango de frecuencia, y corre un detector de
  beats por energía con umbral adaptativo (según varianza reciente) y
  periodo refractario, del cual deriva una estimación de BPM por mediana
  de intervalos entre beats.
- **`vj_visuals/visuals.py`** — renderer con `pygame`: tres modos (barras
  de espectro, anillos radiales, partículas) que mapean nivel/graves/
  medios/agudos/beat a tamaño, velocidad y color (hue rotante, con salto
  en cada beat).
- **`vj_visuals/hud.py`** — panel en pantalla con los medidores en vivo y
  el BPM estimado.
- **`vj_visuals/settings.py`** — `VisualSettings` (los parámetros en vivo:
  color, velocidad, cortes de frecuencia, sensibilidad) y la lista de
  `PRESETS`.
- **`vj_visuals/controls.py`** — panel interactivo (sliders + lista de
  presets clickeable/scrolleable) dibujado con `pygame`, sin dependencias
  extra.
- **`vj_visuals/app.py`** / **`main.py`** — arma todo en un loop a 120 FPS
  (configurable con `--fps`) con manejo de teclado/mouse y cambio de
  modo/preset/fullscreen.

## `web/` — prototipo en navegador

La carpeta `web/` tiene la primera versión (HTML/JS, sin dependencias),
que hacía lo mismo pero corriendo en el navegador vía Web Audio API. Se
mantiene como referencia; el programa de escritorio en la raíz del repo
es la versión activa.
