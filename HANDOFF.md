# HANDOFF: NEXUM (antes VJ Visuals 2.0)

Documento para continuar el proyecto desde Claude Code (CLI) en el PC del usuario (Windows).
Responder siempre en **español**.

- **Repo:** https://github.com/valentinomrtz/NEXUM (público)
- **Rama:** `claude/audio-realtime-analyzer-sk0kfk`
- **Release:** `windows-latest`, la publica sola el CI en cada push que pase las pruebas

## 1. Qué quiere el usuario

1. Programa de visuales **totalmente profesional** (nivel Resolume / Visualz) que sustituye al antiguo de pygame, con modelos 3D complejos y bonitos.
2. **Escucha el sonido del propio PC** mientras él pincha con una controladora. Pincha house, techno, hard trance e industrial: quiere presets acordes.
3. Se usará con un **proyector sobre una pared**: colores saturados, formas grandes, mucho contraste.
4. Poder **elegir la fuente de audio** y ajustar la **sensibilidad a graves, medios y agudos**.
5. **Mínimo 60 fps**.
6. `.exe` listo para usar en una carpeta de su PC (su carpeta de usuario), publicado como Release (autorizado por él).
7. **NUEVO, prioridad 1:** si la fuente de audio está ocupada (su **Traktor Kontrol S2 MK3**), el programa debe poder conectarse y no dar error. Ver sección 4.
8. Al terminar, **reescribir el README**.

## 2. Estado actual

### Sesión del 27-12-2026 en el PC del usuario (Windows 11, Intel Iris Xe, pantalla 2880×1800 al 200 %)
- **Nombre nuevo: NEXUM.** Paquete `nexum/`, `NEXUM.exe`, `NEXUM-windows.zip`, repo `valentinomrtz/NEXUM`. Logo en `brand/NexumLogo.png`; `tools/make_brand.py` genera `brand/nexum.ico` (exe) y `nexum/assets/brand.npz` (icono de ventanas, marca de la cabecera y logo de la pantalla de carga, sin Pillow).
- **F11**: ventana de control a pantalla completa sin bordes (F sigue siendo la salida). Probado aquí.
- **Sección 4, pasos 1 y 2 hechos**: estado `busy` en `capture.py` (`AudioInput.busy`, reintento cada 2 s, escucha otra salida mientras tanto, se pasa sola al liberarse), cartel ámbar "TARJETA OCUPADA" y guía de Traktor en la lista de fuentes. Prueba `test_busy_source` con dispositivo falso. **No probado aún con Traktor en exclusivo de verdad**: el usuario no tenía la controladora; se puede reproducir poniendo Traktor en *WASAPI Exclusive* sobre los altavoces Realtek.
- En este PC: self-check OK, 40/40 `test_app`, `test_audio` OK salvo `test_cpu`, que queda justo en el límite (1,5 ms por fotograma; el reloj de hilo de Windows tiene 15,6 ms de resolución). Falla igual sin los cambios.
- Arreglado: los rótulos de sensibilidad se pisaban en ventanas estrechas.
- **Rendimiento (sin medir en serio)**: con la Iris Xe la interfaz marcó 12-40 fps con el regulador bajando al 35-50 %. Falta la medida del punto 5.2.
- Arreglado: `packaging.spec` excluía Pillow pero el self-check lo exige (miniaturas): el `.exe` habría fallado en el CI. Pillow está ahora en `requirements.txt` y dentro del `.exe`.
- **Visual 21, `faces` (Metamorfosis), 28-12-2026**: morphing lento y psicodélico entre caras alineadas por los ojos. Las fotos son de personas reales y privadas: están en `%LOCALAPPDATA%\NEXUM\caras` (21 caras sacadas de `caras-originales.zip`, que está en `.gitignore`). **No subirlas nunca al repo público.** `tools/make_faces.py` las prepara (OpenCV 4 solo en desarrollo; si no encuentra bien los ojos de una foto, se le indican con `--eyes "archivo=x1,y1,x2,y2"`). Sin fotos usa espirales abstractas (así pasa en el CI). 7 ms por fotograma a 1080p en la Iris Xe. En los estilos house, melodic y ambient.
- Pedido y **no hecho**: vídeos de Pocoyó/Pato/Elly bailando. Rechazado por derechos de autor (Zinkia) en un repo y una Release públicos. Ofrecido en su lugar un visual "Vídeo" que reproduzca clips locales del usuario, sin subirlos: pendiente de su respuesta.
- Entorno local: `.venv312` creado con `uv` (no hay Python 3.12 instalado en el sistema).


