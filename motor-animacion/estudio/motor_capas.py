
# Estudio de Videos · Ediciones Guizar — MOTOR "CAPAS" (100 % propio, sin tarjeta gráfica, sin cuotas de terceros).
# 1) BiRefNet (código abierto, MIT) separa a los personajes del fondo, en NUESTRA máquina de Kaggle.
# 2) Se rellena el fondo detrás de ellos y se anima por capas: respiración, balanceo, rebote, cámara lenta y destellos.
# 3) Arma el video tipo libro (letras con la palabra en rojo + voz) con el MISMO armado probado de motor_generico.py.
# Antes de este archivo se antepone: import json; CFG = json.loads(...)
import os, sys, subprocess, json, time, traceback, urllib.request, re, math
OUT = "/kaggle/working/"
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "imageio-ffmpeg", "uv"], check=False)
import numpy as np, cv2, imageio_ffmpeg
FF = imageio_ffmpeg.get_ffmpeg_exe()
from PIL import Image

def log(*a):
    s = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True); open(OUT + "log.txt", "a").write(s + "\n")

SB = "https://pnjglzuxsyahxcbgjwvq.supabase.co/rest/v1/rpc/estudio_reportar_avance"
PUB = "sb_publishable_f3roew_gvKiClDkdKYieYg_d0_7fWUk"   # llave pública (la misma de las páginas), no es secreta
SLUG = CFG.get("slug") or (re.search(r"/videos/([a-z0-9-]+)-$", CFG.get("voz", "")) or [None, None])[1]
def reportar(msg, hechas=None, total=None):
    if not SLUG: return
    try:
        body = json.dumps({"p_slug": SLUG, "p_msg": msg, "p_hechas": hechas, "p_total": total}).encode()
        rq = urllib.request.Request(SB, data=body, method="POST", headers={"apikey": PUB, "Authorization": "Bearer " + PUB, "Content-Type": "application/json"})
        urllib.request.urlopen(rq, timeout=20).read()
    except Exception as e:
        print("aviso de avance falló:", e, flush=True)

N = len(CFG["movimientos"])
W, H, FPS, SEG_CLIP = 480, 832, 24, CFG.get("segundos_clip_capas", 9.0)

