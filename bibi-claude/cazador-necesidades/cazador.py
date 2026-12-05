#!/usr/bin/env python3
"""
Cazador de Necesidades
Cada día busca quejas reales en español, las agrupa en problemas,
les pone puntaje y manda las 3 mejores por Telegram.
Todo gratis: Reddit, Google Play, App Store, Stack Overflow,
Groq (IA), Supabase y Telegram. Las llaves viven en los secretos
de GitHub, nunca en este archivo.
"""
import os
import re
import json
import requests
from datetime import datetime, timedelta, timezone

# ---------- Llaves (vienen de GitHub Secrets, no se escriben aquí) ----------
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")          # llave service_role
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

HEADERS_WEB = {
    "User-Agent": "CazadorDeNecesidades/1.0 (proyecto personal, sin fines comerciales)"
}

# ---------- Frases que delatan una necesidad ----------
FRASES = [
    "ojalá existiera", "ojalá hubiera", "no hay una app que",
    "no existe una app", "nadie me explica", "qué difícil es",
    "cómo le hago para", "cómo hago para", "no encuentro",
    "sería genial que", "alguien sabe cómo", "estoy harto de",
    "no hay forma de", "por qué no existe", "me gustaría que hubiera",
    "qué complicado es", "no hay manera de", "falta una app",
    "no hay nada que", "qué lata",
]
PATRON = re.compile("|".join(re.escape(f) for f in FRASES), re.IGNORECASE)

SUBREDDITS = ["mexico", "MexicoFinanciero", "Emprendedores",
              "asklatinamerica", "androidapps", "iphone",
              "productividad", "Frugal"]

# Apps para leer sus reseñas en Google Play (id de la app en Play)
APPS_PLAY = [
    "com.whatsapp", "com.instagram.android", "com.mercadolibre",
    "com.bbva.bbvaMovil", "com.nu.production", "com.rappi.user",
    "com.spotify.music", "com.google.android.apps.maps",
]

# Apps para leer sus reseñas en App Store (nombre, id numérico de Apple)
APPS_APPLE = [
    ("WhatsApp", "310633997"),
    ("Instagram", "389801252"),
    ("TikTok", "835599320"),
    ("Mercado Libre", "463571110"),
]

MAX_QUEJAS = 120  # cuántas quejas se le pasan a la IA como máximo


def es_queja(texto):
    """True si el texto tiene una frase de necesidad."""
    return bool(texto) and bool(PATRON.search(texto))


def limpiar(texto):
    """Quita saltos de línea y espacios de más."""
    return re.sub(r"\s+", " ", texto or "").strip()


# ---------- Fuente 1: Reddit (JSON público, sin llave) ----------
def buscar_reddit():
    quejas = []
    for sub in SUBREDDITS:
        for base in ("https://www.reddit.com", "https://old.reddit.com"):
            try:
                url = f"{base}/r/{sub}/new.json?limit=50"
                r = requests.get(url, headers=HEADERS_WEB, timeout=20)
                if r.status_code != 200:
                    continue
                for post in r.json()["data"]["children"]:
                    d = post["data"]
                    texto = limpiar((d.get("title") or "") + ". " + (d.get("selftext") or ""))
                    if es_queja(texto):
                        quejas.append({
                            "texto": texto[:400],
                            "enlace": "https://www.reddit.com" + d.get("permalink", ""),
                            "fuente": f"Reddit r/{sub}",
                        })
                break  # si funcionó, no probar old.reddit.com
            except Exception as e:
                print(f"Reddit r/{sub} falló en {base}: {e}")
    return quejas


# ---------- Fuente 2: reseñas de Google Play (librería gratis, sin llave) ----------
def resenas_play():
    quejas = []
    try:
        from google_play_scraper import reviews, Sort
    except ImportError:
        print("google-play-scraper no instalado, se salta Google Play.")
        return quejas
    for app in APPS_PLAY:
        try:
            res, _ = reviews(app, lang="es", country="mx",
                             sort=Sort.NEWEST, count=40)
            for rv in res:
                texto = limpiar(rv.get("content") or "")
                if rv.get("score", 5) <= 2 and es_queja(texto):
                    quejas.append({
                        "texto": texto[:400],
                        "enlace": f"https://play.google.com/store/apps/details?id={app}",
                        "fuente": f"Google Play ({app})",
                    })
        except Exception as e:
            print(f"Google Play {app} falló: {e}")
    return quejas