### Publicado (commit `22db1f6`)
Versión **previa**: 5 visuales, una ventana y un panel con fuente de audio, sensibilidad y rendimiento. En el Windows del CI, con tarjeta de sonido virtual, oyó un ritmo de 126 BPM y midió 126,0.

### En la rama, sin publicar (el commit que añade este archivo, marcado `[skip ci]`)
La **aplicación completa**. Comprobado en Linux, con OpenGL por software:

| Qué | Resultado |
|---|---|
| `main.py --self-check` | OK, 20 visuales y 213 shaders |
| `main.py --smoke-test 3 --demo` | OK en los 20 visuales |
| `tests/test_app.py` | 40 de 40 |
| `tests/test_audio.py` | OK (tarda 1-2 min) |

Lo que hay hecho:
- **20 visuales:** ferrofluid, chrome, medusa, reactor, corridor, monoliths, cymatics, morph, attractor, temple, crystal, singularity, skull, serpent, bloom, foundry, lasers, mirrorball, bunker, horizon.
- **Efectos (20) y transiciones (13):** terminados y medidos.
- **Audio:** captura, análisis (BPM, bombo, caja, platos, subidas, drops) y sensibilidad por bandas.
- **Interfaz:** ventana de control, salida aparte para el proyector, géneros, piloto automático, MIDI, teclado, corrección de esquinas y regulador de calidad.

**Sin verificar en ningún sitio:** la aplicación completa en Windows, el rendimiento en una gráfica real, un controlador MIDI físico, una controladora real como fuente de audio y el proyector.

## 3. Puesta en marcha en el PC

Hace falta **Python 3.12** (`python-rtmidi` no tiene paquete para 3.13 o posterior; en este PC había 3.14).

```powershell
cd $HOME\VJ_Visuals_Generator   # carpeta local; el repo ahora se llama NEXUM
git fetch origin; git switch claude/audio-realtime-analyzer-sk0kfk; git pull
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt pytest pillow pyinstaller
.venv\Scripts\python main.py --self-check     # resultado en self-check.txt
.venv\Scripts\python main.py --list-audio
.venv\Scripts\python main.py
```

Otras opciones: `--demo`, `--windowed`, `--monitor N`, `--res 1080p`, `--smoke-test N`, `--audio-test`.
Diagnóstico de audio en consola: `python tools/listen.py --list` y `--source N`.
Registro de errores: `%LOCALAPPDATA%\NEXUM\nexum.log` (la carpeta antigua `VJVisuals` se copia sola la primera vez).

## 4. PRIORIDAD 1: fuente ocupada (Traktor Kontrol S2 MK3)