def preparar_imagenes():
    for i in range(1, N + 1):
        p = OUT + f"in-{i}.jpg"
        if not os.path.exists(p): urllib.request.urlretrieve(CFG["base"] + CFG["dibujos"][i - 1] + ".jpg", p)
        im = Image.open(p).convert("RGB"); w, h = im.size; cw = int(h * W / H); x0 = max((w - cw) // 2, 0)
        im.crop((x0, 0, x0 + cw, h)).resize((W * 2, H * 2), Image.LANCZOS).save(OUT + f"rec-{i}.png")

def mascaras():
    """BiRefNet en un entorno propio (Python 3.11): una máscara por escena."""
    v = "/tmp/v_birefnet"
    if not os.path.exists(v + "/bin/python"):
        subprocess.run(f"uv venv -q -p 3.11 {v} && uv pip install -q --python {v}/bin/python torch torchvision --index-url https://download.pytorch.org/whl/cpu && uv pip install -q --python {v}/bin/python transformers timm kornia einops pillow", shell=True, check=True)
    cod = '''
import sys, torch; from PIL import Image; from torchvision import transforms
from transformers import AutoModelForImageSegmentation
m = AutoModelForImageSegmentation.from_pretrained("ZhengPeng7/BiRefNet", trust_remote_code=True).float().eval()
t = transforms.Compose([transforms.Resize((1024, 1024)), transforms.ToTensor(), transforms.Normalize([0.485,0.456,0.406],[0.229,0.224,0.225])])
for i in range(1, int(sys.argv[1]) + 1):
    im = Image.open(f"/kaggle/working/rec-{i}.png").convert("RGB")
    with torch.no_grad(): pred = m(t(im).unsqueeze(0))[-1].sigmoid()[0, 0]
    transforms.ToPILImage()(pred).resize(im.size).save(f"/kaggle/working/mask-{i}.png"); print("mascara", i, flush=True)
'''
    open("/tmp/mascaras.py", "w").write(cod)
    subprocess.run([v + "/bin/python", "/tmp/mascaras.py", str(N)], check=True)

def capas(i):
    """Separa personajes grandes (cada uno se anima por su lado) y rellena el fondo detrás de ellos."""
    img = cv2.cvtColor(cv2.imread(OUT + f"rec-{i}.png"), cv2.COLOR_BGR2RGB).astype(np.float32)
    a = cv2.imread(OUT + f"mask-{i}.png", cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255
    hh, ww = a.shape
    nlab, lab, st, cen = cv2.connectedComponentsWithStats((a > 0.5).astype(np.uint8), 8)
    piezas = []
    for k in range(1, nlab):
        if st[k, cv2.CC_STAT_AREA] < 0.012 * hh * ww: continue
        zona = cv2.dilate((lab == k).astype(np.uint8), np.ones((9, 9), np.uint8))
        alfa = a * zona
        x, y, w, h = st[k, :4]
        piezas.append({"alfa": alfa, "pivote": (float(x + w / 2), float(y + h)), "alto": float(h)})
    piezas = sorted(piezas, key=lambda p: -p["alfa"].sum())[:4]
    if not piezas: return img, []
    todo = np.clip(sum(p["alfa"] for p in piezas), 0, 1)
    hueco = cv2.dilate((todo > 0.08).astype(np.uint8) * 255, np.ones((25, 25), np.uint8))
    peq = 4
    fondo = cv2.inpaint(cv2.resize(img, (ww // peq, hh // peq)).astype(np.uint8), cv2.resize(hueco, (ww // peq, hh // peq)), 7, cv2.INPAINT_TELEA)
    fondo = cv2.GaussianBlur(cv2.resize(fondo, (ww, hh), interpolation=cv2.INTER_CUBIC), (0, 0), 3).astype(np.float32)
    hm = (cv2.GaussianBlur(hueco, (0, 0), 6).astype(np.float32) / 255)[..., None]
    fondo = img * (1 - hm) + fondo * hm
    return fondo, [dict(p, img=img) for p in piezas]

rng = np.random.default_rng(7)
def clip_de_escena(i):
    destino = OUT + f"clip-e{i}.mp4"
    if os.path.exists(destino): return
    fondo, piezas = capas(i)
    hh, ww = fondo.shape[:2]
    nf = int(SEG_CLIP * FPS)
    chispas = [(rng.uniform(0, ww), rng.uniform(0, hh), rng.uniform(2, 5), rng.uniform(0.15, 0.5), rng.uniform(0, 6.28)) for _ in range(28)]
    fases = [rng.uniform(0, 6.28) for _ in piezas]
    pipe = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                             "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", destino], stdin=subprocess.PIPE)
    for n in range(nf):
        t = n / FPS; u = t / SEG_CLIP
        # cámara: acercamiento lento y paneo suave (todo el cuadro)
        z = 1.0 + 0.06 * u; dx = 10 * math.sin(math.pi * u)
        Mc = cv2.getRotationMatrix2D((ww / 2, hh / 2), 0, z); Mc[0, 2] += dx
        fr = cv2.warpAffine(fondo, Mc, (ww, hh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        for p, f0 in zip(piezas, fases):
            px, py = p["pivote"]
            ang = 2.2 * math.sin(2 * math.pi * t / 2.8 + f0)                  # balanceo
            esc = 1.0 + 0.018 * math.sin(2 * math.pi * t / 1.6 + f0)          # respiración
            salto = -0.025 * p["alto"] * abs(math.sin(math.pi * t / 1.4 + f0)) ** 3   # rebotito
            M = cv2.getRotationMatrix2D((px, py), ang, esc); M[1, 2] += salto
            M3 = np.vstack([Mc, [0, 0, 1]]) @ np.vstack([M, [0, 0, 1]])
            car = cv2.warpAffine(p["img"], M3[:2], (ww, hh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            al = cv2.warpAffine(p["alfa"], M3[:2], (ww, hh), flags=cv2.INTER_LINEAR)[..., None]
            fr = fr * (1 - al) + car * al
        # destellos que flotan y parpadean
        capa = np.zeros((hh, ww), np.float32)
        for (x, y, r, vel, f) in chispas:
            yy = (y - vel * 60 * t) % hh; xx = x + 8 * math.sin(t * 1.3 + f)
            br = 0.5 + 0.5 * math.sin(t * 3 + f)
            cv2.circle(capa, (int(xx), int(yy)), int(r * 2), br * 0.55, -1, lineType=cv2.LINE_AA)
        capa = cv2.GaussianBlur(capa, (0, 0), 3)[..., None]
        fr = fr * (1 - capa) + np.array([255, 246, 200], np.float32) * capa
        out = cv2.resize(np.clip(fr, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_AREA)
        pipe.stdin.write(out.tobytes())
    pipe.stdin.close(); pipe.wait()

try:
    t_ini = time.time()
    reportar(f"Empezando motor propio (capas): 0 de {N} escenas", 0, N)
    preparar_imagenes(); log("imágenes listas")
    mascaras(); log("máscaras listas en", round(time.time() - t_ini), "s")
    for i in range(1, N + 1):
        clip_de_escena(i); log("clip", i, "listo")
        reportar(f"Escena {i} de {N} animada (motor propio)", i, N)
    reportar(f"{N} de {N} escenas listas. Armando el video final con letras y voz", N, N)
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
