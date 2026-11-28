# Ediciones Guizar - "El armadillo y la pinata" animado con IA (Wan 2.2 TI2V-5B) en Kaggle, gratis.
# Version rapida: las DOS tarjetas T4 trabajan al mismo tiempo (cada una su mitad de escenas, en procesos separados;
# con hilos en un solo proceso el decodificador fallaba con "illegal memory access") y 25 pasos en vez de 30.
# Cada escena = 2 clips encadenados (el segundo arranca en el ultimo cuadro del primero): ~6.7 s sin ida y vuelta.
import os, subprocess, sys, time, traceback, gc, json
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
OUT = "/kaggle/working/"
BASE = "https://pnjglzuxsyahxcbgjwvq.supabase.co/storage/v1/object/public/archivos/libros/armadillo-pinata/v2/"
ELEGIDOS = {1: "e1b", 2: "e2b", 3: "e3b", 4: "e4b", 5: "e5a", 6: "e6b", 7: "e7b"}
ESTILO = ", smooth natural character animation, expressive, Pixar style 3D children's movie, warm light, steady camera"
NEG = "static, frozen, blurry, distorted, deformed face, extra limbs, text, letters, words, watermark, low quality, flicker, morphing, walking backwards"
ESCENAS = [
 ("e1", ["Forest animals happily hang Christmas decorations and paper lanterns sway gently, the little armadillo looks around smiling and turns his head, lights twinkle",
         "The little armadillo claps happily and his red scarf moves, the rabbit and the squirrel carry decorations, lanterns sway, lights twinkle"]),
 ("e2", ["The plump owl pulls and tries hard to lift the big star pinata but cannot, she shakes her head tired, the little armadillo walks closer worried",
         "The owl sighs and wipes her forehead with her wing, the little armadillo nods and raises his paw offering help"]),
 ("e3", ["The little armadillo and the owl walk forward together carrying the big star pinata, both smiling, the pinata cones bounce, lanterns sway",
         "They keep walking happily carrying the pinata, the owl smiles kindly at the armadillo, the armadillo smiles back"]),
 ("e4", ["The little armadillo jumps up again and again with his stick trying to reach the pinata hanging high above, the pinata swings, animals laugh in the background",
         "The little armadillo stops, lowers his head and looks sad, the pinata keeps swinging gently high above him"]),
 ("e5", ["The owl flaps her wings flying down slowly and lowers the star pinata with the rope, the little armadillo looks up surprised and smiles",
         "The owl hovers flapping her wings and holds the pinata in front of the armadillo, the armadillo jumps with joy"]),
 ("e6", ["The little armadillo swings his stick and hits the pinata, it bursts and candies and tangerines fall down, the animals jump and cheer",
         "Candies keep falling, the animals laugh and catch the treats, the owl claps her wings, the armadillo dances happily"]),
 ("e7", ["The little armadillo and the owl hug and smile under the starry night sky, the owl nods happily, stars twinkle, lanterns glow",
         "The armadillo and the owl keep smiling and look at the stars, the armadillo waves, the owl closes her eyes happily, warm glow"]),
]
ARMAR = "#!/usr/bin/env python3\n\"\"\"Video \"El le\u00f3n y el rat\u00f3n\" \u2014 formato tipo libro (F\u00e1brica de Videos, Ediciones Guizar).\nArriba: la animaci\u00f3n de la IA (Wan 2.2 en Kaggle), sin zoom ni efectos propios.\nAbajo: el texto del cuento en una hoja color crema; la palabra que se est\u00e1 narrando se pinta de rojo.\nSin m\u00fasica (Jairo la pone al subir). Narraci\u00f3n Gemini, tiempos por palabra con Whisper (alinear-voz).\nVersion \"El armadillo y la pinata\": baja voces, tiempos y letras de internet; corre en Kaggle o local.\"\"\"\nimport sys, os, json, subprocess, wave, urllib.request, numpy as np, cv2\nD = \"/kaggle/working/\" if os.path.isdir(\"/kaggle/working\") else os.environ.get(\"DIR\", \"./\")\nSALIDA = D + \"el-armadillo-y-la-pinata.mp4\"\ntry:\n    import imageio_ffmpeg; FF = imageio_ffmpeg.get_ffmpeg_exe()\nexcept Exception: FF = \"ffmpeg\"\nVOZ = \"https://pnjglzuxsyahxcbgjwvq.supabase.co/storage/v1/object/public/cuentos-audio/navidad/armadillo-\"\nIMG = \"https://pnjglzuxsyahxcbgjwvq.supabase.co/storage/v1/object/public/archivos/libros/armadillo-pinata/\"\ndef bajar(url, p):\n    if not os.path.exists(p): urllib.request.urlretrieve(url, p)\n    return p\nfor i in range(1, 8):\n    bajar(VOZ + f\"{i}.wav\", D + f\"voz-{i}.wav\"); bajar(VOZ + f\"{i}.tiempos.json\", D + f\"voz-{i}.tiempos.json\")\nbajar(IMG + \"v2/e7b.jpg\", D + \"e7.jpg\")\nfrom PIL import Image, ImageDraw, ImageFont, ImageFilter\n\nW, H, FPS = 1080, 1920, 30\nALTO_VIDEO = 1290            # parte de arriba: animaci\u00f3n\nF_TXT = bajar(\"https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Bold.ttf\", D + \"Poppins-Bold.ttf\")\nF_TIT = bajar(\"https://github.com/google/fonts/raw/main/ofl/archivoblack/ArchivoBlack-Regular.ttf\", D + \"ArchivoBlack-Regular.ttf\")\nSR = 24000\nMAX_SILENCIO = 0.28          # acorta pausas largas de la voz (deja el ritmo natural, baja la duraci\u00f3n total)\nVEL = 1.10                   # un poquito m\u00e1s \u00e1gil, sin que suene acelerada\nPAUSA_ESCENA = 0.25\nCIERRE = 3.2\n\nSEG = [\n [\"El armadillo y la pi\u00f1ata.\", \"En el bosque, todos los animalitos preparaban la posada de Navidad.\"],\n [\"Tito, el armadillo, vio que Do\u00f1a Tecolota no pod\u00eda cargar la pi\u00f1ata de estrella.\", \"\u00a1Era muy grande y pesada!\"],\n [\"\u00abYo te ayudo\u00bb, le dijo Tito, y juntos la llevaron hasta el gran \u00e1rbol.\", \"La tecolota sonri\u00f3: \u00abGracias, amiguito\u00bb.\"],\n [\"En la posada, Tito quiso pegarle a la pi\u00f1ata, pero era tan bajito que no la alcanzaba.\", \"Algunos se rieron, y Tito se puso triste.\"],\n [\"Entonces Do\u00f1a Tecolota baj\u00f3 volando, tom\u00f3 la cuerda con sus patas\", \"y baj\u00f3 la pi\u00f1ata justo a su altura.\"],\n [\"\u00a1Pum! Tito le peg\u00f3 con fuerza y la pi\u00f1ata se rompi\u00f3.\", \"Llovieron dulces, cacahuates y mandarinas para todos.\"],\n [\"Tito y la tecolota celebraron juntos bajo las estrellas.\", \"Moraleja: hoy por ti, ma\u00f1ana por m\u00ed. Quien ayuda, tambi\u00e9n recibe ayuda.\"],\n]\ndef leer_wav(p):\n    with wave.open(p) as w:\n        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)\n\ndef acortar(x, tiempos):\n    \"\"\"Recorta silencios > MAX_SILENCIO y devuelve el audio y los tiempos de palabra recolocados.\"\"\"\n    v = np.abs(x); win = int(0.02 * SR)\n    env = np.convolve(v, np.ones(win) / win, \"same\")\n    callado = env < max(250, 0.04 * np.percentile(env, 99))\n    keep = np.ones(len(x), bool); i = 0\n    while i < len(x):\n        if callado[i]:\n            j = i\n            while j < len(x) and callado[j]: j += 1\n            largo = j - i; maxi = int(MAX_SILENCIO * SR)\n            if largo > maxi:\n                a = i + maxi // 2; b = j - maxi // 2\n                if i == 0: a = i + int(0.08 * SR)\n                if j == len(x): b = j - int(0.15 * SR)\n                keep[a:b] = False\n            i = j\n        else: i += 1\n    mapa = np.cumsum(keep) - 1\n    y = x[keep]\n    def m(t):\n        k = min(int(t * SR), len(x) - 1)\n        return max(mapa[k], 0) / SR\n    return y, [[m(a), m(b)] for a, b in tiempos]\n\n# 1) voz por escena\naudios, tiempos, dur = [], [], []\nfor i in range(7):\n    x = leer_wav(D + f\"voz-{i+1}.wav\")\n    t = json.load(open(D + f\"voz-{i+1}.tiempos.json\"))[\"t\"]\n    y, t2 = acortar(x, t)\n    audios.append(y); tiempos.append(t2); dur.append(len(y) / SR / VEL)\nINI = [0.4]\nfor d in dur[:-1]: INI.append(INI[-1] + d + PAUSA_ESCENA)\nFIN_HIST = INI[-1] + dur[-1] + 0.6\nFIN = FIN_HIST + CIERRE\n\n# audio completo (se acelera con atempo al final)\ntotal = np.zeros(int(FIN * VEL * SR) + SR, np.float32)\nfor i, y in enumerate(audios):\n    k = int(INI[i] * VEL * SR); total[k:k + len(y)] += y\nwith wave.open(D + \"voz_total.wav\", \"w\") as w:\n    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)\n    w.writeframes(np.clip(total, -32768, 32767).astype(np.int16).tobytes())\nsubprocess.run([FF, \"-v\", \"error\", \"-y\", \"-i\", D + \"voz_total.wav\", \"-af\", f\"atempo={VEL},loudnorm=I=-15:TP=-1.5\", \"-ar\", \"44100\", D + \"voz_total2.wav\"], check=True)\n\n# 2) clips IA\ndef leer_clip(n):\n    p = subprocess.run([FF, \"-v\", \"error\", \"-i\", D + f\"clip-e{n}.mp4\", \"-f\", \"rawvideo\", \"-pix_fmt\", \"rgb24\", \"-\"], capture_output=True, check=True).stdout\n    return np.frombuffer(p, np.uint8).reshape(-1, 832, 480, 3)\nCL = [leer_clip(i + 1) for i in range(7)]\n\ndef zona_video(fr):  # ancho completo; recorte vertical centrado en la parte de arriba\n    s = W / fr.shape[1]; nh = round(fr.shape[0] * s)\n    big = cv2.resize(fr, (W, nh), interpolation=cv2.INTER_LANCZOS4)\n    y0 = max((nh - ALTO_VIDEO) // 2 - 60, 0)\n    return big[y0:y0 + ALTO_VIDEO]\n\n# 3) hoja de texto\nf = ImageFont.truetype(F_TXT, 64)\nCREMA, TINTA, ROJO = (255, 248, 231), (74, 44, 20), (214, 30, 36)\ndef maquetar(i):\n    d = ImageDraw.Draw(Image.new(\"RGB\", (10, 10)))\n    pal = \" \".join(SEG[i]).split()\n    lineas, act = [], []\n    for p in pal:\n        if d.textlength(\" \".join(act + [p]), font=f) > W - 130 and act: lineas.append(act); act = [p]\n        else: act.append(p)\n    lineas.append(act)\n    pos, lh = [], 92\n    alto = lh * len(lineas); y = ALTO_VIDEO + (H - ALTO_VIDEO - alto) // 2 + 10\n    for li, l in enumerate(lineas):\n        x = (W - d.textlength(\" \".join(l), font=f)) / 2\n        for p in l:\n            pos.append((p, x, y + li * lh)); x += d.textlength(p + \" \", font=f)\n    return pos\nMAQ = [maquetar(i) for i in range(7)]\n\ndef hoja(i, t_local):\n    im = Image.new(\"RGB\", (W, H - ALTO_VIDEO), CREMA); d = ImageDraw.Draw(im)\n    d.line((60, 18, W - 60, 18), fill=(222, 196, 150), width=4)\n    ta = t_local * 1.0\n    for k, (p, x, y) in enumerate(MAQ[i]):\n        a, b = tiempos[i][k] if k < len(tiempos[i]) else (99, 99)\n        a /= VEL; b /= VEL\n        sig = (tiempos[i][k + 1][0] / VEL) if k + 1 < len(tiempos[i]) else b + 0.3\n        col = ROJO if a - 0.04 <= ta < min(b + 0.1, sig - 0.04) else TINTA\n        d.text((x, y - ALTO_VIDEO), p, font=f, fill=col)\n    d.text((W - 300, H - ALTO_VIDEO - 62), \"Ediciones Guizar\", font=ImageFont.truetype(F_TXT, 30), fill=(180, 140, 90))\n    return np.asarray(im, np.float32)\n\ndef titulo_capa():\n    im = Image.new(\"RGBA\", (W, ALTO_VIDEO), (0, 0, 0, 0)); d = ImageDraw.Draw(im)\n    ft = ImageFont.truetype(F_TIT, 104); y = 120\n    for l in [\"EL ARMADILLO\", \"Y LA PI\u00d1ATA\"]:\n        w = d.textlength(l, font=ft)\n        d.text(((W - w) / 2 + 6, y + 8), l, font=ft, fill=(60, 25, 0, 150))\n        d.text(((W - w) / 2, y), l, font=ft, fill=(255, 214, 92, 255), stroke_width=7, stroke_fill=(90, 40, 5, 255)); y += 145\n    a = np.asarray(im, np.float32); return a[..., :3], a[..., 3:] / 255\nTIT = titulo_capa()\n\ndef cierre():\n    im = Image.new(\"RGB\", (W, H), CREMA); d = ImageDraw.Draw(im)\n    try:\n        p = Image.open(D + \"e7.jpg\").convert(\"RGB\"); s = 760 / p.width\n        p = p.resize((760, round(p.height * s))); im.paste(p, ((W - 760) // 2, 200))\n        yb = 200 + p.height + 60\n    except Exception: yb = 700\n    for txt, tam, col in [(\"El armadillo y la pi\u00f1ata\", 62, TINTA), (\"Cuento de Navidad para leer y escuchar\", 42, TINTA), (\"Link en el perfil\", 52, ROJO)]:\n        ft = ImageFont.truetype(F_TXT, tam); w = d.textlength(txt, font=ft); d.text(((W - w) / 2, yb), txt, font=ft, fill=col); yb += tam + 40\n    return np.asarray(im, np.float32)\nCIE = cierre()\n\ndef escena(t):\n    i = max(j for j in range(7) if INI[j] <= t) if t >= INI[0] else 0\n    return i\n\npipe = subprocess.Popen([FF, \"-v\", \"error\", \"-y\", \"-f\", \"rawvideo\", \"-pix_fmt\", \"rgb24\", \"-s\", f\"{W}x{H}\", \"-r\", str(FPS), \"-i\", \"-\",\n                         \"-i\", D + \"voz_total2.wav\", \"-map\", \"0:v\", \"-map\", \"1:a\", \"-c:v\", \"libx264\", \"-preset\", \"veryfast\", \"-crf\", \"19\",\n                         \"-pix_fmt\", \"yuv420p\", \"-c:a\", \"aac\", \"-b:a\", \"160k\", \"-shortest\", \"-movflags\", \"+faststart\", SALIDA], stdin=subprocess.PIPE)\nFADE = 0.45\ndef cuadro_escena(i, tl):\n    fs = CL[i]; D = len(fs) / 24.0\n    larga = (INI[i + 1] if i < 6 else FIN_HIST) - INI[i] + 0.3\n    fct = min(max(larga / D, 1.0), 1.5)          # c\u00e1mara lenta suave (m\u00e1x 1.5x), nunca hacia atr\u00e1s\n    k = min(int(max(tl, 0) / fct * 24), len(fs) - 1)\n    top = zona_video(fs[k]).astype(np.float32)\n    if i == 0:\n        rgb, al = TIT; m = min(1.0, max(0.0, (tl - 0.2) / 0.5)) * min(1.0, max(0.0, (3.6 - tl) / 0.5))\n        top = top * (1 - al * m) + rgb * al * m\n    return np.vstack([top, hoja(i, tl)])\n\nfor n in range(int(FIN * FPS)):\n    t = n / FPS\n    if t >= FIN_HIST:\n        m = min(1.0, (t - FIN_HIST) / 0.5)\n        fr = cuadro_escena(6, t - INI[6]) * (1 - m) + CIE * m\n    else:\n        i = escena(t); tl = t - INI[i]\n        fr = cuadro_escena(i, tl)\n        if i > 0 and tl < FADE:\n            m = tl / FADE; m = m * m * (3 - 2 * m)\n            prev = cuadro_escena(i - 1, t - INI[i - 1])\n            fr[:ALTO_VIDEO] = prev[:ALTO_VIDEO] * (1 - m) + fr[:ALTO_VIDEO] * m\n    g = min(1.0, t / 0.4, (FIN - t) / 0.6)\n    pipe.stdin.write(np.clip(fr * g, 0, 255).astype(np.uint8).tobytes())\npipe.stdin.close(); pipe.wait()\nprint(\"listo\", round(FIN, 1), \"s; escenas\", [round(x, 1) for x in INI])\n"
W, H, CUADROS, PASOS = 480, 832, 81, 25

