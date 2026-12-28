"""All UI text. ES is the reference; EN may lag behind and falls back to ES.
`Tr.t(key)` for interface text, `Tr.name(label)` for names that come from
scenes, params, categories and effects (written in English in the code)."""

ES = {
    # navigation and status
    "live": "Directo", "projector": "Proyector", "midi": "MIDI", "settings": "Ajustes",
    "loading": "Preparando los visuales", "on_air": "EN VIVO", "next_up": "SIGUIENTE",
    "no_projector": "Sin proyector", "output_on": "Proyectando", "close_ask": "¿Cerrar salida?", "output_off": "Abrir salida",
    "preview": "Vista previa", "blackout_on": "NEGRO", "frozen": "CONGELADO", "fps": "fps", "quality": "Calidad",
    "help": "Atajos de teclado",
    # now / next / autopilot
    "now": "Ahora", "next": "Siguiente", "bars_of": "{a} de {b} compases", "autopilot": "Piloto automático",
    "autopilot_off": "Tú eliges cada visual", "hold": "Mantener", "change_every": "Cambiar cada (compases)",
    "auto": "Auto", "motion": "Movimiento", "auto_fx": "Efectos auto", "transition": "Transición",
    "length_beats": "Duración (tiempos)", "cut": "Corte",
    "state_silence": "Silencio", "state_breakdown": "Pausa", "state_groove": "Groove", "state_buildup": "Subida",
    "state_drop": "Drop",
    # genres, presets, clips
    "style": "Estilo", "presets": "Presets", "my_looks": "Mis looks", "look_save": "Guardar look",
    "no_looks": "Guarda aquí tus combinaciones de visual, colores y efectos.", "overwrite": "Sobrescribir con lo actual",
    "delete": "Eliminar", "rename": "Renombrar", "visuals": "Visuales", "set_next": "Poner como siguiente",
    "exclude": "Excluir del piloto", "include": "Incluir en el piloto", "broken": "No disponible en este equipo",
    "calm": "Tranquilo", "medium": "Medio", "intense": "Intenso",
    # inspector
    "knobs": "Mandos", "palette": "Colores", "look": "Imagen", "effects": "Efectos", "fx_sync": "Al ritmo",
    "fx_clear": "Quitar", "speed": "Velocidad", "intensity": "Reacción", "exposure": "Brillo", "contrast": "Contraste",
    "saturation": "Color", "bloom": "Resplandor", "aberration": "Lente", "vignette": "Viñeta", "grain": "Grano",
    "master": "Máster", "reset": "Restablecer",
    # transport
    "tap": "TAP", "resync": "Es el 1", "nudge_minus": "Tempo atrás", "nudge_plus": "Tempo adelante", "bpm": "BPM",
    "bpm_lock": "Fijar BPM", "bpm_unlock": "Soltar BPM", "bpm_double": "Doblar", "bpm_half": "Mitad",
    "offset": "Adelanto de la imagen", "beat": "Compás", "phrase": "Frase", "blackout": "Negro", "freeze": "Congelar",
    "panic": "Reiniciar", "panic_done": "Todo en orden: efectos fuera e imagen por defecto",
    "source": "Fuente de audio", "source_auto": "Automática", "source_auto_note": "recomendada",
    "source_demo": "Pista de demostración", "source_demo_note": "sin audio real", "outputs": "Lo que suena en el ordenador",
    "inputs": "Entradas (micro, línea)", "searching": "Buscando música…", "listening": "Escuchando",
    "no_signal": "SIN SEÑAL", "no_signal_help": "No llega música. Dale al play y comprueba la fuente. Si tu programa de DJ "
    "usa ASIO o modo exclusivo, cámbialo a WASAPI compartido o conecta la salida REC/BOOTH a una entrada de línea.",
    "exclusive": "Otro programa tiene la tarjeta de sonido en exclusiva (ASIO). Cámbialo a WASAPI compartido, o conecta "
    "la salida REC/BOOTH a una entrada de línea y elígela aquí.",
    "choose_source": "Elegir fuente", "use_demo": "Usar demo", "sensitivity": "Sensibilidad a la música",
    "tone_overall": "General", "tone_bass": "Graves", "tone_mid": "Medios", "tone_high": "Agudos",
    "tip_source": "Elige aquí de dónde escucha la música.", "searching_devices": "Buscando dispositivos…",
    "source_none": "No hay ninguna salida de sonido en este equipo", "source_error": "El sistema de audio no responde",
    "source_busy": "ocupado", "default": "predeterminado",
    "busy_title": "TARJETA OCUPADA", "busy_short": "{dev} ocupada",
    "busy_using": "{dev} la tiene otro programa en modo exclusivo. Mientras tanto escucho {other}; me conecto a {dev} en cuanto quede libre.",
    "busy_waiting": "{dev} la tiene otro programa en modo exclusivo y no suena nada más. Me conecto sola en cuanto quede libre.",
    "busy_fix": "Cómo liberarla",
    "busy_guide": "Traktor: Preferences → Audio Setup → Audio Device → elige la misma tarjeta con «WASAPI (Shared)» o «Windows Audio», "
    "no «Exclusive» ni ASIO. Con modo compartido el programa la oye sin cerrar nada y se conecta solo en unos segundos. "
    "Algunos notan algo más de latencia en compartido: pruébalo antes de la fiesta. Si no puedes cambiarlo, conecta la "
    "salida REC/BOOTH a una entrada de línea y elígela abajo.",
    "source_hint": "Elige la salida cuya barra se mueve con tu música. Si ninguna se mueve, tu programa de DJ está usando ASIO: cámbialo a WASAPI compartido, o conecta la salida REC/BOOTH a una entrada de línea.",
    "tip_tone_overall": "Cuánto reaccionan los visuales a toda la música. Doble clic: normal.",
    "tip_tone_bass": "Cuánto reaccionan al bombo y al bajo. Doble clic: normal.",
    "tip_tone_mid": "Cuánto reaccionan a voces, sintes y caja. Doble clic: normal.",
    "tip_tone_high": "Cuánto reaccionan a platos y hi-hats. Doble clic: normal.",
    "tip_perf": "{gpu}. Imagen {w}×{h} al {q} % de detalle, {ms} ms por fotograma. Clic: ajustes.",
    "audio": "Audio",
    # tooltips
    "tip_genre": "Cambia el estilo completo: visuales, colores, transiciones y efectos.",
    "tip_next": "Pasa ya al siguiente visual.", "tip_hold": "Se queda en este visual hasta que lo sueltes.",
    "tip_tap": "Pulsa al ritmo para marcar el tempo.", "tip_resync": "Púlsalo justo en el primer golpe del compás.",
    "tip_blackout": "Funde el proyector a negro.", "tip_freeze": "Detiene la imagen tal como está.",
    "tip_panic": "Quita efectos, negro y congelado, y vuelve a la imagen del estilo.",
    "tip_autopilot": "Elige visuales, colores y efectos escuchando la música.",
    "tip_fx": "Clic para activar o quitar, arrastra para la cantidad.",
    "tip_fx_hold": "Mantén pulsado. Arrastra para la cantidad.",
    "tip_sync": "Los efectos laten con el bombo.",
    # context menu / midi
    "midi_learn": "Asignar MIDI", "midi_forget": "Quitar MIDI", "midi_waiting": "Mueve un mando o pulsa un pad…",
    "cancel": "Cancelar", "default_value": "Valor inicial",
    "midi_none": "No hay ningún controlador MIDI conectado", "midi_devices": "Controladores",
    "midi_busy": "ocupado por otro programa", "midi_ready": "conectado", "midi_maps": "Asignaciones",
    "midi_empty": "Todavía no hay asignaciones. Haz clic derecho en cualquier mando, botón, visual o efecto y elige «Asignar MIDI».",
    "midi_note": "En Windows, el programa de DJ suele quedarse con la controladora de DJ en exclusiva, y entonces no aparece "
    "aquí o sale como ocupada. Lo ideal es un segundo controlador pequeño (nanoKONTROL, Launchpad, MIDImix…) solo para los visuales.",
    "midi_missing": "El módulo MIDI no está disponible en este equipo. Todo lo demás funciona igual.",
    "takeover": "Toma suave", "takeover_help": "Un mando no salta: actúa cuando alcanza el valor que hay en pantalla.",
    "connected": "Conectado",
    # projector page
    "step_connect": "Conecta y abre la salida", "step_connect_help": "Pon Windows en «Extender» (Win + P). El programa usa el "
    "segundo monitor en cuanto aparece.",
    "step_shape": "Encaja la imagen en la pared", "step_shape_help": "Arrastra las esquinas hasta que la rejilla quede recta. "
    "Con una esquina elegida, las flechas la mueven un píxel.",
    "step_wall": "Compensa el color de la pared", "step_wall_help": "Elige el tono más parecido a tu pared.",
    "step_light": "Ajusta con la luz de la sala",
    "projector_mode": "Modo proyector", "projector_mode_help": "Sube los medios tonos, satura los colores y limpia los negros "
    "para que la imagen aguante en una pared.",
    "test_grid": "Rejilla de ajuste", "corners_reset": "Restablecer esquinas", "flip_x": "Espejo horizontal",
    "flip_y": "Voltear vertical", "feather": "Bordes suaves", "monitor": "Monitor", "this_screen": "esta pantalla",
    "amount": "Cantidad", "gamma": "Tonos medios", "crush": "Limpiar negros", "wall_custom": "Otro color",
    "wall_white": "Blanca", "wall_cream": "Crema", "wall_grey": "Gris", "wall_yellow": "Amarilla", "wall_blue": "Azulada",
    "wall_brick": "Ladrillo", "close_output": "Cerrar salida", "flip": "Proyección trasera o de techo",
    # settings
    "performance": "Rendimiento", "resolution": "Resolución", "match_output": "Del proyector", "frame_rate": "Fotogramas por segundo",
    "auto_quality": "Calidad automática", "auto_quality_help": "Baja la resolución interna antes de perder fluidez, para no "
    "quitarle potencia al programa de DJ.", "max_quality": "Calidad máxima", "gpu": "Tarjeta gráfica",
    "gpu_slow": "Los visuales se están dibujando con la gráfica integrada o sin aceleración. En Windows: Configuración > "
    "Sistema > Pantalla > Gráficos, añade este programa y elige «Alto rendimiento».",
    "interface": "Interfaz", "ui_size": "Tamaño", "language": "Idioma", "auto_open": "Abrir el proyector al conectarlo",
    "config_folder": "Ajustes y registro", "open_folder": "Abrir carpeta", "drop_flash": "Destello en los drops",
    "use_presets": "Usar presets del estilo", "auto_palettes": "Cambiar colores", "version": "Versión",
    # toasts
    "projector_found": "Proyector conectado", "projector_lost": "Se ha desconectado el proyector. Volverá a abrirse solo.",
    "projector_auto": "Modo proyector activado: más color y brillo para la pared (tecla M)",
    "res_lowered": "Resolución bajada a 720p para no perder fluidez", "output_failed": "No se ha podido abrir la salida", "look_saved": "Look guardado: {name}",
    "midi_bound": "MIDI asignado: {name}",
    # shortcut sheet
    "keys_scenes": "Visuales y estilos", "keys_play": "Tocar", "keys_output": "Imagen y salida", "key_scenes": "Lanzar visual",
    "key_genres": "Estilo", "key_presets": "Presets del estilo", "key_fx": "Efectos (mantener pulsado)",
    "transition_next": "Cambiar transición", "palette_next": "Colores siguientes", "palette_prev": "Colores anteriores",
    "key_tone": "Sensibilidad general", "key_nudge": "Retrasar o adelantar el pulso", "key_master": "Subir o bajar el máster", "output": "Pantalla completa",
    "key_window_full": "Ventana de control a pantalla completa",
    "key_close": "Cerrar o salir de pantalla completa", "quit": "Salir del programa", "space": "Espacio", "enter": "Intro",
    "backspace": "Retroceso", "shift": "Mayús",
}

