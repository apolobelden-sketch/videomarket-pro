# CEREBRO · Conector "Hugging Face Spaces" (Ediciones Guizar)
# Herramientas gratis con tarjeta gráfica NVIDIA (ZeroGPU) usando la puerta pública de cada Space (gradio_client).
# Uso (en un cuaderno de Kaggle sin GPU, o cualquier Python con internet):
#   src = urllib.request.urlopen(RAW + "conectores/huggingface/hf_spaces.py").read().decode(); exec(src)
#   voz_clonada("Hola niños", "referencia.wav")  -> ruta de un .wav
# La llave HF_TOKEN se toma de la variable de entorno (la pone la función "kaggle" en cuadernos privados). NUNCA escribirla aquí.
# Sin llave: cuota muy corta (≈3 usos al día). Con llave gratis: mucha más.
# Estado de cada herramienta (probado 2026-11-29 desde Kaggle, sin llave):
#   voz_clonada (F5 y Chatterbox) ......... FUNCIONA (4-9 s)
#   quitar_fondo (BRIA RMBG 2.0) ........... FUNCIONA (11 s)
#   imagen_a_video (Wan 2.2) ............... FUNCIONA (41 s, prueba anterior)
#   musica, cancion, efecto_sonido, sonido_para_video, mejorar_imagen, editar_personaje: puerta leída OK,
#   la prueba real se quedó sin cuota anónima -> PENDIENTE de probar con llave.
import os, re, shutil, time
from gradio_client import Client, handle_file

ESPACIOS = {
    "voz_f5": ["mrfakename/E2-F5-TTS"],
    "voz_chatterbox": ["ResembleAI/Chatterbox-Multilingual-TTS"],
    "quitar_fondo": ["briaai/BRIA-RMBG-2.0", "not-lain/background-removal"],
    "mejorar_imagen": ["Nick088/Real-ESRGAN_Pytorch"],
    "editar_personaje": ["black-forest-labs/FLUX.1-Kontext-Dev", "multimodalart/Qwen-Image-Edit-Fast"],
    "musica": ["artificialguybr/Stable-Audio-Open-Zero"],
    "cancion": ["ACE-Step/Ace-Step-v1.5"],
    "efectos": ["hkchengrex/MMAudio"],
    "video": ["zerogpu-aoti/wan2-2-fp8da-aoti-faster", "r3gm/wan2-2-fp8da-aoti-preview"],
}

class SinCuota(Exception):
    pass

def cliente(sid):
    tok = os.environ.get("HF_TOKEN") or None
    try:
        return Client(sid, hf_token=tok, verbose=False)
    except TypeError:
        return Client(sid, token=tok, verbose=False)

def rellenar(c, api_name, **kw):
    """Llama un endpoint llenando con su valor por defecto lo que no mandamos (para Spaces con muchos parámetros)."""
    info = c.view_api(return_format="dict", print_info=False)["named_endpoints"][api_name]
    args = []
    for p in info["parameters"]:
        n = p.get("parameter_name")
        if n in kw: args.append(kw[n]); continue
        if p.get("parameter_has_default"): args.append(p.get("parameter_default")); continue
        t = str((p.get("python_type") or {}).get("type", ""))
        opciones = re.findall(r"'([^']*)'", t) if t.startswith("Literal") else []
        args.append(opciones[0] if opciones else None if ("filepath" in t or "dict" in t) else 0 if t in ("float", "int") else False if t == "bool" else "")
    return c.predict(*args, api_name=api_name)

def archivos(x):
    r = []
    if isinstance(x, str) and os.path.exists(x): r.append(x)
    elif isinstance(x, dict):
        for k in ("path", "video", "image", "value"):
            if k in x: r += archivos(x[k])
    elif isinstance(x, (list, tuple)):
        for y in x: r += archivos(y)
    return r

def _probar(clave, fn, destino=None, indice=0):
    """Intenta cada Space de la lista; si todos se quedan sin cuota lanza SinCuota."""
    ultimo = None
    for sid in ESPACIOS[clave]:
        try:
            fs = archivos(fn(cliente(sid)))
            if not fs: raise RuntimeError("el Space no regresó archivo")
            f = fs[min(indice, len(fs) - 1)]
            if destino: shutil.copy(f, destino); f = destino
            return f
        except Exception as e:
            ultimo = e   # se intenta el siguiente Space de la lista
    if ultimo and ("quota" in str(ultimo).lower() or "runs limit" in str(ultimo).lower()): raise SinCuota(str(ultimo)[:300])
    raise RuntimeError(f"{clave}: {str(ultimo)[:300]}")

