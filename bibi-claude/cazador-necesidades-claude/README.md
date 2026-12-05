# Cazador de Necesidades — versión Claude

Basada en la idea y el código de Bibi (`../cazador-necesidades/`), adaptada al entorno de Jairo.
**Ya está funcionando**: función `cazador` en Supabase (proyecto Cerebro ia), corre sola todos los días a las 7:40 pm (hora de Sonora) y manda las 3 mejores oportunidades por Telegram.

## Qué cambió respecto a la versión de Bibi

| Tema | Versión Bibi | Versión Claude |
|---|---|---|
| Dónde corre | GitHub Actions (pide crear secretos en GitHub) | Supabase, con los secretos que Jairo ya tiene. Él no configura nada |
| Fuente principal | Reddit (bloquea servidores: dio error 403 en la prueba) | Autocompletado de Google y DuckDuckGo en México: 975 búsquedas reales en la primera corrida |
| Reseñas | 1 estrella de WhatsApp, BBVA, Spotify (son fallas, no necesidades) | 2 a 4 estrellas de apps de negocio con frases como "le falta…" |
| ¿Ya existe? | google-play-scraper (devolvió vacío en la prueba) | Búsqueda oficial de la App Store de México |
| Calificación | Una IA (Groq) | Groq agrupa y califica, Gemini da una segunda opinión escéptica y se promedian |
| Telegram | Bot nuevo | La función `telegram` que ya existe en el entorno |

## Acciones
- `?accion=cazar` — corre, guarda en `cazador_oportunidades` y manda a Telegram (la usa la tarea diaria)
- `?accion=probar` — corre sin guardar ni mandar
- `?accion=fuentes` — solo revisa qué fuentes responden

Cada corrida queda en `cazador_corridas` con cuántas frases dio cada fuente y sus errores.

## Revisión a fondo (4-dic-2026)
- Función nueva `inspector`: lee el código público de una página (y sus archivos propios) y detecta qué IA, chat, anuncios, medición y tecnología usa. También vuelve a preguntar a Google si cada búsqueda de evidencia es real (`?accion=verificar`).
- Resultado: las 28 búsquedas de las 3 primeras oportunidades se confirmaron con Google (casi todas en el lugar 1 o 2).
- Se encontró que la IA repetía problemas ya reportados; se agregó un filtro por palabras que los descarta aunque la IA no obedezca.