EN = {
    "live": "Live", "projector": "Projector", "midi": "MIDI", "settings": "Settings", "loading": "Preparing the visuals",
    "on_air": "LIVE", "next_up": "NEXT", "no_projector": "No projector", "output_on": "Projecting", "close_ask": "Close output?", "output_off": "Open output",
    "preview": "Preview", "blackout_on": "BLACKOUT", "frozen": "FROZEN", "quality": "Quality", "help": "Keyboard shortcuts",
    "now": "Now", "next": "Next", "bars_of": "{a} of {b} bars", "autopilot": "Autopilot", "autopilot_off": "You choose every visual",
    "hold": "Hold", "change_every": "Change every (bars)", "motion": "Motion", "auto_fx": "Auto effects", "transition": "Transition",
    "length_beats": "Length (beats)", "cut": "Cut", "state_silence": "Silence", "state_breakdown": "Breakdown",
    "state_groove": "Groove", "state_buildup": "Build-up", "state_drop": "Drop", "style": "Style", "presets": "Presets",
    "my_looks": "My looks", "look_save": "Save look", "no_looks": "Save your own mixes of visual, colours and effects here.",
    "overwrite": "Overwrite with current", "delete": "Delete", "rename": "Rename", "visuals": "Visuals", "set_next": "Play next",
    "exclude": "Exclude from autopilot", "include": "Include in autopilot", "broken": "Not available on this computer",
    "calm": "Calm", "medium": "Medium", "intense": "Intense", "knobs": "Knobs", "palette": "Colours", "look": "Picture",
    "effects": "Effects", "fx_sync": "On beat", "fx_clear": "Clear", "speed": "Speed", "intensity": "Reaction",
    "exposure": "Brightness", "contrast": "Contrast", "saturation": "Colour", "bloom": "Glow", "aberration": "Lens",
    "vignette": "Vignette", "grain": "Grain", "master": "Master", "reset": "Reset", "resync": "It's 1",
    "nudge_minus": "Nudge back", "nudge_plus": "Nudge forward", "bpm_lock": "Lock BPM", "bpm_unlock": "Unlock BPM",
    "bpm_double": "Double", "bpm_half": "Half", "offset": "Picture lead time", "beat": "Bar", "phrase": "Phrase",
    "blackout": "Blackout", "freeze": "Freeze", "panic": "Reset", "panic_done": "All clear: effects off, default picture",
    "source": "Audio source", "source_auto": "Automatic", "source_auto_note": "recommended", "source_demo": "Demo track",
    "source_demo_note": "no real audio", "outputs": "What the computer is playing", "inputs": "Inputs (mic, line)",
    "searching": "Looking for music…", "listening": "Listening", "no_signal": "NO SIGNAL",
    "no_signal_help": "No music is arriving. Press play and check the source. If your DJ software uses ASIO or exclusive mode, "
    "switch it to shared WASAPI or feed the REC/BOOTH output into a line input.",
    "exclusive": "Another program holds the sound card exclusively (ASIO). Switch it to shared WASAPI, or feed the REC/BOOTH "
    "output into a line input and choose it here.",
    "choose_source": "Choose source", "use_demo": "Use demo", "sensitivity": "Sensitivity to the music",
    "tone_overall": "Overall", "tone_bass": "Bass", "tone_mid": "Mids", "tone_high": "Highs",
    "tip_source": "Choose where the music is heard from.", "searching_devices": "Looking for devices…",
    "source_none": "This computer has no sound output", "source_error": "The audio system does not answer",
    "source_busy": "busy", "default": "default",
    "busy_title": "SOUND CARD BUSY", "busy_short": "{dev} busy",
    "busy_using": "Another program holds {dev} in exclusive mode. Meanwhile listening to {other}; switching to {dev} as soon as it is free.",
    "busy_waiting": "Another program holds {dev} in exclusive mode and nothing else is playing. Connecting by itself as soon as it is free.",
    "busy_fix": "How to free it",
    "busy_guide": "Traktor: Preferences → Audio Setup → Audio Device → choose the same card with \"WASAPI (Shared)\" or \"Windows Audio\", "
    "not \"Exclusive\" or ASIO. In shared mode it is heard without closing anything and connects by itself in a few seconds. "
    "Some notice a little more latency in shared mode: try it before the gig. If you cannot change it, plug the REC/BOOTH "
    "out into a line input and pick that below.",
    "source_hint": "Pick the output whose bar moves with your music. If none does, your DJ software is using ASIO: switch it to shared WASAPI, or feed the REC/BOOTH output into a line input.",
    "tip_tone_overall": "How much the visuals react to all the music. Double click: normal.",
    "tip_tone_bass": "How much they react to kick and bass. Double click: normal.",
    "tip_tone_mid": "How much they react to vocals, synths and snare. Double click: normal.",
    "tip_tone_high": "How much they react to cymbals and hi-hats. Double click: normal.",
    "tip_perf": "{gpu}. {w}×{h} picture at {q} % detail, {ms} ms per frame. Click: settings.",
    "tip_genre": "Changes the whole style: visuals, colours, transitions and effects.",
    "tip_next": "Go to the next visual now.", "tip_hold": "Stay on this visual until released.", "tip_tap": "Tap along to set the tempo.",
    "tip_resync": "Press exactly on the first beat of the bar.", "tip_blackout": "Fades the projector to black.",
    "tip_freeze": "Stops the picture as it is.", "tip_panic": "Removes effects, blackout and freeze, back to the style's picture.",
    "tip_autopilot": "Chooses visuals, colours and effects by listening to the music.",
    "tip_fx": "Click to switch, drag for the amount.", "tip_fx_hold": "Hold down. Drag for the amount.",
    "tip_sync": "Effects pump with the kick.", "midi_learn": "Assign MIDI", "midi_forget": "Remove MIDI",
    "midi_waiting": "Move a knob or press a pad…", "cancel": "Cancel", "default_value": "Default value",
    "midi_none": "No MIDI controller connected", "midi_devices": "Controllers", "midi_busy": "held by another program",
    "midi_ready": "connected", "midi_maps": "Assignments",
    "midi_empty": "No assignments yet. Right-click any knob, button, visual or effect and choose “Assign MIDI”.",
    "midi_note": "On Windows, DJ software often holds the DJ controller exclusively, so it will be missing or busy here. A second "
    "small controller (nanoKONTROL, Launchpad, MIDImix…) just for the visuals is ideal.",
    "midi_missing": "The MIDI module is not available on this computer. Everything else works.",
    "takeover": "Soft takeover", "takeover_help": "Knobs never jump: they act once they reach the on-screen value.",
    "connected": "Connected", "step_connect": "Connect and open the output",
    "step_connect_help": "Set Windows to “Extend” (Win + P). The second monitor is used as soon as it appears.",
    "step_shape": "Fit the picture to the wall", "step_shape_help": "Drag the corners until the grid looks straight. "
    "With a corner selected, the arrow keys move it one pixel.",
    "step_wall": "Compensate the wall colour", "step_wall_help": "Pick the tone closest to your wall.",
    "step_light": "Adjust to the light in the room", "projector_mode": "Projector mode",
    "projector_mode_help": "Lifts midtones, saturates colours and cleans blacks so the picture holds up on a wall.",
    "test_grid": "Test grid", "corners_reset": "Reset corners", "flip_x": "Mirror horizontally", "flip_y": "Flip vertically",
    "feather": "Soft edges", "this_screen": "this screen", "amount": "Amount", "gamma": "Midtones", "crush": "Clean blacks",
    "wall_custom": "Other colour", "wall_white": "White", "wall_cream": "Cream", "wall_grey": "Grey", "wall_yellow": "Yellow",
    "wall_blue": "Bluish", "wall_brick": "Brick", "close_output": "Close output", "flip": "Rear or ceiling projection",
    "performance": "Performance", "resolution": "Resolution", "match_output": "Projector's", "frame_rate": "Frames per second",
    "auto_quality": "Automatic quality", "auto_quality_help": "Lowers the internal resolution before losing smoothness, so the "
    "DJ software keeps its power.", "max_quality": "Maximum quality", "gpu": "Graphics card",
    "gpu_slow": "The visuals are running on integrated graphics or without acceleration. On Windows: Settings > System > "
    "Display > Graphics, add this program and choose “High performance”.",
    "interface": "Interface", "ui_size": "Size", "language": "Language", "auto_open": "Open the projector when connected",
    "config_folder": "Settings and log", "open_folder": "Open folder", "drop_flash": "Flash on drops",
    "use_presets": "Use the style's presets", "auto_palettes": "Change colours", "version": "Version",
    "projector_found": "Projector connected", "projector_lost": "The projector was disconnected. It will reopen by itself.",
    "projector_auto": "Projector mode on: more colour and brightness for the wall (M key)",
    "res_lowered": "Resolution lowered to 720p to stay smooth", "output_failed": "The output could not be opened", "look_saved": "Look saved: {name}", "midi_bound": "MIDI assigned: {name}",
    "keys_scenes": "Visuals and styles", "keys_play": "Play", "keys_output": "Picture and output", "key_scenes": "Launch visual",
    "key_genres": "Style", "key_presets": "Style presets", "key_fx": "Effects (hold)", "transition_next": "Change transition",
    "palette_next": "Next colours", "palette_prev": "Previous colours", "key_tone": "Overall sensitivity", "key_nudge": "Nudge the beat back or forward",
    "key_master": "Master up or down", "output": "Full screen", "key_window_full": "Control window full screen", "key_close": "Close, or leave full screen", "quit": "Quit",
    "space": "Space", "enter": "Enter", "backspace": "Backspace", "shift": "Shift",
}