def logf(nombre):
    f = open(OUT + nombre, "a")
    def log(*a):
        s = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
        print(s, flush=True); f.write(s + "\n"); f.flush()
    return log

def cargar(dev, tok):
    import torch
    from diffusers import WanImageToVideoPipeline, AutoencoderKLWan
    MID = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
    vae = AutoencoderKLWan.from_pretrained(MID, subfolder="vae", torch_dtype=torch.float32)
    pipe = WanImageToVideoPipeline.from_pretrained(MID, vae=vae, text_encoder=None, tokenizer=tok, torch_dtype=torch.float16)
    pipe.to(dev)
    try: pipe.vae.enable_tiling()
    except Exception: pass
    return pipe

TMP = "/kaggle/tmp/"

def trabajador(gpu, nombres):
    log = logf(f"log-gpu{gpu}.txt")
    import torch, numpy as np
    from diffusers.utils import export_to_video, load_image
    from transformers import AutoTokenizer
    from PIL import Image
    emb = torch.load(TMP + "emb.pt")
    pipe = cargar("cuda:0", AutoTokenizer.from_pretrained(TMP + "tok"))
    open(TMP + f"listo{gpu}", "w").write("1")
    log("modelo en gpu", gpu, round(torch.cuda.memory_allocated() / 1e9, 1), "GB")
    for nombre in nombres:
        try:
            img = load_image(BASE + ELEGIDOS[int(nombre[1:])] + ".jpg").convert("RGB")
            w, h = img.size; cw = int(h * W / H)
            x0 = int(max((w - cw) / 2, 0))
            img = img.crop((x0, 0, x0 + cw, h)).resize((W, H), Image.LANCZOS)
            todos = []
            for j in range(2):
                pe, ne = emb[f"{nombre}-{j}"]
                t0 = time.time()
                frames = pipe(image=img, prompt_embeds=pe.to("cuda:0"), negative_prompt_embeds=ne.to("cuda:0"), height=H, width=W,
                              num_frames=CUADROS, guidance_scale=5.0, num_inference_steps=PASOS).frames[0]
                frames = list(frames)
                todos += frames if j == 0 else frames[1:]
                ult = frames[-1]
                if hasattr(ult, "save"): img = ult
                else:
                    a = np.asarray(ult); a = a * 255 if a.max() <= 1.0 else a
                    img = Image.fromarray(np.clip(a, 0, 255).astype("uint8"))
                log("parte", nombre, j, "en", round(time.time() - t0), "s")
                torch.cuda.empty_cache()
            export_to_video(todos, OUT + f"clip-{nombre}.mp4", fps=24)
            log("clip", nombre, "listo", len(todos), "cuadros")
        except Exception:
            log("ERROR en", nombre, traceback.format_exc()[-1500:])
    log("fin gpu", gpu)