# ---------- VOZ ----------
def voz_clonada(texto, referencia_wav, motor="f5", destino=None):
    """Lee 'texto' con la MISMA voz del audio de referencia (5-15 s). motor: 'f5' o 'chatterbox' (español 'es')."""
    if motor == "chatterbox":
        return _probar("voz_chatterbox", lambda c: c.predict(text_input=texto, language_id="es", audio_prompt_path_input=handle_file(referencia_wav), exaggeration_input=0.5, temperature_input=0.8, seed_num_input=0, cfgw_input=0.5, api_name="/generate_tts_audio"), destino)
    return _probar("voz_f5", lambda c: c.predict(ref_audio=handle_file(referencia_wav), ref_text="", gen_text=texto, remove_silence=True, api_name="/predict"), destino)

# ---------- IMÁGENES ----------
def quitar_fondo(imagen, destino=None):
    """PNG con fondo transparente (personajes para portadas, stickers, animación por capas)."""
    def f(c):
        try: return c.predict(image=handle_file(imagen), api_name="/image")
        except Exception: return c.predict(f=handle_file(imagen), api_name="/png")
    return _probar("quitar_fondo", f, destino, indice=1)

def mejorar_imagen(imagen, veces="2", destino=None):
    """Agranda la imagen x2/x4 sin perder nitidez (para imprimir)."""
    return _probar("mejorar_imagen", lambda c: c.predict(img=handle_file(imagen), size_modifier=str(veces), api_name="/predict"), destino)

def editar_personaje(imagen, instruccion_en_ingles, destino=None):
    """Mismo personaje en otra pose/lugar (consistencia entre escenas). Instrucción en inglés."""
    def f(c):
        try: return c.predict(input_image=handle_file(imagen), prompt=instruccion_en_ingles, seed=0, randomize_seed=True, guidance_scale=2.5, steps=28, api_name="/infer")
        except Exception as e:
            if "input_image" not in str(e): raise
            return c.predict(image=handle_file(imagen), prompt=instruccion_en_ingles, seed=0, randomize_seed=True, true_guidance_scale=1.0, num_inference_steps=8, rewrite_prompt=False, api_name="/infer")
    return _probar("editar_personaje", f, destino)

# ---------- MÚSICA Y SONIDO ----------
def musica(descripcion_en_ingles, segundos=20, destino=None):
    """Música instrumental de fondo (máx. ~45 s)."""
    return _probar("musica", lambda c: c.predict(prompt=descripcion_en_ingles, seconds_total=segundos, steps=100, cfg_scale=7, api_name="/predict"), destino)

def cancion(descripcion, idioma="es", destino=None):
    """Canción con letra y voz cantada (ACE-Step 1.5, modo sencillo: la IA escribe la letra a partir de la descripción)."""
    return _probar("cancion", lambda c: rellenar(c, "/generation_wrapper", selected_model="acestep-v15-turbo", generation_mode="simple", simple_query_input=descripcion, simple_vocal_language=idioma), destino)

def efecto_sonido(descripcion_en_ingles, segundos=5, destino=None):
    return _probar("efectos", lambda c: c.predict(prompt=descripcion_en_ingles, negative_prompt="music, speech", seed=-1, num_steps=25, cfg_strength=4.5, duration=segundos, api_name="/text_to_audio"), destino)

def sonido_para_video(video_mp4, descripcion_en_ingles, segundos=5, destino=None):
    """Regresa el VIDEO con sonidos que coinciden con lo que pasa (pasos, aves, risas)."""
    return _probar("efectos", lambda c: c.predict(video=handle_file(video_mp4), prompt=descripcion_en_ingles, negative_prompt="music, speech", seed=-1, num_steps=25, cfg_strength=4.5, duration=segundos, api_name="/video_to_audio"), destino)

# ---------- VIDEO ----------
def imagen_a_video(imagen, movimiento_en_ingles, segundos=3.5, destino=None):
    """Clip corto animado a partir de un dibujo (Wan 2.2)."""
    return _probar("video", lambda c: c.predict(input_image=handle_file(imagen), prompt=movimiento_en_ingles, duration_seconds=segundos, api_name="/generate_video"), destino)