# ---------- Fuente 3: reseñas de App Store (RSS público de Apple, sin llave) ----------
def resenas_apple():
    quejas = []
    for nombre, app_id in APPS_APPLE:
        try:
            url = ("https://itunes.apple.com/mx/rss/customerreviews/"
                   f"id={app_id}/sortBy=mostRecent/json")
            r = requests.get(url, headers=HEADERS_WEB, timeout=20)
            if r.status_code != 200:
                continue
            for entry in r.json().get("feed", {}).get("entry", []):
                if "im:rating" not in entry:
                    continue  # la primera entrada es info de la app, no reseña
                try:
                    estrellas = int(entry["im:rating"]["label"])
                except (KeyError, ValueError):
                    continue
                texto = limpiar(entry.get("content", {}).get("label", ""))
                if estrellas <= 2 and es_queja(texto):
                    quejas.append({
                        "texto": texto[:400],
                        "enlace": entry.get("link", {}).get("attributes", {}).get("href", ""),
                        "fuente": f"App Store ({nombre})",
                    })
        except Exception as e:
            print(f"App Store {nombre} falló: {e}")
    return quejas


# ---------- Fuente 4: Stack Overflow en español (API pública, sin llave) ----------
def preguntas_stackoverflow():
    quejas = []
    desde = int((datetime.now(timezone.utc) - timedelta(days=7)).timestamp())
    for frase in ("cómo hago", "no puedo", "existe alguna"):
        try:
            url = ("https://api.stackexchange.com/2.3/search/advanced"
                   f"?order=desc&sort=creation&site=es.stackoverflow"
                   f"&fromdate={desde}&pagesize=25&q={requests.utils.quote(frase)}")
            r = requests.get(url, headers=HEADERS_WEB, timeout=20)
            if r.status_code != 200:
                continue
            for item in r.json().get("items", []):
                titulo = limpiar(item.get("title", ""))
                if es_queja(titulo):
                    quejas.append({
                        "texto": titulo[:400],
                        "enlace": item.get("link", ""),
                        "fuente": "Stack Overflow en español",
                    })
        except Exception as e:
            print(f"Stack Overflow ({frase}) falló: {e}")
    return quejas


# ---------- ¿Ya existe algo parecido? (búsqueda real en Google Play) ----------
def contar_apps_parecidas(problema):
    """Busca apps en Play con palabras del problema. Devuelve (cantidad, nombres)."""
    try:
        from google_play_scraper import search
        palabras = [p for p in re.findall(r"[a-záéíóúñ]{4,}", problema.lower())
                    if p not in ("para", "como", "hacer", "esta", "este", "tengo", "quiero")]
        consulta = " ".join(palabras[:4]) or problema[:30]
        resultados = search(consulta, lang="es", country="mx")
        nombres = [x.get("title", "") for x in resultados[:3]]
        return len(resultados), nombres
    except Exception as e:
        print(f"Búsqueda en Play falló: {e}")
        return 0, []


# ---------- La IA agrupa, explica y califica ----------
def llamar_groq(quejas, ya_registrados):
    lista = "\n".join(
        f"{i + 1}. [{q['fuente']}] {q['texto']} | ENLACE: {q['enlace']}"
        for i, q in enumerate(quejas))
    repetidos = ", ".join(ya_registrados) if ya_registrados else "ninguno"
    prompt = f"""Eres un buscador de ideas de negocio. Te doy quejas reales de
gente en México y Latinoamérica. Agrupa las quejas parecidas en problemas
(usa mínimo 2 quejas por problema, salvo que una sea muy fuerte).
NO repitas estos problemas ya registrados: {repetidos}.
Devuelve SOLO este JSON, sin texto fuera:
{{"problemas": [{{"problema": "en una línea, claro",
"categoria": "finanzas, salud, educación, trabajo, hogar, transporte u otra",
"ejemplos": [1, 2],
"soluciones_existentes": "qué existe hoy para esto; si no lo sabes con certeza escribe 'no lo sé con certeza'",
"idea": "idea de app o negocio en 2 líneas",
"dinero": "cómo ganaría dinero, en 1 o 2 líneas",
"demanda": 1-10 según cuánta gente lo pide,
"mal_resuelto": 1-10 según qué tan mal resuelto está hoy,
"gratis": 1-10 según qué tan fácil es construirlo gratis,
"pagaria": 1-10 según si alguien pagaría por ello}}]}}
Máximo 5 problemas. Quejas:
{lista}"""
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}",
                 "Content-Type": "application/json"},
        json={"model": GROQ_MODEL,
              "messages": [{"role": "user", "content": prompt}],
              "temperature": 0.3,
              "response_format": {"type": "json_object"}},
        timeout=120)
    r.raise_for_status()
    texto = r.json()["choices"][0]["message"]["content"]
    texto = re.sub(r"^```(json)?", "", texto.strip())
    texto = re.sub(r"```$", "", texto.strip())
    return json.loads(texto).get("problemas", [])


