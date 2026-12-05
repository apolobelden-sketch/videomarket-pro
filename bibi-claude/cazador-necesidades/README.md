# Cazador de Necesidades

Un robot que cada mañana busca problemas reales que la gente tiene en
México y Latinoamérica, y te manda las 3 mejores ideas de negocio por
Telegram. Costo cero. Funciona solo, sin que entres a ninguna app.

## 1. Cómo funciona, en pocas líneas

1. Cada día a las 6:00 de la mañana (hora de Hermosillo), GitHub
   despierta solo y corre el programa `cazador.py`.
2. El programa lee quejas nuevas en Reddit, reseñas de Google Play,
   reseñas de App Store y preguntas de Stack Overflow en español.
3. Se queda solo con las que tienen frases de necesidad, como
   "ojalá existiera" o "no hay una app que".
4. La IA gratis de Groq agrupa las quejas parecidas en un problema,
   dice qué existe hoy para resolverlo, propone una idea y le pone
   puntaje del 1 al 10.
5. Las 3 mejores se guardan en Supabase y te llegan por Telegram.
   También se ven en una página web gratis (GitHub Pages).

## 2. Fuentes que revisa y cómo las lee sin pagar

| Fuente | Qué lee | Cómo la lee gratis |
|---|---|---|
| Reddit | Publicaciones nuevas en r/mexico, r/MexicoFinanciero, r/Emprendedores, r/asklatinamerica, r/androidapps, r/iphone, r/productividad, r/Frugal | JSON público de Reddit, sin llave |
| Google Play | Reseñas nuevas de 1 y 2 estrellas en español | Librería gratis `google-play-scraper`, sin llave |
| App Store | Reseñas nuevas de 1 y 2 estrellas en México | RSS público de Apple, sin llave |
| Stack Overflow en español | Preguntas nuevas tipo "cómo hago" | API pública, sin llave (300 consultas al día) |

Para saber si ya existe una solución, el robot busca apps parecidas
en Google Play con las palabras del problema. Eso es un dato real,
no inventado. La IA además dice qué conoce, y si no está segura
escribe "no lo sé con certeza".

## 3. Tablas en Supabase

El archivo `supabase-schema.sql` crea todo. Son 2 tablas:

**oportunidades** (una fila por problema encontrado):
- `id`, `fecha`, `problema`, `categoria`
- `frases` (lista de quejas, cada una con su texto, su enlace y su fuente)
- `num_quejas`, `soluciones_existentes`, `apps_parecidas_play`
- `idea_solucion`, `como_ganar_dinero`
- `puntaje_demanda`, `puntaje_mal_resuelto`, `puntaje_gratis`,
  `puntaje_pagaria`, `puntaje_total` (promedio de los 4)
- `estado` (nueva, revisada, descartada), `created_at`

**revisiones** (registro de cada corrida, para saber si una fuente falló):
- `id`, `fecha`, `fuente`, `revisados`, `encontrados`, `error`, `created_at`

La página web solo puede leer, nunca escribir.

## 4. Código completo

- `cazador.py` — el robot entero (fuentes, IA, puntaje, Supabase, Telegram).
- `requirements.txt` — las 2 librerías que necesita.
- `supabase-schema.sql` — las tablas.
- `.github/workflows/cazador-diario.yml` — lo que lo corre solo cada día.
- `index.html` — la página web donde se ven las oportunidades.
- `ejemplo-reporte-telegram.md` — cómo se ve el mensaje diario.

## 5. Cómo se ejecuta solo cada día

GitHub Actions corre el robot con el horario del archivo
`.github/workflows/cazador-diario.yml`: todos los días a las
13:00 UTC, que son las 6:00 de la mañana en Hermosillo.
También tiene un botón "Run workflow" para probarlo a mano.

### Pasos para ponerlo a andar (una sola vez, desde el celular)

1. **Supabase** (gratis): crea un proyecto en supabase.com. Copia la
   URL del proyecto, la llave `anon` y la llave `service_role`
   (Settings → API). En SQL Editor pega `supabase-schema.sql` y dale Run.
2. **Groq** (gratis): crea una llave en console.groq.com → API Keys.
3. **Telegram**: habla con @BotFather, crea un bot y copia el token.
   Luego habla con @userinfobot y copia tu `chat_id` (tu número de id).
   Manda un mensaje a tu bot primero, para que pueda escribirte.
4. **GitHub**: sube todos los archivos de esta carpeta a un repositorio.
   En Settings → Secrets and variables → Actions, crea estos 5 secretos:
   `SUPABASE_URL`, `SUPABASE_KEY` (la service_role),
   `GROQ_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
   Las llaves nunca van en el código, solo en secretos.
5. **Página web** (opcional): en el repositorio, Settings → Pages →
   Deploy from a branch → main. En `index.html` pon tu URL de
   Supabase y tu llave anónima.
6. **Prueba**: en el repositorio, Actions → Cazador de Necesidades →
   Run workflow. Te debe llegar el primer reporte a Telegram.

GitHub Actions gratis te da 2,000 minutos al mes. Este robot usa
unos 5 minutos al día, o sea unos 150 al mes. Sobra.

## 6. Ejemplo del reporte diario

Está completo en `ejemplo-reporte-telegram.md`. Llega así a Telegram:

> 🎯 Cazador de Necesidades — 05 dic 2026
> 1️⃣ Nadie sabe cuánto cobrar por un trabajo freelance — ⭐ 8.8/10
> 💬 La gente dice: "cómo le hago para saber cuánto cobrar por
> diseñar un logo, no hay una app que me diga" (Reddit, con enlace)
> 🧩 Lo que ya existe: calculadoras sueltas en inglés, nada en español
> 💡 Idea: app que sugiere precio según oficio, ciudad y experiencia
> 💰 Cómo ganar dinero: gratis 3 cálculos al mes, $49 al mes ilimitado

## 7. Limitaciones y qué mejorar después

**Limitaciones de hoy:**
- Reddit a veces bloquea las lecturas sin registro; ese día esa fuente
  da menos quejas, pero las demás siguen.
- Solo lee lo público: no puede leer X, Facebook, TikTok ni grupos
  cerrados de WhatsApp, porque ya no dejan entrar gratis.
- El puntaje es la opinión de la IA, no una encuesta real: antes de
  construir algo, hay que hablar con gente real que tenga ese problema.
- "Lo que ya existe" se revisa con una búsqueda en Play y con lo que
  sabe la IA: hay que verificarlo antes de invertir tiempo o dinero.
- Si Groq no responde un día, no hay reporte ese día; lo intenta solo
  al día siguiente.

**Mejoras para después:**
- Segunda opinión con Gemini gratis y promediar los dos puntajes.
- Agregar comentarios de YouTube, Product Hunt y Google Trends.
- No repetir un problema que ya salió en los últimos 7 días
  (el robot ya lo hace en parte).
- Resumen semanal con los problemas que más se repiten.
- Filtro por tema: finanzas, salud, educación, trabajo.
- Paso de validación: una página simple para ver si la gente se
  registra antes de construir la app.
