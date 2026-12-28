import json
_S = "https://pnjglzuxsyahxcbgjwvq.supabase.co/storage/v1/object/public/"
_L = _S + "archivos/libros/videos/ultimo-taco-don-beto/"
_K = _S + "archivos/videos-ia/ultimo-taco-don-beto/"
_C = "https://res.cloudinary.com/dgdw8fbku/image/upload/"
_V = _S + "cuentos-audio/videos/ultimo-taco-don-beto-"
# (texto, movimiento, clip ya hecho, imagen, (voz original, primera palabra, ultima palabra, corte inicio, corte fin))
_T = [
 (["Esa noche, don Beto encendió su comal por última vez.", "Cuarenta años, y hasta aquí llegamos."], "", "clip-e1.mp4", "", (1, 0, None, 0, None)),
 (["Las sillas estaban vacías y ya debía tres meses de renta."], "The old man sits still with his hands resting on his lap, breathing slowly, looking down sadly.", "", _L + "e2-v2.jpg", (2, 0, 10, 0, 5.64)),
 (["Nadie llegaba hasta esa calle."], "The light bulb of the taco cart sways very slightly, soft reflections shimmer on the wet pavement, the street stays empty.", "", _C + "ediciones-guizar/videos-ia/don-beto-2b.jpg", (2, 11, 15, 5.64, None)),
 (["Ya iba a apagar la lumbre, cuando se acercó un joven de traje.", "Buenas noches. ¿Todavía me vende un taco?"], "", "clip-e3.mp4", "", (3, 0, None, 0, None)),
 (["Claro que sí, hijo. Con doble tortilla, como debe ser."], "The old man smiles warmly and nods gently while he holds the plate still at chest height.", "", _L + "e4-v4.jpg", (4, 0, 9, 0, 4.88)),
 (["El muchacho no decía nada."], "The young man looks down at the plate in silence, breathing slowly, his hands stay still on the counter.", "", _C + "ediciones-guizar/videos-ia/don-beto-4b.jpg", (4, 10, 14, 4.88, None)),
 (["Dio la primera mordida y cerró los ojos.", "Le corrían las lágrimas, y no era por la salsa."], "", "clip-e5.mp4", "", (5, 0, None, 0, None)),
 (["¿Está muy picoso, hijo?", "No, don Beto. Sabe igualito que cuando yo era niño."], "", "clip-e6.mp4", "", (6, 0, None, 0, None)),
 (["Hace veinte años, un niño con hambre se paraba en esa esquina.", "Don Beto, ¿me regala un taquito?", "Y él nunca le cobró."], "", "clip-e7.mp4", "", (7, 0, None, 0, None)),
 (["El joven le entregó un sobre: un año entero de renta pagada.", "Ahora me toca a mí, don Beto."], "", "clip-e8.mp4", "", (8, 0, None, 0, None)),
 (["¡Don Beto, me da tres de asada!"], "The woman smiles and speaks cheerfully, the people behind her smile and move softly.", "", _C + "c_crop,g_north_west,w_540,h_960,x_0,y_180/ediciones-guizar/videos-ia/don-beto-9a.jpg", (9, 0, 6, 0, 2.4)),
 (["Esa noche el comal no se apagó."], "Gentle steam rises from the tortillas and the meat sizzles softly, the small flame flickers under the griddle.", "", _C + "ediciones-guizar/videos-ia/don-beto-9b.jpg", (9, 7, 13, 2.4, 5.6)),
 (["Lo que das con el corazón, siempre regresa."], "The old man smiles with quiet pride and breathes calmly, his arms stay down, a little thin steam rises.", "", _L + "e9-v4.jpg", (9, 14, 21, 5.6, None)),
]
CFG = {"slug": "ultimo-taco-don-beto-v2", "base": _L, "voz": _V, "tomas": True, "armado": "cine", "formato": "vertical",
 "titulo": "El último taco de don Beto", "titulo_lineas": ["EL ÚLTIMO TACO", "DE DON BETO"], "titulo_tam": 89, "subtitulo": "Historia corta", "cierre": "",
 "estilo": ", photorealistic live action footage, slow subtle natural human motion, cinematic light, static camera",
 "neg": "blurry, distorted, deformed face, deformed hands, extra limbs, extra fingers, objects morphing, new objects appearing, fast motion, camera shake, thick smoke, text, letters, words, watermark, low quality, flicker",
 "dibujos": [t[3].split("/")[-1].replace(".jpg", "") or "x" for t in _T], "movimientos": [[t[1] or "still"] for t in _T], "seg": [t[0] for t in _T],
 "clips": {f"e{i+1}": _K + t[2] for i, t in enumerate(_T) if t[2]}, "imagenes": {f"e{i+1}": t[3] for i, t in enumerate(_T) if t[3]}}

def _voces(D):
    """Parte la voz original en las tomas nuevas (misma grabación, solo cortada en los silencios)."""
    import urllib.request, wave, os
    for i, t in enumerate(_T, 1):
        o, a, z, ini, fin = t[4]
        if os.path.exists(D + f"voz-{i}.tiempos.json"): continue
        w0, j0 = f"/tmp/o{o}.wav", f"/tmp/o{o}.json"
        if not os.path.exists(w0): urllib.request.urlretrieve(_V + f"{o}.wav", w0); urllib.request.urlretrieve(_V + f"{o}.tiempos.json", j0)
        T = json.load(open(j0))["t"]; T = T[a:(None if z is None else z + 1)]
        assert len(T) == len(" ".join(t[0]).split()), f"voz {i}: {len(T)} tiempos"
        with wave.open(w0) as w: sr = w.getframerate(); x = w.readframes(w.getnframes())
        x = x[int(ini * sr) * 2:(None if fin is None else int(fin * sr) * 2)]
        with wave.open(D + f"voz-{i}.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x)
        json.dump({"t": [[max(p - ini, 0), max(q - ini, 0)] for p, q in T]}, open(D + f"voz-{i}.tiempos.json", "w"))
import sys as _s
if len(_s.argv) <= 3 or _s.argv[1] != "trabajador": _voces("/kaggle/working/")
