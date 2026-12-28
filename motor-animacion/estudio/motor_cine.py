# Estudio de Videos · Ediciones Guizar — ARMADO "CINE": video a pantalla completa (vertical u horizontal).
# Lo ejecuta motor_generico.py cuando CFG["armado"] == "cine". Usa CFG, N y los clips clip-e{i}.mp4 que hizo la IA (Wan 2.2).
# Lleva narración y subtítulos palabra por palabra. Sin música (Jairo la pone al subir) y sin zoom ni efectos propios.
import os, json, subprocess, wave, shutil, urllib.request
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
D = CFG.get("salida", "/kaggle/working/")
try:
    import imageio_ffmpeg; FF = imageio_ffmpeg.get_ffmpeg_exe()
except Exception: FF = shutil.which("ffmpeg") or "ffmpeg"
HORIZ = CFG.get("formato") == "horizontal"
W, H = (1920, 1080) if HORIZ else (1080, 1920)
FPS, SR, MAX_SIL, PAUSA, FADE = 30, 24000, 0.35, CFG.get("pausa", 0.35), CFG.get("fade", 0.4)   # fade 0 = corte directo (sin encimar dos caras)

def bajar(u, p):
    if not os.path.exists(p): urllib.request.urlretrieve(u, p)
    return p
if not CFG.get("voz_unica"):
  for i in range(1, N + 1):
    bajar(CFG["voz"] + f"{i}.wav", D + f"voz-{i}.wav"); bajar(CFG["voz"] + f"{i}.tiempos.json", D + f"voz-{i}.tiempos.json")
F_TXT = bajar("https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Bold.ttf", D + "Poppins-Bold.ttf")

def leer_wav(p):
    with wave.open(p) as w: return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)

def acortar(x, tiempos):
    """Recorta pausas largas de la voz y recoloca los tiempos de cada palabra."""
    win = int(0.02 * SR); env = np.convolve(np.abs(x), np.ones(win) / win, "same")
    callado = env < max(250, 0.04 * np.percentile(env, 99)); keep = np.ones(len(x), bool)
    b = np.flatnonzero(np.diff(np.concatenate([[0], callado.astype(np.int8), [0]])))
    for i, j in zip(b[::2], b[1::2]):
        m = int(MAX_SIL * SR)
        if j - i > m:
            a, z = i + m // 2, j - m // 2
            if i == 0: a = int(0.08 * SR)
            if j == len(x): z = j - int(0.15 * SR)
            keep[a:z] = False
    mapa = np.cumsum(keep) - 1
    m = lambda t: max(mapa[min(int(t * SR), len(x) - 1)], 0) / SR
    return x[keep], [[m(a), m(z)] for a, z in tiempos]

audios, tiempos, dur = [], [], []
if CFG.get("voz_unica"):      # una sola narración para todo el video: se parte a la mitad del silencio entre escenas
    bajar(CFG["voz_unica"] + ".wav", D + "voz-u.wav"); bajar(CFG["voz_unica"] + ".tiempos.json", D + "voz-u.tiempos.json")
    x = leer_wav(D + "voz-u.wav"); T = json.load(open(D + "voz-u.tiempos.json"))["t"]
    cuenta = [len(" ".join(s).split()) for s in CFG["seg"]]; assert sum(cuenta) == len(T), "la voz no coincide con el guion"
    k, ini = 0, 0.0
    for q, c in enumerate(cuenta):
        fin = (T[k + c - 1][1] + T[k + c][0]) / 2 if q < N - 1 else len(x) / SR
        y, t = acortar(x[int(ini * SR):int(fin * SR)], [[max(a - ini, 0), max(z - ini, 0)] for a, z in T[k:k + c]])
        audios.append(y); tiempos.append(t); dur.append(len(y) / SR); k += c; ini = fin
for i in ([] if CFG.get("voz_unica") else range(1, N + 1)):
    y, t = acortar(leer_wav(D + f"voz-{i}.wav"), json.load(open(D + f"voz-{i}.tiempos.json"))["t"])
    audios.append(y); tiempos.append(t); dur.append(len(y) / SR)
