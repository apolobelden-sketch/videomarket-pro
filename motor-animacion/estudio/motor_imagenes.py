# Estudio de Videos · Ediciones Guizar — MOTOR DE IMÁGENES con personajes fijos (FLUX.2 klein 4B, licencia Apache 2.0) en Kaggle.
# Primero dibuja una ficha de cada personaje y objeto; después usa esas fichas como referencia en cada toma,
# para que el personaje tenga la misma cara y ropa en todo el video. No gasta cuotas diarias de otros servicios.
# Antes de este archivo se antepone: import json; CFG = json.loads(...)
#   CFG = {fichas:{nombre:prompt}, tomas:[{n, prompt, refs:[nombre]}], variantes, ancho, alto, semilla, fichas_url?}
# Salida: ficha-{nombre}.jpg, t{n}-{v}.jpg, hoja-*.jpg (para revisar de un vistazo) y log.txt
import os, sys, subprocess, time, traceback, gc, io, urllib.request
OUT = CFG.get("salida", "/kaggle/working/")
_f = open(OUT + "log.txt", "a")
def log(*a):
    s = time.strftime("%H:%M:%S ") + " ".join(map(str, a)); print(s, flush=True); _f.write(s + "\n"); _f.flush()
try:
    os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "git+https://github.com/huggingface/diffusers", "transformers", "accelerate"], check=True)
    import torch
    from PIL import Image, ImageDraw
    from diffusers import Flux2KleinPipeline
    pipe = Flux2KleinPipeline.from_pretrained("black-forest-labs/FLUX.2-klein-4B", torch_dtype=torch.bfloat16)
    pipe.enable_model_cpu_offload()
    log("modelo listo en", torch.cuda.get_device_name(0))
    W, H, S = CFG.get("ancho", 576), CFG.get("alto", 1024), CFG.get("semilla", 7)
    def dibujar(prompt, w, h, semilla, refs=None):
        k = dict(prompt=prompt, width=w, height=h, guidance_scale=1.0, num_inference_steps=4, generator=torch.Generator("cpu").manual_seed(semilla))
        if refs: k["image"] = refs
        return pipe(**k).images[0].convert("RGB")
    def hoja(ims, nombre, cols):
        w = 300; h = round(w * ims[0][1].height / ims[0][1].width); f = -(-len(ims) // cols)
        im = Image.new("RGB", (w * cols, h * f))
        for i, (t, x) in enumerate(ims):
            x = x.resize((w, h)); ImageDraw.Draw(x).text((8, 8), t, fill=(255, 255, 0), stroke_width=2, stroke_fill=(0, 0, 0)); im.paste(x, (i % cols * w, i // cols * h))
        im.save(OUT + nombre, quality=88)
    fichas = {}
    for n, p in CFG["fichas"].items():
        if str(p).startswith("http"): fichas[n] = Image.open(io.BytesIO(urllib.request.urlopen(p, timeout=60).read())).convert("RGB")   # ficha ya aprobada: se reutiliza
        elif isinstance(p, dict): fichas[n] = dibujar(p["prompt"], 768, 768, S, [fichas[r].resize((512, 512), Image.LANCZOS) for r in p["refs"]])   # ficha derivada de otra (p. ej. el mismo hombre más joven)
        else: fichas[n] = dibujar(p, 768, 768, S)
        fichas[n].save(OUT + f"ficha-{n}.jpg", quality=95); log("ficha", n)
    hoja(list(fichas.items()), "hoja-fichas.jpg", len(fichas))
    ims = []
    for t in CFG["tomas"]:
        for v in range(1, CFG.get("variantes", 2) + 1):
            try:
                x = dibujar(t["prompt"], W, H, S * 100 + v, [fichas[r].resize((512, 512), Image.LANCZOS) for r in t.get("refs", [])] or None)
                x.save(OUT + f"t{t['n']}-{v}.jpg", quality=95); ims.append((f"{t['n']}-{v}", x)); log("toma", t["n"], v)
            except Exception: log("ERROR toma", t["n"], v, traceback.format_exc()[-800:])
            pipe.maybe_free_model_hooks(); gc.collect(); torch.cuda.empty_cache()
    for i in range(0, len(ims), 10): hoja(ims[i:i + 10], f"hoja-{i // 10 + 1}.jpg", 5)
    if not ims: raise RuntimeError("no salió ninguna toma")
    log("listo", len(ims))
except Exception:
    log("ERROR", traceback.format_exc()[-3000:])
