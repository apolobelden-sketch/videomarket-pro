// Función "cazador": Cazador de Necesidades (versión Claude, basada en la idea de Bibi).
// Cada día busca lo que la gente en México pregunta y no encuentra, lo agrupa en problemas,
// lo califican DOS IAs (Groq y Gemini), revisa si ya hay apps en la App Store y manda las 3 mejores por Telegram.
// POST ?accion=cazar    (cron diario) -> corre todo y manda el reporte
// POST ?accion=probar   -> corre todo pero NO manda Telegram ni guarda (para revisar)
// POST ?accion=fuentes  -> solo prueba qué fuentes responden
// Todas con cabecera x-interno. Llaves: GROQ_API_KEY y GEMINI_API_KEY (secretos de Supabase). Nada de llaves en el código.
import { createClient } from "npm:@supabase/supabase-js@2.45.4";

const json = (d: unknown, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { "Content-Type": "application/json" } });
const env = (k: string) => (Deno.env.get(k) ?? "").trim();
const YO = "https://pnjglzuxsyahxcbgjwvq.supabase.co/functions/v1/";
const UA = { "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/131 Mobile Safari/537.36" };
const limpiar = (t: string) => String(t || "").replace(/\s+/g, " ").trim();
const espera = (ms: number) => new Promise((r) => setTimeout(r, ms));

type Frase = { texto: string; fuente: string; enlace: string };

// ---------- Semillas: cómo empieza la gente a buscar cuando tiene un problema ----------
const SEMILLAS = [
  "cómo le hago para", "app para", "existe una app que", "hay alguna app para", "necesito una app para",
  "página para", "dónde puedo", "cómo saber si", "cómo calcular", "cuánto cobrar por",
  "cómo cobrar", "cómo tramitar", "cómo sacar mi", "quién me ayuda a", "por qué no puedo",
  "cómo organizar", "cómo ahorrar en", "cómo vender", "cómo encontrar", "qué hacer si",
  "plantilla para", "formato para", "calculadora de", "cómo llevar el control de", "cómo cotizar",
  "cómo hacer un contrato de", "cómo administrar mi", "cómo conseguir clientes para", "lista de precios para", "cómo cobrarle a",
];
const LETRAS = "abcdefghijlmnoprstv".split("");
// Palabras que delatan una necesidad (para Reddit y reseñas)
const NECESIDAD = /(ojal[aá] (existiera|hubiera)|no hay (una )?app|no existe (una )?app|nadie (me )?explica|c[oó]mo le hago|no encuentro|ser[ií]a (genial|bueno) que|me gustar[ií]a que (hubiera|tuviera)|le falta|deber[ií]a tener|no hay manera|no hay forma|qu[eé] dif[ií]cil|qu[eé] complicado|alguien sabe (c[oó]mo|d[oó]nde)|hay alguna (app|p[aá]gina))/i;

// ---------- Fuente 1: lo que la gente escribe en Google desde México (autocompletado, gratis, sin llave) ----------
async function google(q: string): Promise<string[]> {
  const r = await fetch(`https://suggestqueries.google.com/complete/search?client=firefox&hl=es-419&gl=mx&q=${encodeURIComponent(q)}`, { headers: UA, signal: AbortSignal.timeout(10000) });
  if (!r.ok) throw new Error("Google " + r.status);
  const buf = new Uint8Array(await r.arrayBuffer());
  let txt = new TextDecoder("utf-8").decode(buf);
  if (txt.includes("�")) txt = new TextDecoder("latin1").decode(buf);
  const d = JSON.parse(txt);
  return Array.isArray(d?.[1]) ? d[1].map(String) : [];
}
// ---------- Fuente 2: DuckDuckGo (respaldo, mismo tipo de dato) ----------
async function duck(q: string): Promise<string[]> {
  const r = await fetch(`https://duckduckgo.com/ac/?q=${encodeURIComponent(q)}&kl=mx-es&type=list`, { headers: UA, signal: AbortSignal.timeout(10000) });
  if (!r.ok) throw new Error("DuckDuckGo " + r.status);
  const d = await r.json();
  if (Array.isArray(d) && Array.isArray(d[1])) return d[1].map(String);
  if (Array.isArray(d)) return d.map((x: any) => String(x?.phrase || "")).filter(Boolean);
  return [];
}
async function autocompletado(nombre: string, fn: (q: string) => Promise<string[]>, consultas: string[]) {
  const frases: Frase[] = [], vistos = new Set<string>();
  let fallos = 0, ultimoError = "";
  for (let i = 0; i < consultas.length; i += 8) {
    const lote = consultas.slice(i, i + 8);
    const res = await Promise.allSettled(lote.map(fn));
    res.forEach((r, j) => {
      if (r.status === "rejected") { fallos++; ultimoError = String(r.reason?.message || r.reason); return; }
      for (const s of r.value) {
        const t = limpiar(s).toLowerCase();
        if (t.length < 12 || t === lote[j].toLowerCase() || vistos.has(t)) continue;
        vistos.add(t);
        frases.push({ texto: t, fuente: nombre, enlace: `https://www.google.com/search?q=${encodeURIComponent(t)}&gl=mx&hl=es` });
      }
    });
    if (fallos >= 8 && frases.length === 0) break; // la fuente no responde: no insistir
    await espera(250);
  }
  return { frases, fallos, ultimoError };
}