INI = [0.5]
for d in dur[:-1]: INI.append(INI[-1] + d + PAUSA)
FIN = INI[-1] + dur[-1] + 1.8
total = np.zeros(int(FIN * SR) + SR, np.float32)
for s, y in zip(INI, audios): k = int(s * SR); total[k:k + len(y)] += y
with wave.open(D + "voz_total.wav", "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.clip(total, -32768, 32767).astype(np.int16).tobytes())
subprocess.run([FF, "-v", "error", "-y", "-i", D + "voz_total.wav", "-af", "loudnorm=I=-15:TP=-1.5", "-ar", "44100", D + "voz_total2.wav"], check=True)

def leer_clip(n):
    c = cv2.VideoCapture(D + f"clip-e{n}.mp4"); f = []
    while True:
        ok, q = c.read()
        if not ok: break
        f.append(cv2.cvtColor(q, cv2.COLOR_BGR2RGB))
    if not f: raise RuntimeError(f"El clip {n} salió vacío")
    return f
CL = [leer_clip(i + 1) for i in range(N)]

def llenar(fr):
    h, w = fr.shape[:2]; s = max(W / w, H / h); nw, nh = round(w * s), round(h * s)
    g = cv2.resize(fr, (nw, nh), interpolation=cv2.INTER_CUBIC)
    x, y = (nw - W) // 2, (nh - H) // 2
    return g[y:y + H, x:x + W]

# ---------- subtítulos: grupos de hasta 4 palabras, la palabra narrada en amarillo ----------
TAM = 62 if HORIZ else 76
YSUB = int(H * (0.84 if HORIZ else 0.70))     # vertical: arriba de los botones de TikTok / Reels / Shorts
fuente = ImageFont.truetype(F_TXT, TAM); medir = ImageDraw.Draw(Image.new("RGB", (8, 8)))
MAXW = int(W * (0.80 if HORIZ else 0.84))
def grupos(i):
    pal = " ".join(CFG["seg"][i]).split(); T = tiempos[i]; gs, act = [], []
    for k, p in enumerate(pal):
        if act and (len(act) >= 4 or medir.textlength(" ".join([pal[q] for q in act] + [p]), font=fuente) > MAXW): gs.append(act); act = []
        act.append(k)
        if p[-1] in ".!?;:…»": gs.append(act); act = []
    if act: gs.append(act)
    t = lambda k: T[min(k, len(T) - 1)]
    return pal, [(g, t(g[0])[0], t(g[-1])[1]) for g in gs]
GR = [grupos(i) for i in range(N)]
_c = {}
def capa(clave, lineas, tam, y0):
    """lineas = [[(texto, color), ...], ...] -> (rgb, alfa, y) solo de la franja con texto"""
    if clave in _c: return _c[clave]
    f = ImageFont.truetype(F_TXT, tam); lh = int(tam * 1.25); borde = max(5, tam // 10)
    im = Image.new("RGBA", (W, lh * len(lineas) + borde * 4), (0, 0, 0, 0)); d = ImageDraw.Draw(im); esp = d.textlength(" ", font=f)
    for li, l in enumerate(lineas):
        x = (W - sum(d.textlength(p, font=f) for p, _ in l) - esp * (len(l) - 1)) / 2
        for p, c in l:
            d.text((x, borde * 2 + li * lh), p, font=f, fill=c, stroke_width=borde, stroke_fill=(12, 12, 16, 235)); x += d.textlength(p, font=f) + esp
    a = np.asarray(im); _c[clave] = (a[..., :3].astype(np.float32), a[..., 3:].astype(np.float32) / 255, y0 - im.height // 2)
    return _c[clave]
def pegar(fr, c, m=1.0):
    rgb, al, y = c; y = max(0, min(y, H - rgb.shape[0])); z = fr[y:y + rgb.shape[0]].astype(np.float32); al = al * m
    fr[y:y + rgb.shape[0]] = (z * (1 - al) + rgb * al).astype(np.uint8)
BLANCO, AMAR = (255, 255, 255, 255), (255, 212, 59, 255)
def subtitulo(fr, i, t):
    pal, gs = GR[i]
    for j, (g, a, b) in enumerate(gs):
        sig = gs[j + 1][1] if j + 1 < len(gs) else b + 0.5
        if a - 0.05 <= t < min(sig - 0.05, b + 0.5):
            act = max([k for k in g if tiempos[i][min(k, len(tiempos[i]) - 1)][0] - 0.04 <= t] or [g[0]])
            pegar(fr, capa(("s", i, j, act), [[(pal[k], AMAR if k == act else BLANCO) for k in g]], TAM, YSUB)); return
def ajustar(txt, tam):
    f = ImageFont.truetype(F_TXT, tam); ls, act = [], []
    for p in txt.split():
        if act and medir.textlength(" ".join(act + [p]), font=f) > MAXW: ls.append(act); act = []
        act.append(p)
    return [[(p, BLANCO) for p in l] for l in ls + [act]]

def imagen(i, tl):
    fs = CL[i]; largo = (INI[i + 1] if i < N - 1 else FIN) - INI[i] + FADE
    lento = min(max(largo * 24 / len(fs), 1.0), 1.5)          # cámara lenta suave como máximo, nunca hacia atrás
    return llenar(fs[min(int(max(tl, 0) * 24 / lento), len(fs) - 1)])

SALIDA = D + "video-final.mp4"
pipe = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", D + "voz_total2.wav",
    "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-t", f"{FIN:.2f}", "-movflags", "+faststart", SALIDA], stdin=subprocess.PIPE)
TIT = ajustar(CFG["titulo"], int(TAM * 1.35)); Y_TIT = int(H * (0.30 if HORIZ else 0.24))
for n in range(int(FIN * FPS)):
    t = n / FPS; i = max([j for j in range(N) if INI[j] <= t] or [0]); tl = t - INI[i]
    fr = imagen(i, tl).copy()
    if i > 0 and tl < FADE: fr = cv2.addWeighted(fr, tl / FADE, imagen(i - 1, t - INI[i - 1]), 1 - tl / FADE, 0)
    if t < 3.2: pegar(fr, capa("titulo", TIT, int(TAM * 1.35), Y_TIT), min(1, t / 0.3, (3.2 - t) / 0.4))
    subtitulo(fr, i, tl)
    g = min(1.0, (FIN - t) / 0.7)
    if g < 1: fr = cv2.convertScaleAbs(fr, alpha=max(g, 0))
    pipe.stdin.write(fr.tobytes())
pipe.stdin.close()
if pipe.wait(): raise RuntimeError("ffmpeg no pudo armar el video")
print("listo cine", round(FIN, 1), "s")
