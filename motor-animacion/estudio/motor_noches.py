# Ediciones Guizar - MOTOR "NOCHES" (audiolibros para dormir): escena realista en bucle + voz + lluvia propia.
# Corre en Kaggle SIN GPU. Pide el movimiento a Wan 2.2 (Hugging Face ZeroGPU); si no hay cuota, usa lluvia propia por codigo.
# Antes se antepone: CFG = {slug, titulo, subtitulo, cierre:[l1,l2], escenas:[{img,prompt,lluvia,piso}], voces:[url], orden:[i], tempo}
import os, sys, subprocess, json, time, shutil, traceback, urllib.request
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
OUT = CFG.get("salida", "/kaggle/working/"); FF = shutil.which("ffmpeg") or __import__("imageio_ffmpeg").get_ffmpeg_exe()
W, H, FPS = 1920, 1080, 24
info = {"clips": {}}
def log(*a):
    s = time.strftime("%H:%M:%S ") + " ".join(map(str, a)); print(s, flush=True); open(OUT + "log.txt", "a").write(s + "\n")
def ff(*a): subprocess.run([FF, "-v", "error", "-y", *map(str, a)], check=True)
def bajar(u, d):
    if u.startswith("http"):
        rq = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}); open(d, "wb").write(urllib.request.urlopen(rq, timeout=90).read())
    else: shutil.copy(u, d)
    return d
def escribir_video(cuadros, d):
    p = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-pix_fmt", "yuv420p", d], stdin=subprocess.PIPE)
    for c in cuadros: p.stdin.write(cv2.cvtColor(c, cv2.COLOR_BGR2RGB).tobytes())
    p.stdin.close(); p.wait()

# ---------- movimiento con IA ----------
def clip_ia(i, e, img):
    if CFG.get("sin_ia"): return None
    from gradio_client import Client, handle_file
    chico = OUT + f"in{i}.jpg"; Image.open(img).convert("RGB").resize((832, 464), Image.LANCZOS).save(chico, quality=96)
    neg = "camera movement, zoom, pan, people, text, flicker, morphing, lightning, blurry"
    for intento in range(CFG.get("intentos", 3)):
        for sid in ("mcp-tools/wan-2-2-first-last-frame", "zerogpu-aoti/wan2-2-fp8da-aoti-faster"):
            try:
                c = Client(sid, verbose=False); t = time.time()
                if "first-last" in sid: r = c.predict(start_image_pil=handle_file(chico), end_image_pil=handle_file(chico), prompt=e["prompt"], negative_prompt=neg, duration_seconds=5, steps=8, api_name="/generate_video")
                else: r = c.predict(input_image=handle_file(chico), prompt=e["prompt"], negative_prompt=neg, duration_seconds=5, steps=6, api_name="/generate_video")
                p = r[0] if isinstance(r, (list, tuple)) else r
                if isinstance(p, dict): p = p.get("video") or p.get("path")
                d = OUT + f"crudo{i}.mp4"; shutil.copy(p, d); log("escena", i, "IA:", sid, round(time.time() - t), "s"); return d
            except Exception as ex: log("escena", i, sid, "fallo:", str(ex)[:300])
        if intento + 1 < CFG.get("intentos", 3): time.sleep(420)
    return None
