<p align="center"><img src="brand/NexumLogo.png" width="320" alt="NEXUM"></p>

**NEXUM** es un programa de visuales en directo para Windows. Escucha lo que suena en el ordenador (Traktor, rekordbox, Serato, Spotify…) y genera imagen que sigue la música: bombo, caja, platos, subidas y drops. Está pensado para proyectar sobre una pared mientras pinchas, con colores saturados, formas grandes y mucho contraste.

![Interfaz de NEXUM](docs/img/interfaz.jpg)

## Qué trae

- **21 visuales** dibujados en la gráfica: ferrofluido, cromo líquido, medusa, reactor, túnel, monolitos, cimática, cráneo, serpiente, láseres, bola de espejos, búnker, horizonte, **Metamorfosis** (tus propias caras fundiéndose unas en otras) y más.
- **20 efectos y 13 transiciones**, sincronizados con el compás.
- **Estilos** listos para house, techno, hard trance, industrial, melodic, drum & bass, ambient y mezcla total.
- **Piloto automático**: elige visual, colores y efectos escuchando la música, y cambia en las frases.
- **Ventana de control y salida aparte** para el proyector, con corrección de esquinas y modo proyector.
- **Audio**: fuente elegible, sensibilidad por graves, medios y agudos, BPM y fase del compás.
- **MIDI**: asigna cualquier control con «aprender».
- **Regulador de calidad**: baja el detalle de cada visual para mantener la fluidez.

## Descarga