# ---------- Guardar en Supabase (API REST, sin librerías extra) ----------
def guardar_supabase(oportunidades):
    if not SUPABASE_URL or not SUPABASE_KEY:
        print("Faltan SUPABASE_URL o SUPABASE_KEY, no se guarda nada.")
        return
    url = f"{SUPABASE_URL}/rest/v1/oportunidades"
    headers = {"apikey": SUPABASE_KEY,
               "Authorization": f"Bearer {SUPABASE_KEY}",
               "Content-Type": "application/json",
               "Prefer": "return=minimal"}
    hoy = datetime.now(timezone.utc).date().isoformat()
    for op in oportunidades:
        fila = {
            "fecha": hoy,
            "problema": op["problema"],
            "categoria": op.get("categoria", ""),
            "frases": op.get("frases", []),
            "num_quejas": len(op.get("frases", [])),
            "soluciones_existentes": op.get("soluciones_existentes", ""),
            "apps_parecidas_play": op.get("apps_parecidas_play", 0),
            "idea_solucion": op.get("idea", ""),
            "como_ganar_dinero": op.get("dinero", ""),
            "puntaje_demanda": op.get("demanda"),
            "puntaje_mal_resuelto": op.get("mal_resuelto"),
            "puntaje_gratis": op.get("gratis"),
            "puntaje_pagaria": op.get("pagaria"),
            "puntaje_total": op.get("puntaje_total"),
        }
        r = requests.post(url, headers=headers, json=fila, timeout=30)
        print("Supabase:", r.status_code, op["problema"][:60])


def problemas_recientes():
    """Problemas de los últimos 7 días, para no repetirlos."""
    if not SUPABASE_URL or not SUPABASE_KEY:
        return []
    try:
        desde = (datetime.now(timezone.utc) - timedelta(days=7)).date().isoformat()
        url = (f"{SUPABASE_URL}/rest/v1/oportunidades"
               f"?select=problema&fecha=gte.{desde}&limit=100")
        headers = {"apikey": SUPABASE_KEY,
                   "Authorization": f"Bearer {SUPABASE_KEY}"}
        r = requests.get(url, headers=headers, timeout=30)
        return [x["problema"] for x in r.json()] if r.status_code == 200 else []
    except Exception as e:
        print(f"No se pudieron leer problemas recientes: {e}")
        return []


def registrar_revision(fuente, revisados, encontrados, error=None):
    if not SUPABASE_URL or not SUPABASE_KEY:
        return
    try:
        url = f"{SUPABASE_URL}/rest/v1/revisiones"
        headers = {"apikey": SUPABASE_KEY,
                   "Authorization": f"Bearer {SUPABASE_KEY}",
                   "Content-Type": "application/json",
                   "Prefer": "return=minimal"}
        requests.post(url, headers=headers, json={
            "fuente": fuente, "revisados": revisados,
            "encontrados": encontrados, "error": error}, timeout=30)
    except Exception as e:
        print(f"No se pudo registrar la revisión: {e}")


# ---------- Telegram ----------
def mandar_telegram(texto):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("Falta Telegram, no se manda nada. Texto que se habría mandado:")
        print(texto)
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    # Telegram acepta máximo 4096 caracteres por mensaje: se parte en trozos.
    trozos, actual = [], ""
    for linea in texto.split("\n"):
        if len(actual) + len(linea) + 1 > 4000:
            trozos.append(actual)
            actual = linea
        else:
            actual += ("\n" if actual else "") + linea
    if actual:
        trozos.append(actual)
    for t in trozos:
        r = requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": t},
                          timeout=30)
        print("Telegram:", r.status_code)