if len(sys.argv) > 3 and sys.argv[1] == "trabajador":
    trabajador(int(sys.argv[2]), sys.argv[3].split(","))
    sys.exit(0)

log = logf("log.txt")
try:
    t_ini = time.time()
    log("instalando")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers", "ftfy", "imageio-ffmpeg"], check=True)
    import torch
    from diffusers import WanImageToVideoPipeline
    MID = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
    pt = WanImageToVideoPipeline.from_pretrained(MID, transformer=None, vae=None, torch_dtype=torch.bfloat16)
    # El texto se procesa en la tarjeta 0 (mas rapido que en CPU) y luego se libera
    dev_txt = "cuda:0" if torch.cuda.get_device_capability(0)[0] >= 7 else "cpu"   # P100 no maneja bf16: el texto va en CPU
    pt.text_encoder.to(dev_txt)
    log("gpu", torch.cuda.get_device_name(0), "x", torch.cuda.device_count(), "texto en", dev_txt)
    emb = {}
    with torch.no_grad():
        for nombre, ps in ESCENAS:
            for j, p in enumerate(ps):
                pe, ne = pt.encode_prompt(prompt=p + ESTILO, negative_prompt=NEG, do_classifier_free_guidance=True, device=dev_txt)
                emb[f"{nombre}-{j}"] = (pe.to("cpu", torch.float16), ne.to("cpu", torch.float16))
    os.makedirs(TMP, exist_ok=True)
    torch.save(emb, TMP + "emb.pt")
    pt.tokenizer.save_pretrained(TMP + "tok")
    del pt; gc.collect(); torch.cuda.empty_cache()
    log("textos listos en", round(time.time() - t_ini), "s")
    nombres = [e[0] for e in ESCENAS]
    n_gpu = torch.cuda.device_count()
    grupos = [nombres[0::2], nombres[1::2]] if n_gpu >= 2 else [nombres]
    yo = "/kaggle/src/script.py"
    if not os.path.exists(yo):
        yo = os.path.abspath(globals().get("__file__", ""))
    log("script", yo, os.path.exists(yo))
    procs = []
    for g, grupo in enumerate(grupos):
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(g))
        procs.append(subprocess.Popen([sys.executable, yo, "trabajador", str(g), ",".join(grupo)], env=env))
        for _ in range(120):   # espera a que cargue antes de lanzar el siguiente (memoria RAM)
            if os.path.exists(TMP + f"listo{g}") or procs[-1].poll() is not None: break
            time.sleep(10)
    for p in procs: p.wait()
    log("clips listos en", round((time.time() - t_ini) / 60), "min")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "opencv-python-headless"], check=False)
    exec(compile(ARMAR, "armar", "exec"), {"__name__": "armar"})
    log("video listo en", round((time.time() - t_ini) / 60), "min")
except Exception:
    log("ERROR", traceback.format_exc()[-3000:])