1. Baja **[NEXUM-windows.zip](https://github.com/valentinomrtz/NEXUM/releases/download/windows-latest/NEXUM-windows.zip)** (se publica solo cada vez que el código pasa las pruebas).
2. Descomprímelo donde quieras y abre **NEXUM.exe**. No hace falta instalar nada.

Windows SmartScreen puede avisar de «editor desconocido» porque el programa no está firmado: *Más información → Ejecutar de todas formas*.

Para actualizar, ejecuta `actualizar.bat` desde una copia del repositorio: sincroniza el código, baja la última versión a `dist\NEXUM` y crea el acceso directo `NEXUM`.

Requisitos: Windows 10 u 11 y una gráfica con OpenGL 4.1 (cualquier NVIDIA, AMD o Intel de los últimos 10 años).

## Primeros pasos

1. Pon música en el ordenador.
2. Abre NEXUM. En **Fuente de audio** (abajo), *Automática* busca sola la salida en la que suena música.
3. Elige un estilo (House, Techno…) o deja el piloto automático.
4. Conecta el proyector y pulsa **Abrir salida** (tecla **F**): la imagen sale a pantalla completa en el otro monitor. **F11** pone la ventana de control a pantalla completa.

## Conectarlo con tu programa de DJ

NEXUM oye la mezcla de Windows (*loopback*). Funciona sin configurar nada con Spotify, YouTube o cualquier programa que use el sonido normal de Windows.

Los programas de DJ suelen usar la tarjeta en **modo exclusivo** o **ASIO**. Entonces su sonido no pasa por la mezcla de Windows y nadie más puede oírlo. NEXUM lo detecta y muestra **TARJETA OCUPADA** en ámbar. Mientras tanto escucha otra salida que tenga música, y se conecta sola a tu tarjeta en cuanto queda libre, sin reiniciar.

Para que la oiga:

- **Traktor**: *Preferences → Audio Setup → Audio Device* → elige la misma tarjeta con **WASAPI (Shared)** o *Windows Audio*, no *Exclusive* ni ASIO.
- **rekordbox / Serato**: en los ajustes de audio, usa la salida de Windows en modo compartido en vez de ASIO, si tu controladora lo permite.
- **Si no se puede cambiar**: conecta la salida **REC** o **BOOTH** de la controladora o del mezclador a una entrada de línea del ordenador y elígela en *Fuente de audio → Entradas*.

Algunas personas notan algo más de latencia en modo compartido: pruébalo antes de la fiesta. Si la controladora tiene 4 canales, NEXUM escucha el máster (1/2) e ignora la escucha por auriculares (3/4).

## Metamorfosis: tus caras

El visual *Metamorfosis* funde unas caras en otras muy despacio, con deformación líquida y color psicodélico de la paleta. Usa fotos tuyas que **nunca se suben a GitHub ni van dentro del programa**: se leen de `%LOCALAPPDATA%\NEXUM\caras`. Sin fotos muestra formas abstractas.

Para prepararlas (hace falta la copia del repositorio con Python):

```powershell
.venv\Scripts\python -m pip install "opencv-python-headless<5"
.venv\Scripts\python tools\make_faces.py mis-fotos.zip        # o una carpeta
```

Detecta cada cara (también inclinadas), separa en archivos distintos las fotos con varias personas, descarta las caras pequeñas del fondo y las alinea por los ojos para que el morphing encaje. Revisa `_revision.jpg` en esa carpeta. Si alguna foto no se detecta, indica los ojos a mano: `--eyes "Nombre=x1,y1,x2,y2"` (píxeles de la foto). Mandos: ritmo del cambio, derretir, psicodelia, estelas y espejo.

## Proyector

- **Abrir salida** (F) la abre en el monitor que no tiene la ventana de control. El monitor se cambia en la página *Proyector*.
- *Proyector → Esquinas*: arrastra las cuatro esquinas para encajar la imagen en la pared. **O** muestra una rejilla de prueba.
- **M** activa el modo proyector: más color y contraste para paredes que no son blancas.
- Si se desconecta el proyector, la salida se cierra; al volver a conectarlo se abre sola.
- Los destellos están limitados a 3 por segundo por seguridad (fotosensibilidad).

## Atajos

| Tecla | Qué hace |
|---|---|
| 1 … 9, 0 · Mayús + 1 … 0 | Lanzar visual |
| F1 … F8 | Estilo |
| Q W E R | Presets del visual |
| K / L | Paleta anterior / siguiente |
| T | Siguiente transición |
| Intro | Siguiente visual |
| A | Piloto automático |
| H | Mantener el visual actual |
| Espacio | Marcar el tempo (TAP) |
| Retroceso | «Es el 1»: marca el primer golpe del compás |
| ← / → | Retrasar o adelantar el pulso |
| Z X C V N | Efectos momentáneos (mientras se pulsan) |
| S | Fuente de audio |
| + / − | Sensibilidad general |
| ↑ / ↓ | Máster |
| F | Abrir o cerrar la salida a pantalla completa |
| F11 | Ventana de control a pantalla completa |
| B · G · P | Negro · Congelar · Reiniciar |
| M · O | Modo proyector · Rejilla de prueba |
| Ctrl + S | Guardar el look |
| Esc · F12 · Ctrl + Q | Cerrar o salir de pantalla completa · Atajos · Salir |

## Si algo falla

- **No se mueve nada**: abre *Fuente de audio*. La salida cuya barra se mueve es la que tiene la música.
- **TARJETA OCUPADA**: ver [Conectarlo con tu programa de DJ](#conectarlo-con-tu-programa-de-dj).
- **Va lento**: en *Ajustes* baja la resolución o la calidad. Las cifras de arriba a la derecha dicen fps y milisegundos por fotograma.
- **Registro de errores**: `%LOCALAPPDATA%\NEXUM\nexum.log`. Ahí también se guardan los ajustes (si venías de *VJ Visuals*, se copian solos).

## Desarrollo

Hace falta **Python 3.10 a 3.12**: `python-rtmidi` aún no tiene paquete para 3.13 o posterior.

```powershell
git clone https://github.com/valentinomrtz/NEXUM.git
cd NEXUM
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt pytest pyinstaller
.venv\Scripts\python main.py
```

Opciones: `--demo` (pista de prueba), `--windowed`, `--monitor N`, `--res 1080p`, `--list-audio`, `--self-check`, `--smoke-test N`, `--audio-test`.

- Pruebas: `python -m pytest tests` (`test_audio.py` tarda un par de minutos).
- Escuchar en consola qué oye el programa: `python tools/listen.py --list` y `--source N`.
- Render sin ventana de un visual: `python tools/render.py skull --at 11,18.3 --projector`.
- Iconos y logo a partir de `brand/NexumLogo.png`: `python tools/make_brand.py`.
- Caras para *Metamorfosis*: `python tools/make_faces.py fotos.zip`.
- `.exe`: `pyinstaller packaging.spec` → `dist\NEXUM\NEXUM.exe`. El CI de GitHub lo compila, lo prueba en Windows con una tarjeta de sonido virtual y publica la Release `windows-latest`.

### Arquitectura

| Ruta | Qué es |
|---|---|
| `main.py`, `nexum/app.py` | Arranque y bucle principal |
| `nexum/audio/` | Captura de fuentes (`capture`), análisis de ritmo (`analyzer`), sensibilidad (`tone`) |
| `nexum/core/` | Motor de render: `engine`, `gfx`, `post`, `fx`, `transitions`, `scene` |
| `nexum/scenes/` + `nexum/shaders/` | Un visual por archivo; se descubren solos. Leer [docs/SCENES.md](docs/SCENES.md) antes de tocar uno |
| `nexum/ui/` | Interfaz; `strings.py` tiene los textos en español e inglés |
| `nexum/output.py` | Ventana del proyector, corrección de esquinas y regulador de calidad |
| `nexum/autopilot.py`, `genres.py`, `midi.py`, `project.py` | Piloto, estilos, MIDI y ajustes guardados |
| `brand/` | Logo, icono del `.exe` |
| `web/` | Prototipo antiguo en el navegador |