// ---------- Fuente 3: Reddit en español (búsqueda pública; a veces bloquea servidores) ----------
async function reddit() {
  const frases: Frase[] = [];
  const subs = ["mexico", "MexicoFinanciero", "Emprendedores", "Mujico", "programacion", "argentina", "chile", "Colombia"];
  let ultimoError = "";
  for (const s of subs) {
    try {
      const r = await fetch(`https://www.reddit.com/r/${s}/new.json?limit=100&raw_json=1`, { headers: { "User-Agent": "cazador-necesidades/1.0 (by u/edicionesguizar)" }, signal: AbortSignal.timeout(12000) });
      if (!r.ok) { ultimoError = `r/${s} ${r.status}`; if (r.status === 403 || r.status === 429) break; continue; }
      const d = await r.json();
      for (const p of d?.data?.children || []) {
        const t = limpiar(`${p.data?.title || ""}. ${p.data?.selftext || ""}`);
        if (NECESIDAD.test(t)) frases.push({ texto: t.slice(0, 300), fuente: `Reddit r/${s}`, enlace: "https://www.reddit.com" + (p.data?.permalink || "") });
      }
    } catch (e) { ultimoError = String((e as Error).message); }
    await espera(600);
  }
  return { frases, fallos: frases.length ? 0 : 1, ultimoError };
}

// ---------- Fuente 4: reseñas de App Store México (RSS oficial de Apple, gratis) que dicen "le falta…" ----------
async function itunesBuscar(term: string, n = 5) {
  const r = await fetch(`https://itunes.apple.com/search?term=${encodeURIComponent(term)}&country=mx&entity=software&lang=es_mx&limit=${n}`, { headers: UA, signal: AbortSignal.timeout(12000) });
  if (!r.ok) throw new Error("App Store " + r.status);
  return ((await r.json())?.results || []) as any[];
}
async function tiendaResenas() {
  const frases: Frase[] = [];
  let ultimoError = "";
  const busquedas = ["control de gastos", "facturacion", "agenda citas", "inventario", "punto de venta", "cotizaciones", "tareas escolares", "nomina", "presupuesto"];
  await Promise.all(busquedas.map(async (b) => {
    try {
      for (const a of (await itunesBuscar(b, 2))) {
        const r = await fetch(`https://itunes.apple.com/mx/rss/customerreviews/id=${a.trackId}/sortBy=mostRecent/json`, { headers: UA, signal: AbortSignal.timeout(12000) });
        if (!r.ok) continue;
        for (const e of (await r.json())?.feed?.entry || []) {
          const est = Number(e?.["im:rating"]?.label || 0), t = limpiar(e?.content?.label || "");
          if (est >= 2 && est <= 4 && NECESIDAD.test(t)) frases.push({ texto: `[${a.trackName}] ${t.slice(0, 280)}`, fuente: "Reseñas App Store", enlace: a.trackViewUrl });
        }
      }
    } catch (e) { ultimoError = String((e as Error).message); }
  }));
  return { frases, fallos: frases.length ? 0 : 1, ultimoError };
}

// ¿Ya hay apps para esto? Búsqueda real en la App Store de México
async function appsParecidas(consulta: string) {
  try {
    return (await itunesBuscar(consulta, 5)).map((a) => ({ nombre: a.trackName, estrellas: a.averageUserRating ? Number(a.averageUserRating).toFixed(1) : null, opiniones: a.userRatingCount || 0, precio: a.formattedPrice, enlace: a.trackViewUrl }));
  } catch { return null; }
}