def armar_reporte(oportunidades, total_quejas, hoy):
    lineas = [f"🎯 Cazador de Necesidades — {hoy}",
              "",
              f"Hoy revisé {total_quejas} quejas en Reddit, Google Play, "
              "App Store y Stack Overflow. Las 3 mejores oportunidades:",
              ""]
    medallas = ["1️⃣", "2️⃣", "3️⃣"]
    for i, op in enumerate(oportunidades[:3]):
        lineas += [
            f"{medallas[i]} {op['problema']} — ⭐ {op['puntaje_total']}/10",
            "💬 La gente dice:",
        ]
        for f in op.get("frases", [])[:2]:
            lineas.append(f"• \"{f['texto'][:150]}\" ({f['fuente']})")
            lineas.append(f"  {f['enlace']}")
        lineas += [
            f"🧩 Lo que ya existe: {op.get('soluciones_existentes', '')}",
        ]
        if op.get("apps_parecidas_play"):
            lineas.append(
                f"   En Play hay {op['apps_parecidas_play']} apps parecidas: "
                + ", ".join(op.get("nombres_apps", [])))
        lineas += [
            f"💡 Idea: {op.get('idea', '')}",
            f"💰 Cómo ganar dinero: {op.get('dinero', '')}",
            "",
        ]
    lineas.append("Mañana busco más. Todo queda guardado en la página web.")
    return "\n".join(lineas)


# ---------- Programa principal ----------
def main():
    hoy = datetime.now(timezone.utc).date().strftime("%d %b %Y")
    todas, conteo = [], {}

    for nombre, funcion in [
            ("Reddit", buscar_reddit),
            ("Google Play", resenas_play),
            ("App Store", resenas_apple),
            ("Stack Overflow", preguntas_stackoverflow)]:
        try:
            lista = funcion()
        except Exception as e:
            print(f"{nombre} falló por completo: {e}")
            lista = []
            registrar_revision(nombre, 0, 0, error=str(e)[:200])
        conteo[nombre] = len(lista)
        todas.extend(lista)
        if lista:
            registrar_revision(nombre, len(lista), len(lista))

    print(f"Quejas con frase de necesidad: {len(todas)} {conteo}")
    if len(todas) < 3:
        mandar_telegram(
            f"🎯 Cazador de Necesidades — {hoy}\n\n"
            f"Hoy solo encontré {len(todas)} quejas con frase de necesidad. "
            "No hay 3 oportunidades nuevas. Mañana busco otra vez.")
        return

    quejas = todas[:MAX_QUEJAS]
    try:
        problemas = llamar_groq(quejas, problemas_recientes())
    except Exception as e:
        print(f"Groq falló: {e}")
        mandar_telegram(
            f"🎯 Cazador de Necesidades — {hoy}\n\n"
            "Hoy la IA no respondió, así que no hay reporte. "
            "El robot lo intenta de nuevo mañana solo.")
        return

    oportunidades = []
    for p in problemas:
        try:
            total = round((p["demanda"] + p["mal_resuelto"]
                           + p["gratis"] + p["pagaria"]) / 4, 1)
            frases = [quejas[i - 1] for i in p.get("ejemplos", [])
                      if 1 <= i <= len(quejas)]
            cantidad, nombres = contar_apps_parecidas(p["problema"])
            oportunidades.append({**p, "puntaje_total": total,
                                  "frases": frases,
                                  "apps_parecidas_play": cantidad,
                                  "nombres_apps": nombres})
        except Exception as e:
            print(f"Problema descartado por datos incompletos: {e}")
    oportunidades.sort(key=lambda o: o["puntaje_total"], reverse=True)

    if not oportunidades:
        mandar_telegram(
            f"🎯 Cazador de Necesidades — {hoy}\n\n"
            "Hoy no salió ninguna oportunidad clara. Mañana busco otra vez.")
        return

    guardar_supabase(oportunidades)
    mandar_telegram(armar_reporte(oportunidades, len(todas), hoy))
    print(f"Listo: {len(oportunidades)} oportunidades, top 3 enviado.")


if __name__ == "__main__":
    main()
