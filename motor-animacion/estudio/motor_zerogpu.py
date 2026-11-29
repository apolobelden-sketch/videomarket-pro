
# Estudio de Videos · Ediciones Guizar — MOTOR ALTERNO "ZeroGPU" (sin tarjeta gráfica propia).
# Corre en Kaggle SIN GPU (no ocupa los 2 lugares de GPU) y pide cada clip a un Space público de Hugging Face
# con Wan 2.2 (tarjeta NVIDIA H200 compartida, ZeroGPU). Luego arma el video tipo libro con el MISMO armado probado
# (lo toma de motor_generico.py). Antes de este archivo se antepone: import json; CFG = json.loads(...)
import os, sys, subprocess, json, time, shutil, traceback, urllib.request
OUT = "/kaggle/working/"
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "gradio_client", "imageio-ffmpeg", "opencv-python-headless"], check=False)
import imageio_ffmpeg
FF = imageio_ffmpeg.get_ffmpeg_exe()
from PIL import Image
from gradio_client import Client, handle_file

def log(*a):
    s = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True); open(OUT + "log.txt", "a").write(s + "\n")

import re
SB = "https://pnjglzuxsyahxcbgjwvq.supabase.co/rest/v1/rpc/estudio_reportar_avance"
PUB = "sb_publishable_f3roew_gvKiClDkdKYieYg_d0_7fWUk"   # llave pública (la misma de las páginas), no es secreta
SLUG = CFG.get("slug") or (re.search(r"/videos/([a-z0-9-]+)-$", CFG.get("voz", "")) or [None, None])[1]

def reportar(msg, hechas=None, total=None):
    """Avisa al Estudio cuánto lleva (se ve en la bitácora del proyecto). Nunca detiene el trabajo si falla."""
    if not SLUG: return
    try:
        body = json.dumps({"p_slug": SLUG, "p_msg": msg, "p_hechas": hechas, "p_total": total}).encode()
        rq = urllib.request.Request(SB, data=body, method="POST", headers={"apikey": PUB, "Authorization": "Bearer " + PUB, "Content-Type": "application/json"})
        urllib.request.urlopen(rq, timeout=20).read()
    except Exception as e:
        print("aviso de avance falló:", e, flush=True)

SPACES = CFG.get("spaces") or ["zerogpu-aoti/wan2-2-fp8da-aoti-faster", "r3gm/wan2-2-fp8da-aoti-preview"]
N = len(CFG["movimientos"])
ESTILO = ", smooth natural character animation, expressive, same drawing style and colors, characters stay inside the frame, fixed static camera"

def clip_de_escena(i):
    """Pide el clip de la escena i (1..N) y lo deja en 480x832 a 24 cuadros por segundo: clip-e{i}.mp4"""
    destino = OUT + f"clip-e{i}.mp4"
    if os.path.exists(destino): return True
    img_p = OUT + f"in-{i}.jpg"
    urllib.request.urlretrieve(CFG["base"] + CFG["dibujos"][i - 1] + ".jpg", img_p)
    im = Image.open(img_p).convert("RGB"); w, h = im.size; cw = int(h * 480 / 832); x0 = max((w - cw) // 2, 0)
    im.crop((x0, 0, x0 + cw, h)).resize((480, 832), Image.LANCZOS).save(img_p, quality=95)
    prompt = ", ".join(CFG["movimientos"][i - 1]) + ESTILO
    ultimo = ""
    for intento in range(1, 13):
        for sid in SPACES:
            for dur in (CFG.get("segundos_clip", 5.0), 3.5):
                try:
                    c = Client(sid, verbose=False)
                    t0 = time.time()
                    res = c.predict(input_image=handle_file(img_p), prompt=prompt, duration_seconds=dur, api_name="/generate_video")
                    p = res[0] if isinstance(res, (list, tuple)) else res
                    if isinstance(p, dict): p = p.get("video") or p.get("path")
                    crudo = OUT + f"crudo-e{i}.mp4"; shutil.copy(p, crudo)
                    subprocess.run([FF, "-v", "error", "-y", "-i", crudo, "-vf", "scale=480:832,fps=24", "-an", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", destino], check=True)
                    log("clip", i, "listo con", sid, dur, "s en", round(time.time() - t0), "s")
                    reportar(f"Escena {i} de {N} animada", i, N)
                    return True
                except Exception as e:
                    ultimo = f"{sid} ({dur}s): {str(e)[:300]}"
                    log("intento", intento, "escena", i, "falló:", ultimo)
                    if "quota" in str(e).lower() or "GPU" in str(e): break
        espera = 600 if intento < 6 else 1800   # cuota de GPU agotada: espera y vuelve a intentar
        log("esperando", espera, "s antes de reintentar la escena", i)
        reportar(f"Escena {i} de {N}: esperando cuota gratis de Hugging Face ({espera // 60} min), intento {intento} de 12", i - 1, N)
        time.sleep(espera)
    log("ERROR escena", i, ultimo)
    return False

try:
    t_ini = time.time()
    reportar(f"Empezando: 0 de {N} escenas", 0, N)
    ok = all(clip_de_escena(i) for i in range(1, N + 1))
    if not ok: raise RuntimeError("No se pudieron hacer todos los clips (cuota de ZeroGPU).")
    log("clips listos en", round((time.time() - t_ini) / 60), "min")
    reportar(f"{N} de {N} escenas listas. Armando el video final con letras y voz", N, N)
    # Armado tipo libro: el mismo del motor genérico (no necesita tarjeta gráfica)
    src = urllib.request.urlopen("https://raw.githubusercontent.com/apolobelden-sketch/videomarket-pro/main/motor-animacion/estudio/motor_generico.py").read().decode()
    corte = src.index("W, H, CUADROS, PASOS")
    g = {"CFG": CFG, "__name__": "motor"}
    exec(compile(src[:corte], "motor", "exec"), g)
    exec(compile(g["ARMAR"], "armar", "exec"), {"__name__": "armar", "N": g["N"]})
    log("video listo en", round((time.time() - t_ini) / 60), "min")
    reportar("Video final armado, subiéndolo", N, N)
except Exception:
    log("ERROR", traceback.format_exc()[-3000:])
    reportar("ERROR: " + traceback.format_exc()[-150:])