// ---------- Las IAs ----------
async function ia(url: string, key: string, modelos: string[], prompt: string, maxTokens = 6000) {
  let ultimo = "";
  for (const modelo of modelos) {
    try {
      const r = await fetch(url, { method: "POST", headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" }, body: JSON.stringify({ model: modelo, messages: [{ role: "user", content: prompt }], temperature: 0.3, max_tokens: maxTokens, response_format: { type: "json_object" } }), signal: AbortSignal.timeout(110000) });
      const d = await r.json().catch(() => ({}));
      const txt = String(d?.choices?.[0]?.message?.content || "").replace(/<think>[\s\S]*?<\/think>/g, "").replace(/^```(json)?|```$/g, "").trim();
      if (r.ok && txt) return { modelo, datos: JSON.parse(txt.slice(txt.indexOf("{"), txt.lastIndexOf("}") + 1)) };
      ultimo = d?.error?.message || `respondió ${r.status}`;
    } catch (e) { ultimo = String((e as Error).message); }
  }
  throw new Error(ultimo.slice(0, 200));
}
const GROQ = "https://api.groq.com/openai/v1/chat/completions";
const GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions";

function promptAgrupar(frases: Frase[], recientes: string[]) {
  const lista = frases.map((f, i) => `${i + 1}. (${f.fuente}) ${f.texto}`).join("\n");
  return `Eres un analista que busca oportunidades de negocio para un emprendedor mexicano que construye apps web gratis (GitHub Pages + Supabase + IA gratis) desde su celular.
Abajo hay frases REALES: búsquedas que la gente en México escribe en Google/DuckDuckGo (si aparecen en el autocompletado es porque mucha gente las busca), publicaciones de Reddit y reseñas de apps.
Tu trabajo:
1. Ignora lo que es solo información general (recetas, chismes, definiciones) o que ya resuelve bien una app famosa (WhatsApp, Google Maps, bancos).
2. Agrupa las frases que muestran el MISMO problema práctico sin buena solución en español. Cada problema necesita al menos 2 frases de evidencia (usa sus números).
3. Prefiere problemas de gente común en México: trámites, dinero, trabajo, negocio pequeño, oficios, escuela, hogar.
4. Prefiere nichos concretos (un oficio, un tipo de negocio, un trámite específico) sobre problemas masivos que ya atacan empresas grandes. Si una empresa grande ya lo resuelve bien, baja "mal_resuelto".
No repitas estos problemas ya reportados: ${recientes.join(" | ") || "ninguno"}.
Devuelve SOLO JSON: {"problemas":[{"problema":"una línea clara","categoria":"tramites|dinero|trabajo|negocio|escuela|hogar|salud|otra","quien":"quién lo sufre, en pocas palabras","evidencia":[1,2,3],"busqueda_play":"2 a 4 palabras para buscar apps parecidas en la tienda","ya_existe":"qué existe hoy y por qué no basta; si no lo sabes, escribe 'no lo sé con certeza'","idea":"la solución en 2 líneas","como_ganar":"cómo ganaría dinero, 1-2 líneas","primer_paso":"lo mínimo para probarlo en una semana","demanda":1-10,"mal_resuelto":1-10,"facil":1-10,"pagaria":1-10}]}
Entre 4 y 8 problemas. Calificaciones honestas: no todo es 8.
Frases:
${lista}`;
}
function promptRevisar(probs: any[]) {
  return `Eres un evaluador escéptico de ideas de negocio en México. Otra IA propuso estas oportunidades. Califica cada una con honestidad (1-10) y di si ya existe una solución conocida y buena en español. No inventes nombres de apps: si no estás seguro, dilo.
Devuelve SOLO JSON: {"revision":[{"n":1,"demanda":1-10,"mal_resuelto":1-10,"facil":1-10,"pagaria":1-10,"comentario":"una línea: qué ya existe o el mayor riesgo"}]}
Oportunidades:
${probs.map((p, i) => `${i + 1}. ${p.problema} — Idea: ${p.idea} — Ya existe (según la otra IA): ${p.ya_existe}`).join("\n")}`;
}
const num = (x: unknown) => { const n = Number(x); return isFinite(n) ? Math.min(10, Math.max(1, n)) : null; };
const prom = (xs: (number | null)[]) => { const v = xs.filter((x): x is number => x != null); return v.length ? Math.round((v.reduce((a, b) => a + b, 0) / v.length) * 10) / 10 : null; };
// La demanda y lo mal resuelto pesan más que lo fácil
const total = (p: any) => prom([p.demanda, p.demanda, p.mal_resuelto, p.mal_resuelto, p.facil, p.pagaria]);

async function telegram(interno: string, texto: string) {
  const r = await fetch(YO + "telegram?accion=interno", { method: "POST", headers: { "Content-Type": "application/json", "x-interno": interno }, body: JSON.stringify({ texto }), signal: AbortSignal.timeout(20000) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok || !d.ok) throw new Error("telegram: " + String(d.error || r.status).slice(0, 200));
}

function reporte(ops: any[], totalFrases: number, conteo: Record<string, number>) {
  const fuentes = Object.entries(conteo).filter(([, n]) => n > 0).map(([k, n]) => `${k} ${n}`).join(", ");
  const l = [`🎯 **Cazador de Necesidades**`, `Revisé ${totalFrases} búsquedas y quejas reales (${fuentes}). Las 3 mejores:`];
  ops.slice(0, 3).forEach((o, i) => {
    l.push(`\n${["1️⃣", "2️⃣", "3️⃣"][i]} **${o.problema}** — ⭐ ${o.puntaje_total}/10`);
    l.push(`👥 ${o.quien}`);
    l.push(`🔎 La gente busca:`);
    for (const e of o.evidencia.slice(0, 3)) l.push(`• "${e.texto.slice(0, 110)}"`);
    l.push(`🧩 Ya existe: ${o.ya_existe}`);
    if (o.apps_parecidas?.length) l.push(`📱 Apps parecidas: ${o.apps_parecidas.slice(0, 3).map((a: any) => `${a.nombre}${a.estrellas ? ` (${a.estrellas}★)` : ""}`).join(", ")}`);
    if (o.comentario_gemini) l.push(`🤔 Segunda opinión: ${o.comentario_gemini}`);
    l.push(`💡 Idea: ${o.idea}`);
    l.push(`💰 Cómo ganar: ${o.como_ganar}`);
    l.push(`🚀 Primer paso: ${o.primer_paso}`);
  });
  l.push(`\nCalificaron dos IAs (Groq y Gemini). Son ideas para validar con gente real antes de construir.`);
  return l.join("\n");
}

Deno.serve(async (req) => {
  const db = createClient(env("SUPABASE_URL"), env("SUPABASE_SERVICE_ROLE_KEY"));
  const { data: conf } = await db.from("director_config").select("valor").eq("clave", "interno_llave").maybeSingle();
  const interno = (conf as any)?.valor || "";
  if (!interno || req.headers.get("x-interno") !== interno) { await espera(800); return json({ error: "No autorizado." }, 401); }
  const accion = new URL(req.url).searchParams.get("accion") || "cazar";
  const t0 = Date.now();
  const conteo: Record<string, number> = {}, errores: Record<string, string> = {};
  try {
    // 1) Juntar frases de todas las fuentes al mismo tiempo
    const dia = new Date().getUTCDate();
    const letras = LETRAS.filter((_, i) => (i + dia) % 3 === 0); // cada día cambia de letras para no repetir
    const consultas = [...SEMILLAS, ...[...SEMILLAS.slice(0, 2), ...SEMILLAS.slice(20, 26)].flatMap((s) => letras.map((x) => `${s} ${x}`))];
    const [g, d, r, p] = await Promise.all([
      autocompletado("Google", google, consultas),
      autocompletado("DuckDuckGo", duck, SEMILLAS),
      reddit(),
      accion === "fuentes" ? Promise.resolve({ frases: [], fallos: 0, ultimoError: "" }) : tiendaResenas(),
    ]);
    const porFuente: [string, any][] = [["Google", g], ["DuckDuckGo", d], ["Reddit", r], ["App Store", p]];
    const vistos = new Set<string>(), frases: Frase[] = [];
    for (const [nombre, res] of porFuente) {
      conteo[nombre] = res.frases.length;
      if (res.ultimoError) errores[nombre] = res.ultimoError.slice(0, 150);
      for (const f of res.frases) { const k = f.texto.slice(0, 80); if (!vistos.has(k)) { vistos.add(k); frases.push(f); } }
    }
    if (accion === "fuentes") return json({ ok: true, conteo, errores, ejemplos: frases.slice(0, 25).map((f) => `${f.fuente}: ${f.texto}`) });
    if (frases.length < 10) throw new Error(`Solo encontré ${frases.length} frases; las fuentes fallaron: ${JSON.stringify(errores)}`);

    // 2) Groq agrupa y califica
    const { data: rec } = await db.from("cazador_oportunidades").select("problema").gte("created_at", new Date(Date.now() - 21 * 86400_000).toISOString()).limit(80);
    const muestra = frases.slice(0, 350);
    const grupo = await ia(GROQ, env("GROQ_API_KEY"), ["openai/gpt-oss-120b", "llama-3.3-70b-versatile"], promptAgrupar(muestra, (rec || []).map((x: any) => x.problema)));
    let probs: any[] = (grupo.datos?.problemas || []).filter((x: any) => x?.problema && Array.isArray(x.evidencia));
    probs = probs.map((x) => ({ ...x, evidencia: x.evidencia.map((n: number) => muestra[Number(n) - 1]).filter(Boolean) })).filter((x) => x.evidencia.length >= 2);
    // Filtro duro contra repetidos: la IA a veces ignora la lista, así que se compara palabra por palabra
    const clave = (t: string) => new Set((t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").match(/[a-z]{4,}/g) || []).map((w) => w.slice(0, 6)));
    const parecido = (a: string, b: string) => { const x = clave(a), y = clave(b); const comun = [...x].filter((w) => y.has(w)).length; return comun / Math.max(1, Math.min(x.size, y.size)); };
    const previos = (rec || []).map((x: any) => String(x.problema));
    probs = probs.filter((x) => !previos.some((p) => parecido(x.problema, p) >= 0.5));
    if (!probs.length) throw new Error("La IA no encontró problemas nuevos con evidencia suficiente.");

    // 3) Gemini da la segunda opinión
    let revision: any[] = [], modeloRevisor = "";
    try {
      const rv = await ia(GEMINI, env("GEMINI_API_KEY"), ["gemini-3.5-flash", "gemini-2.5-flash", "gemini-3.5-flash-lite"], promptRevisar(probs), 3000);
      revision = rv.datos?.revision || []; modeloRevisor = rv.modelo;
    } catch (e) { errores["Gemini"] = String((e as Error).message).slice(0, 150); }

    // 4) Unir puntajes y revisar Google Play
    const ops = await Promise.all(probs.map(async (x, i) => {
      const g1 = { demanda: num(x.demanda), mal_resuelto: num(x.mal_resuelto), facil: num(x.facil), pagaria: num(x.pagaria) };
      const rv = revision.find((y: any) => Number(y.n) === i + 1) || {};
      const g2 = { demanda: num(rv.demanda), mal_resuelto: num(rv.mal_resuelto), facil: num(rv.facil), pagaria: num(rv.pagaria) };
      const final = { demanda: prom([g1.demanda, g2.demanda]), mal_resuelto: prom([g1.mal_resuelto, g2.mal_resuelto]), facil: prom([g1.facil, g2.facil]), pagaria: prom([g1.pagaria, g2.pagaria]) };
      return {
        ...x, ...final,
        puntaje_groq: total(g1), puntaje_gemini: g2.demanda != null ? total(g2) : null, puntaje_total: total(final),
        comentario_gemini: rv.comentario ? limpiar(rv.comentario) : null,
        apps_parecidas: await appsParecidas(x.busqueda_play || x.problema),
      };
    }));
    ops.sort((a, b) => (b.puntaje_total || 0) - (a.puntaje_total || 0));

    if (accion === "probar") return json({ ok: true, conteo, errores, modelos: { agrupa: grupo.modelo, revisa: modeloRevisor }, segundos: (Date.now() - t0) / 1000, reporte: reporte(ops, frases.length, conteo), oportunidades: ops });

    // 5) Guardar y avisar
    await db.from("cazador_oportunidades").insert(ops.map((o) => ({
      problema: o.problema, categoria: o.categoria, quien: o.quien, evidencia: o.evidencia, num_evidencias: o.evidencia.length,
      ya_existe: [o.ya_existe, o.comentario_gemini ? `Segunda opinión: ${o.comentario_gemini}` : ""].filter(Boolean).join(" · "),
      apps_parecidas: o.apps_parecidas, idea: o.idea, como_ganar: o.como_ganar, primer_paso: o.primer_paso,
      puntaje_demanda: o.demanda, puntaje_mal_resuelto: o.mal_resuelto, puntaje_facil: o.facil, puntaje_pagaria: o.pagaria,
      puntaje_groq: o.puntaje_groq, puntaje_gemini: o.puntaje_gemini, puntaje_total: o.puntaje_total,
    })));
    await telegram(interno, reporte(ops, frases.length, conteo));
    await db.from("cazador_corridas").insert({ fuentes: { conteo, errores }, total_frases: frases.length, oportunidades: ops.length, segundos: (Date.now() - t0) / 1000 });
    return json({ ok: true, conteo, errores, oportunidades: ops.length });
  } catch (e) {
    const msg = String((e as Error).message).slice(0, 300);
    await db.from("cazador_corridas").insert({ fuentes: { conteo, errores }, error: msg, segundos: (Date.now() - t0) / 1000 }).then(() => {}, () => {});
    if (accion === "cazar") await telegram(interno, `🎯 **Cazador de Necesidades**\nHoy no pude terminar: ${msg}\nMañana lo intento solo.`).catch(() => {});
    return json({ error: msg, conteo, errores }, 500);
  }
});