def bucle_ia(crudo, img, d):
    tmp = OUT + "c24.mp4"; ff("-i", crudo, "-vf", f"fps={FPS}", "-an", "-crf", "10", tmp)
    cap = cv2.VideoCapture(tmp); F = []
    while True:
        ok, f = cap.read()
        if not ok: break
        F.append(f)
    A = np.stack(F).astype(np.float32); med = A.mean(0); des = A.std(0).mean(2)
    if (np.abs(A[1:] - A[:-1]).mean() < .25): raise RuntimeError("el clip casi no se mueve")
    # nitidez: lo quieto se toma de la foto original; lo que se mueve, de la IA
    o = cv2.resize(cv2.imread(img), (W, H), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
    up = lambda x: cv2.resize(x, (W, H), interpolation=cv2.INTER_CUBIC)
    m = up(cv2.GaussianBlur(np.clip((des - 5) / 9, 0, 1), (0, 0), 3))[..., None]; mu = up(med)
    tono = up(cv2.GaussianBlur(cv2.resize(o, (med.shape[1], med.shape[0]), interpolation=cv2.INTER_AREA) - med, (0, 0), 25))
    K = 16; n = len(A) - K
    def g():
        for k in range(n):
            a = A[k] if k >= K else A[k] * (k / K) + A[n + k] * (1 - k / K)
            u = up(a); yield np.clip((o + u - mu) * (1 - m) + (u + tono) * m, 0, 255).astype(np.uint8)
    escribir_video(g(), d); info["clips"][os.path.basename(d)] = {"modo": "ia", "cuadros": n, "diff_medio": float(np.abs(A[1:] - A[:-1]).mean())}

# ---------- respaldo: lluvia propia ----------
def bucle_propio(e, img, d, seg=8):
    o = cv2.resize(cv2.imread(img), (W, H), interpolation=cv2.INTER_LANCZOS4); n = seg * FPS; r = np.random.default_rng(3)
    def masc(pol, bl):
        z = np.zeros((H, W), np.float32); cv2.fillPoly(z, [(np.array(pol) * [W, H]).astype(np.int32)], 1.0); return cv2.GaussianBlur(z, (0, 0), bl)
    ml = masc(e["lluvia"], 14); mp = masc(e["piso"], 22)
    capas = []
    for cant, lar, vel, gr, al in ((420, 26, 2, 1, .30), (190, 60, 3, 1, .42), (60, 120, 4, 2, .30)):
        z = np.zeros((H, W), np.uint8)
        for x, y, a in zip(r.integers(0, W, cant), r.integers(0, H, cant), r.uniform(.35, 1, cant)):
            for s in (-H, 0, H): cv2.line(z, (int(x), int(y + s)), (int(x) - lar // 14, int(y + s + lar)), int(255 * a), gr, cv2.LINE_AA)
        capas.append((cv2.GaussianBlur(z, (0, 0), .7).astype(np.float32) / 255 * al, vel * seg / 2))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); w = 2 * np.pi / n
    ond = [(r.uniform(.02, .06), r.uniform(.08, .2), int(r.integers(4, 13)), r.uniform(0, 6.28)) for _ in range(5)]
    gotas = [(r.uniform(0, W), r.uniform(0, H), int(r.integers(0, n)), r.uniform(18, 46)) for _ in range(900)]
    gotas = [g for g in gotas if mp[int(g[1]), int(g[0])] > .6]
    def cuadros():
        for k in range(n):
            dy = sum(np.sin(xx * a + yy * b + w * v * k + f) for a, b, v, f in ond) * 1.5 * mp
            f = cv2.remap(o, xx + dy * .5, yy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
            f *= (1 + .10 * mp * np.clip(dy, -2, 2) / 2)[..., None]
            ll = sum(np.roll(z, int(round(k * v * H / n)), 0) for z, v in capas) * ml
            an = np.zeros((H, W), np.uint8)
            for x, y, t0, R in gotas:
                q = ((k - t0) % n) / 14
                if q < 1: cv2.ellipse(an, (int(x), int(y)), (int(4 + R * q), int(1 + R * q * .3)), 0, 0, 360, int(120 * (1 - q)), 1, cv2.LINE_AA)
            f += (ll[..., None] * np.array([235, 215, 190], np.float32)) + (an.astype(np.float32) * mp)[..., None] * .55
            f *= 1 + .012 * np.sin(w * 3 * k) + .008 * np.sin(w * 7 * k)
            yield np.clip(f, 0, 255).astype(np.uint8)
    escribir_video(cuadros(), d); info["clips"][os.path.basename(d)] = {"modo": "propio", "cuadros": n}

# ---------- lluvia sonora (sintetizada, sin derechos de terceros) ----------
def lluvia(d, T=60, X=4, sr=44100):
    from scipy.signal import butter, sosfilt, fftconvolve
    from scipy.io import wavfile
    n = sr * (T + X); r = np.random.default_rng(7); com = r.normal(size=n); t = np.arange(n) / sr; sal = []
    bp = lambda x, a, b, o=2: sosfilt(butter(o, [a, b], "band", fs=sr, output="sos"), x)
    for c in range(2):
        z = .6 * r.normal(size=n) + .4 * com
        base = (.55 * bp(z, 300, 2600) + .22 * bp(z, 2600, 7500, 1) + .5 * bp(z, 90, 400)) * (1 + .12 * np.sin(2 * np.pi * t / 15 + c))
        imp = np.zeros(n); k = T * 55; imp[r.integers(0, n, k)] = r.pareto(3, k).clip(0, 4); ti = np.arange(int(.05 * sr)) / sr
        tin = fftconvolve(imp, sum(a * np.sin(2 * np.pi * f * ti) * np.exp(-ti * q) for a, f, q in ((1, 1150, 130), (.6, 1830, 170), (.4, 720, 90))))[:n]
        g = np.zeros(n)
        for p in r.integers(0, n - sr, int(T * .9)):
            q = np.arange(int(.09 * sr)) / sr; f = r.uniform(450, 900); g[p:p + len(q)] += r.uniform(.2, .7) * np.sin(2 * np.pi * (f * q + f * 3 * q * q)) * np.exp(-q * 45)
        sal.append(base / base.std() * .1 + tin / tin.std() * .018 + g * .05)
    x = np.stack(sal, 1); m = X * sr; f = np.linspace(0, np.pi / 2, m)[:, None]; y = x[:T * sr].copy(); y[:m] = x[:m] * np.sin(f) + x[T * sr:] * np.cos(f)
    wavfile.write(d, sr, (y / np.abs(y).max() * .7 * 32767).astype(np.int16))
def dur(p):
    from scipy.io import wavfile
    sr, x = wavfile.read(p); return len(x) / sr

def letrero(lineas, d):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); som = Image.new("L", (W, H), 0)
    try: fu = bajar("https://raw.githubusercontent.com/google/fonts/main/ofl/lora/Lora%5Bwght%5D.ttf", OUT + "f.ttf")
    except Exception: fu = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
    alto = sum(int(t * 1.35) for _, t, _ in lineas); y = (H - alto) // 2; pos = []
    for tx, t, col in lineas:
        fo = ImageFont.truetype(fu, t); x = (W - fo.getlength(tx)) / 2; pos.append((x, y, tx, fo, col)); ImageDraw.Draw(som).text((x, y), tx, font=fo, fill=255, stroke_width=10, stroke_fill=255); y += int(t * 1.35)
    s = cv2.GaussianBlur(np.array(som), (0, 0), 16); s = np.clip(s.astype(np.float32) * 1.1, 0, 205).astype(np.uint8)
    im.putalpha(Image.fromarray(s)); dr = ImageDraw.Draw(im)
    for x, y, tx, fo, col in pos: dr.text((x, y), tx, font=fo, fill=col)
    im.save(d)

def main():
    t0 = time.time(); bucles = []
    for i, e in enumerate(CFG["escenas"]):
        img = bajar(e["img"], OUT + f"img{i}.jpg"); d = OUT + f"bucle{i}.mp4"
        try:
            c = clip_ia(i, e, img)
            if not c: raise RuntimeError("sin clip de IA")
            bucle_ia(c, img, d)
        except Exception as ex: log("escena", i, "uso lluvia propia:", str(ex)[:200]); bucle_propio(e, img, d)
        bucles.append(d); log("bucle", i, info["clips"].get(f"bucle{i}.mp4"))
    vs = []
    for i, u in enumerate(CFG["voces"]):
        a = bajar(u, OUT + f"v{i}.wav"); b = OUT + f"vv{i}.wav"
        ff("-i", a, "-af", f"highpass=f=60,atempo={CFG.get('tempo', .92)},loudnorm=I=-18:TP=-2:LRA=9", "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", b); vs.append(b)
    ini, pausa, fin = 8.0, 3.0, 16.0; D = [dur(v) for v in vs]; ent = []; t = ini
    for x in D: ent.append(t); t += x + pausa
    fv = t - pausa; tot = round(fv + fin, 2); lluvia(OUT + "lluvia.wav")
    # voz
    inp = sum((["-i", v] for v in vs), []); fc = "".join(f"[{i}]adelay={int(s * 1000)}:all=1[a{i}];" for i, s in enumerate(ent))
    vol = f"if(lt(t,{ini - 3}),.26,if(lt(t,{ini}),.26-.16*(t-{ini - 3})/3,if(lt(t,{fv}),.10,min(.24,.10+.14*(t-{fv})/6))))"
    fc += f"[{len(vs)}]volume='{vol}':eval=frame[ll];" + "".join(f"[a{i}]" for i in range(len(vs))) + f"[ll]amix=inputs={len(vs) + 1}:normalize=0:duration=longest,atrim=0:{tot},afade=t=in:d=2,afade=t=out:st={tot - 7}:d=7,alimiter=limit=.89:level=0[o]"
    ff(*inp, "-stream_loop", "-1", "-t", tot, "-i", OUT + "lluvia.wav", "-filter_complex", fc, "-map", "[o]", "-ar", "48000", OUT + "mezcla.wav")
    # imagen
    crema, oro = (255, 244, 222, 255), (242, 196, 112, 255)
    letrero([("NOCHES DE LLUVIA CON LENCHO", 40, oro)] + [(x, 92, crema) for x in CFG["titulo"]] + [("Escrito por Jairo Guizar", 38, crema)], OUT + "t1.png")
    letrero([(x, 66, crema) for x in CFG["cierre"]] + [("Ediciones Guizar", 40, oro)], OUT + "t2.png")
    X = 2.5; cor = [0] + [s - pausa / 2 for s in ent[1:]] + [tot]; seg = [cor[k + 1] - cor[k] + (X if k < len(vs) - 1 else 0) for k in range(len(vs))]
    inp = sum((["-stream_loop", "-1", "-t", round(s, 3), "-i", bucles[CFG["orden"][k]]] for k, s in enumerate(seg)), [])
    fc = "".join(f"[{k}]fps={FPS},settb=AVTB,format=yuv420p[s{k}];" for k in range(len(seg))); prev = "s0"
    for k in range(1, len(seg)): fc += f"[{prev}][s{k}]xfade=transition=fade:duration={X}:offset={round(cor[k], 3)}[x{k}];"; prev = f"x{k}"
    n = len(seg)
    fc += f"[{n}]fade=t=in:st=1.5:d=1.5:alpha=1,fade=t=out:st={ini + 3}:d=2:alpha=1[l1];[{n + 1}]fade=t=in:st={fv + 1}:d=2:alpha=1[l2];"
    fc += f"[{prev}][l1]overlay=enable='lt(t,{ini + 6})'[q];[q][l2]overlay=enable='gt(t,{fv})',noise=alls=3:allf=t,fade=t=in:d=2,fade=t=out:st={tot - 5}:d=5[o]"
    ff(*inp, "-loop", "1", "-r", FPS, "-t", tot, "-i", OUT + "t1.png", "-loop", "1", "-r", FPS, "-t", tot, "-i", OUT + "t2.png", "-i", OUT + "mezcla.wav", "-filter_complex", fc, "-map", "[o]", "-map", f"{n + 2}:a", "-t", tot,
       "-c:v", "libx264", "-preset", "veryfast", "-b:v", "2100k", "-maxrate", "3500k", "-bufsize", "7000k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", OUT + "video-final.mp4")
    info.update(total=tot, entradas=ent, fin_voz=fv, duraciones=D, bytes=os.path.getsize(OUT + "video-final.mp4"))
    log("LISTO", json.dumps(info), "min:", round((time.time() - t0) / 60, 1))
try: main()
except Exception: log("ERROR", traceback.format_exc()[-2500:])
for f in os.listdir(OUT):
    if f not in ("video-final.mp4", "log.txt", "motor_noches.py", "crudo0.mp4", "crudo1.mp4") and not CFG.get("conservar"):
        try: os.remove(OUT + f)
        except Exception: pass
