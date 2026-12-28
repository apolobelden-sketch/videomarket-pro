# "El último taco de don Beto" v3: 20 tomas cortas con personajes y puesto fijos, cortes directos y las MISMAS voces de la v1 (cortadas en los silencios).
# El cuaderno define antes ELEGIDAS = [variante de cada toma] y RAIZ (carpeta del motor en GitHub).
import json, os, urllib.request
_S = "https://pnjglzuxsyahxcbgjwvq.supabase.co/storage/v1/object/public/"
_V = _S + "cuentos-audio/videos/ultimo-taco-don-beto-"
_E = json.loads(urllib.request.urlopen(RAIZ + "guiones/ultimo-taco-don-beto-v3.escenas.json", timeout=60).read().decode())
assert len(ELEGIDAS) == len(_E)
CFG = {"slug": "ultimo-taco-don-beto-v3", "base": _S + "archivos/videos-ia/don-beto-v3/", "voz": _V, "tomas": True, "armado": "cine", "formato": "vertical",
 "fade": 0, "pausa": 0.2,
 "titulo": "El último taco de don Beto", "titulo_lineas": ["EL ÚLTIMO TACO", "DE DON BETO"], "titulo_tam": 89, "subtitulo": "Historia corta", "cierre": "",
 "estilo": ", photorealistic live action footage, slow subtle natural human motion, cinematic light, static camera",
 "neg": "talking, open mouth, blurry, distorted, deformed face, deformed hands, extra limbs, extra fingers, new hands appearing, objects morphing, new objects appearing, fast motion, camera shake, thick smoke, text, letters, words, watermark, low quality, flicker",
 "dibujos": [f"t{i + 1}-{v}" for i, v in enumerate(ELEGIDAS)], "movimientos": [e["movimientos"] for e in _E], "seg": [e["lineas"] for e in _E],
 "clips": globals().get("CLIPS") or {}}

def _voces(D):
    import wave
    orig = {}
    for i, e in enumerate(_E, 1):
        o, a, z = e["voz"]
        if o not in orig:
            urllib.request.urlretrieve(_V + f"{o}.wav", f"/tmp/o{o}.wav")
            with wave.open(f"/tmp/o{o}.wav") as w: orig[o] = (w.getframerate(), w.readframes(w.getnframes()), json.load(urllib.request.urlopen(_V + f"{o}.tiempos.json"))["t"])
        sr, x, T = orig[o]
        assert z < len(T) and z - a + 1 == len(" ".join(e["lineas"]).split()), f"voz {i}"
        ini = 0 if a == 0 else (T[a - 1][1] + T[a][0]) / 2                       # corte a la mitad del silencio entre frases
        fin = len(x) / 2 / sr if z == len(T) - 1 else (T[z][1] + T[z + 1][0]) / 2
        with wave.open(D + f"voz-{i}.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x[int(ini * sr) * 2:int(fin * sr) * 2])
        json.dump({"t": [[max(p - ini, 0), max(q - ini, 0)] for p, q in T[a:z + 1]]}, open(D + f"voz-{i}.tiempos.json", "w"))
import sys as _s
if len(_s.argv) <= 3 or _s.argv[1] != "trabajador": _voces("/kaggle/working/")