# names written in English in scenes, fx and transitions -> Spanish
NAMES_ES = {
    "Models": "Modelos 3D", "Liquid": "Líquido", "Particles": "Partículas", "Worlds": "Mundos", "Abstract": "Abstracto",
    # effects
    "Beat repeat": "Repetir", "Mirror": "Espejo", "Kaleidoscope": "Caleido", "Tunnel": "Túnel", "Neon outline": "Neón",
    "Trails": "Estelas", "Glitch": "Glitch", "Zoom punch": "Golpe", "Pixel melt": "Derretir", "Glass mosaic": "Mosaico", "Hue": "Tono",
    "Duotone": "Bitono", "Solarize": "Solarizar", "LED dots": "Puntos LED", "Light streaks": "Destellos", "RGB split": "RGB",
    "CRT": "Tubo CRT", "Invert flash": "Negativo", "Strobe": "Estrobo",
    # transitions
    "Crossfade": "Fundido", "Luma melt": "Fundir por luz", "Zoom blur": "Zoom", "Glitch cut": "Corte glitch", "Liquid": "Líquido",
    "Kaleido spin": "Giro caleido", "Particles": "Partículas", "Light burn": "Quemado", "Shutter": "Obturador",
    "Tile flip": "Losetas", "Cube": "Cubo", "Ink bleed": "Tinta", "Iris": "Iris",
    # visuals
    "Bunker": "Búnker", "Liquid Chrome": "Cromo líquido", "Hyperdrive": "Hipervelocidad", "Crystal": "Cristal",
    "Cymatics": "Cimática", "Ferrofluid": "Ferrofluido", "Foundry": "Fundición", "Horizon": "Horizonte",
    "Laser Cathedral": "Catedral láser", "Morphogenesis": "Morfogénesis", "Singularity": "Singularidad", "Metamorphosis": "Metamorfosis", "Skull": "Cráneo",
    "Fractal Temple": "Templo fractal", "Serpent": "Serpiente", "Monoliths": "Monolitos", "Mirror Ball": "Bola de espejos",
    "Mirrorball": "Bola de espejos", "Attractor": "Atractor", "Strange Attractor": "Atractor", "Bloom": "Floración",
    # scene knobs
    "Twist": "Torsión", "Chase": "Barrido", "Light rays": "Rayos", "Sculpture spin": "Giro", "Colour": "Color", "Mass": "Masa",
    "Split": "Separar", "Ripples": "Ondas", "Iridescence": "Irisado", "Backdrop": "Fondo", "Speed": "Velocidad",
    "Curves": "Curvas", "Light pulses": "Pulsos", "Haze": "Neblina", "Wetness": "Mojado", "Warp streaks": "Líneas",
    "Inner light": "Luz interior", "Dispersion": "Dispersión", "Fracture": "Fractura", "Shards": "Esquirlas",
    "Glass tint": "Tinte", "Spin": "Giro", "Complexity": "Detalle", "Bounce": "Rebote", "Grain size": "Grano",
    "Sparkle": "Brillo", "Camera tilt": "Inclinación", "Figure": "Figura", "Spikes": "Púas", "Density": "Densidad",
    "Magnetism": "Imán", "Droplets": "Gotas", "Sparks": "Chispas", "Molten heat": "Calor", "Smoke": "Humo",
    "Impact": "Impacto", "Warning beams": "Sirenas", "Height": "Altura", "Lines": "Líneas", "Sun": "Sol", "Beams": "Haces",
    "Spread": "Apertura", "Laser sheets": "Láminas", "Moving heads": "Focos", "Scan speed": "Escaneo", "Swim pulse": "Impulso",
    "Tentacles": "Tentáculos", "Bioluminescence": "Luz propia", "Sun rays": "Rayos", "Model": "Modelo",
    "Turbulence": "Turbulencia", "Particle size": "Tamaño", "Glow": "Brillo", "Zoom": "Zoom", "Gyro motion": "Giro",
    "Open shell": "Abrir", "Core power": "Núcleo", "Light strips": "Tiras led", "Gravity": "Gravedad", "Morph pace": "Ritmo del cambio", "Melt": "Derretir", "Psychedelia": "Psicodelia", "Disk spin": "Giro disco",
    "Disk size": "Disco", "Jet": "Chorro", "Nebula": "Nebulosa", "Tilt": "Inclinación", "Obsidian / chrome / gold": "Material",
    "Engraving": "Grabado", "Shatter": "Romper", "Jaw": "Mandíbula", "Halo": "Halo", "Morph": "Forma",
    "Glowing veins": "Vetas", "Light shafts": "Haces", "Fog": "Niebla", "Rose window": "Rosetón", "Light spots": "Reflejos", "Ribbons": "Cintas", "Tile waves": "Olas",
    "Pattern (0 = auto)": "Patrón", "Kick impact": "Impacto", "Lit blocks": "Bloques", "Light orb": "Esfera", "Tilting tops": "Inclinar",
    "Raised scales": "Escamas", "Open": "Abrir", "Petal width": "Pétalos", "Ripple": "Ondas", "Veins": "Vetas", "Pollen": "Polen", "Knot tightness": "Nudo", "Distance": "Distancia", "Depth of field": "Enfoque", "Form": "Forma", "Thread": "Hilo", "Flight speed": "Vuelo",
}


class Tr:
    def __init__(self, project):
        self.project = project

    def t(self, key, **fmt):
        s = EN.get(key) if self.project["lang"] == "en" else None
        s = s or ES.get(key, key)
        return s.format(**fmt) if fmt else s

    def name(self, label):
        return label if self.project["lang"] == "en" else NAMES_ES.get(label, label)