### Por qué falla
Windows devuelve `0x8889000a` (`AUDCLNT_E_DEVICE_IN_USE`) porque otro programa tiene la tarjeta en **modo exclusivo**. Native Instruments recomienda justo eso para la S2 MK3: *WASAPI (Exclusive)*. [Artículo de NI](https://support.native-instruments.com/support/solutions/articles/69000879421-i-cannot-find-the-asio-driver-for-my-traktor-kontrol-s2-mk3-s4-mk3-s3-windows-)

**Límite real, no prometer lo contrario:** mientras Traktor tenga la tarjeta en exclusivo (o use ASIO), su audio no pasa por el mezclador de Windows y el loopback no puede capturarlo. Reintentar no lo arregla. La captura por proceso (`ActivateAudioInterfaceAsync`) tampoco parece servir, aunque eso no lo confirma ninguna fuente consultada; se puede probar en 10 minutos en este PC. [Loopback en Microsoft](https://learn.microsoft.com/en-us/windows/win32/coreaudio/loopback-recording)

"Conectarse sin error" significa, por tanto: **nunca mostrar un fallo muerto, reaccionar siempre a la música por otra vía y engancharse solo cuando la tarjeta quede libre.**

### Qué implementar, en este orden

1. **Estado "ocupada" en vez de error** (`audio/capture.py`, `ui/shell.py`).
   - Marcar `0x8889000a` como estado propio (`busy`), en ámbar, no en rojo.
   - Que la fuente siga siendo seleccionable. Si se elige, mantenerla como preferida y reintentar en segundo plano cada 2 s.
   - Mientras tanto, seguir escuchando la mejor alternativa con señal y decirlo: "S2 MK3 ocupada por Traktor, usando X".
   - Al liberarse, pasar a ella sola.
2. **Guía de un clic** al detectar una fuente ocupada:
   *Traktor → Preferences → Audio Setup → Audio Device → S2 MK3 **(WASAPI, Shared)***.
   Es la solución más directa: con modo compartido el loopback ya funciona. Avisar de que algún usuario nota más latencia, y de que hay que probarlo antes de la fiesta.
3. **Sincronía por MIDI Clock**, que funciona aunque la tarjeta esté en exclusivo.
   - Traktor: *Preferences → External Sync → EXT → Enable MIDI Clock*, y Play en el Master Clock ([NI](https://support.native-instruments.com/support/solutions/articles/69000879496-how-to-send-a-midi-clock-sync-signal-in-traktor)).
   - Necesita un puerto MIDI virtual (loopMIDI o LoopBe).
   - En el programa: leer `0xF8` (24 por negra), `0xFA`, `0xFB` y `0xFC` con `python-rtmidi` (ojo: ignora el clock por defecto, hay que llamar a `ignore_types(timing=False)`), y alimentar BPM y fase del `AudioFrame`.
   - Sin audio solo hay tempo, no graves ni agudos: generar envolventes sintéticas de bombo y platos a partir del compás.
   - Combinar con el micrófono si está disponible: MIDI para el pulso, micro para el espectro.
4. **Audio completo por la emisión interna de Traktor** (experimental, muy prometedor).
   - Traktor puede emitir su máster a un servidor Icecast en `localhost:8000` (*Preferences → Broadcasting*). Al salir de dentro de Traktor, no debería depender del modo de la tarjeta.
   - Montar un receptor Icecast mínimo dentro del programa, solo en `127.0.0.1`, y decodificar Ogg Vorbis en continuo (valorar `miniaudio`).
   - Por comprobar: formato exacto, latencia y si hay que compensarla con la fase del MIDI Clock.
5. **Entradas como alternativa cómoda:** micrófono del portátil o salida Booth/REC por cable a una entrada de línea. Hoy se pueden elegir a mano; Automático no las usa. Ofrecerlas con un clic si no hay salida con señal, sin activar el micro sin permiso.

### Cómo darlo por bueno
- [ ] Traktor en exclusivo, S2 MK3 elegida: sin error rojo, sin cierres y los visuales siguen el pulso (MIDI Clock, emisión o micro).
- [ ] Cambiar Traktor a compartido **sin reiniciar el programa**: se conecta solo en menos de 5 s.
- [ ] Desenchufar y enchufar la controladora: se recupera sola.
- [ ] La escucha por auriculares (canales 3/4) no mueve los visuales.
- [ ] Prueba automática con un dispositivo falso que devuelva `0x8889000a` y luego se libere (el CI ya reproduce una tarjeta ocupada con VB-CABLE).

## 5. Resto del trabajo pendiente, en orden

1. **Probar la aplicación completa en este PC** con Spotify: fuente, sensibilidad, segunda ventana, miniaturas, géneros y teclado.
2. **60 fps reales.** Medir los 20 visuales a 1080p y anotar gráfica, ms y calidad elegida.
   - El regulador está en `output.py` (`Governor`); baja la resolución de cada visual por separado.
   - Bajar la resolución **no** ayuda con la geometría ni las partículas. Vigilar ferrofluid, morph, cymatics, attractor, bloom, serpent, monoliths y mirrorball.
   - Durante una transición se dibujan dos visuales a la vez: es el peor caso.
3. **Revisión artística.** Los agentes de estos visuales se cortaron por límite de uso antes de su revisión final: chrome, medusa, ferrofluid, reactor, corridor, monoliths, cymatics, morph, attractor, skull, serpent, bloom, foundry, lasers, mirrorball y bunker. Se ven bien en una captura, pero falta comprobar movimiento, drop, 3 paletas y `--projector`.
4. **Fallos conocidos del núcleo:**
   - `Engine.resize` deja un `GL_INVALID_OPERATION` inofensivo: enlazar otro framebuffer antes de liberar.
   - `post/dof.frag` deja grano en siluetas brillantes.
   - `PostSettings.strobe` no pasa por el límite de 3 destellos por segundo; el efecto `strobe` sí. **Mantener ese límite** por fotosensibilidad.
   - `docs/SCENES.md` no dice que `noise` y `hash*` necesitan `#include "common/noise.glsl"`.
5. **Miniaturas:** `python tools/make_thumbnails.py` (faltan 18 de 20).
6. **Prueba larga:** al menos 1 hora con piloto automático, vigilando memoria y fps.
7. **Publicar:** hacer push sin `[skip ci]`, comprobar que el CI pasa y que la Release se actualiza.
   - `LEEME.txt` se copia dentro del zip (hecho, actualizado a NEXUM).
   - El paso `--audio-test` del CI aún no se ha ejecutado con la aplicación nueva.
8. **README en español:** capturas, descarga, uso, conexión con Traktor, rekordbox y Serato, proyector, atajos y arquitectura.
9. Preguntar qué hacer con `web/`, el prototipo antiguo. No borrarlo sin permiso.

## 6. Mapa del código

| Ruta | Qué es |
|---|---|
| `main.py`, `nexum/app.py` | Arranque y bucle principal |
| `nexum/audio/` | `capture` (fuentes), `analyzer`, `tone` (sensibilidad), `selftest` |
| `nexum/core/` | Motor: `engine`, `gfx`, `post`, `fx`, `transitions`, `scene` |
| `nexum/scenes/` + `shaders/scenes/` | Un visual por archivo; se descubren solos |
| `nexum/ui/` | Interfaz (`strings.py` contiene los textos en español e inglés) |
| `output.py`, `autopilot.py`, `genres.py`, `midi.py`, `project.py` | Proyector y calidad, piloto, géneros, MIDI, ajustes |
| `docs/SCENES.md` | **Leer antes de tocar un visual** |
| `tools/render.py` | Render sin ventana: `python tools/render.py skull --at 11,18.3 --projector`. |
| `packaging.spec`, `.github/workflows/` | Empaquetado y Release |
| `actualizar.bat` | Sincroniza la carpeta y baja el último `.exe` |

La previa sigue en el historial: `git show 22db1f6:nexum/panel.py`.

## 7. Trampas ya pagadas

- **soundcard + COM:** nunca importar `soundcard` directamente. Usar `capture._sc()`; si el hilo ya tiene COM iniciado, la importación falla y el programa se queda sordo en Windows.
- Cada hilo que toque WASAPI necesita su propio `with _Com():`.
- Buscar dispositivos por **id exacto**, nunca por nombre.
- `soundcard` 0.4.6 como mínimo.
- Usar `engine.gfx.collect()`, no `ctx.gc()`: cerraba el programa al rato.
- fps: promediar el tiempo de fotograma e invertir; promediar `1/dt` infla el número.
- PyInstaller necesita la raíz del proyecto en `sys.path` para encontrar los visuales (ya está en `packaging.spec`).

## 8. Normas

- Trabajar y subir solo a esta rama. **No abrir pull request** salvo que lo pida.
- El repo es público: no subir claves, correo ni datos personales.
- No publicar una versión sin haberla abierto en este PC.
- Decir claramente qué está probado y qué no.

## 9. Mensaje para empezar

> Lee HANDOFF.md entero. Empieza por la sección 4 (Traktor S2 MK3 ocupada) y pruébala conmigo en este PC. Después sigue la sección 5 en orden hasta publicar la versión completa y reescribir el README.
