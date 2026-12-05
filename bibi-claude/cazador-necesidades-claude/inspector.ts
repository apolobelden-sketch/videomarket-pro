// Función "inspector": revisa a fondo páginas públicas y dice qué tecnología e inteligencia artificial usan.
// POST ?accion=paginas   body {urls:[...]}   -> por página: título, cómo gana dinero (anuncios), IA y chats detectados, tecnología
// POST ?accion=verificar body {frases:[...]} -> vuelve a preguntar a Google si cada búsqueda sigue apareciendo
// Cabecera x-interno. Solo lee lo que cualquier navegador ve: no entra a cuentas ni rompe protecciones.
import { createClient } from "npm:@supabase/supabase-js@2.45.4";

const json = (d: unknown, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { "Content-Type": "application/json" } });
const env = (k: string) => (Deno.env.get(k) ?? "").trim();
const UA = { "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/131 Mobile Safari/537.36", "Accept-Language": "es-MX,es;q=0.9" };

// Huellas: [nombre, tipo, expresión]
const HUELLAS: [string, string, RegExp][] = [
  // Inteligencias artificiales (llamadas directas o SDK en el navegador)
  ["OpenAI / ChatGPT", "IA", /api\.openai\.com|openai\.com\/v1|chatgpt|gpt-4|gpt-5|gpt-3\.5|"openai"/i],
  ["Anthropic / Claude", "IA", /api\.anthropic\.com|claude-(3|4|opus|sonnet|haiku)|anthropic/i],
  ["Google Gemini / Vertex", "IA", /generativelanguage\.googleapis|gemini-(1|2|3)|aiplatform\.googleapis|vertex ?ai/i],
  ["Google Dialogflow", "IA", /dialogflow|df-messenger/i],
  ["Microsoft Copilot / Azure OpenAI", "IA", /openai\.azure\.com|copilot ?studio|botframework|directline/i],
  ["Groq / Llama / Mistral / DeepSeek", "IA", /api\.groq\.com|llama-?3|mistral\.ai|deepseek/i],
  ["Perplexity", "IA", /perplexity\.ai/i],
  ["Hugging Face", "IA", /huggingface\.co|hf\.space/i],
  // Chats y asistentes (muchos traen su propia IA)
  ["Intercom (IA Fin)", "Chat", /widget\.intercom\.io|intercomcdn|intercomSettings/i],
  ["Tidio (IA Lyro)", "Chat", /code\.tidio\.co|tidioChatApi/i],
  ["Zendesk (IA de respuestas)", "Chat", /static\.zdassets\.com|zEmbed|zendesk/i],
  ["HubSpot Chat (IA ChatSpot)", "Chat", /js\.hs-scripts\.com|hubspot/i],
  ["Drift / Salesloft", "Chat", /js\.driftt\.com|drift\.com/i],
  ["Crisp (IA MagicReply)", "Chat", /client\.crisp\.chat|\$crisp/i],
  ["LiveChat / ChatBot.com", "Chat", /cdn\.livechatinc\.com|chatbot\.com/i],
  ["Tawk.to", "Chat", /embed\.tawk\.to/i],
  ["Botpress", "Chat", /botpress/i],
  ["Voiceflow", "Chat", /voiceflow/i],
  ["Chatbase", "Chat", /chatbase\.co/i],
  ["Landbot", "Chat", /landbot/i],
  ["ManyChat", "Chat", /manychat/i],
  ["Freshchat / Freddy AI", "Chat", /wchat\.freshchat|freshworks|freddy/i],
  ["Kommunicate", "Chat", /kommunicate/i],
  ["Botón de WhatsApp", "Chat", /wa\.me\/|api\.whatsapp\.com\/send|joinchat/i],
  // Cómo gana dinero
  ["Google AdSense (anuncios)", "Dinero", /pagead2\.googlesyndication|adsbygoogle/i],
  ["Google Ad Manager (anuncios)", "Dinero", /securepubads|googletag\.cmd/i],
  ["Ezoic / Mediavine / Raptive (anuncios)", "Dinero", /ezoic|mediavine|adthrive|raptive/i],
  ["Amazon / Mercado Libre afiliados", "Dinero", /amzn\.to|amazon\.com\.mx\/.*tag=|mercadolibre\.com\.mx\/.*(matt_|afiliad)|meli\.la/i],
  ["Cobros en línea (Stripe / Mercado Pago / PayPal)", "Dinero", /js\.stripe\.com|sdk\.mercadopago|mercadopago\.com\/checkout|paypal\.com\/sdk/i],
  // Medición
  ["Google Analytics / Tag Manager", "Medición", /googletagmanager\.com|gtag\(|google-analytics\.com/i],
  ["Pixel de Meta (Facebook)", "Medición", /connect\.facebook\.net|fbq\(/i],
  ["Hotjar / Microsoft Clarity (grabación de visitas)", "Medición", /hotjar|clarity\.ms/i],
  ["Pixel de TikTok", "Medición", /analytics\.tiktok\.com|ttq\./i],
  // Construida con
  ["WordPress", "Tecnología", /wp-content|wp-includes/i],
  ["Next.js (React)", "Tecnología", /_next\/static|__NEXT_DATA__/i],
  ["Nuxt (Vue)", "Tecnología", /_nuxt\/|__NUXT__/i],
  ["Astro", "Tecnología", /astro-island|\/_astro\//i],
  ["Angular", "Tecnología", /ng-version|angular/i],
  ["Shopify", "Tecnología", /cdn\.shopify\.com/i],
  ["Wix", "Tecnología", /wixstatic|wix\.com/i],
  ["Webflow", "Tecnología", /webflow/i],
  ["Cloudflare", "Tecnología", /cloudflare|cf-ray|__cf/i],
  ["Supabase", "Tecnología", /supabase\.co/i],
  ["Firebase", "Tecnología", /firebaseapp|firebaseio|firebase/i],
];
// Lo que la página DICE de sí misma
const DICE_IA = /(inteligencia artificial|\bIA\b|\bAI\b|asistente virtual|chatbot|ChatGPT|machine learning|aprendizaje autom[aá]tico)/;

async function traer(url: string, ms = 15000) {
  const r = await fetch(url, { headers: UA, redirect: "follow", signal: AbortSignal.timeout(ms) });
  return { ok: r.ok, status: r.status, final: r.url, texto: (await r.text()).slice(0, 2_500_000), servidor: r.headers.get("server") || "", poweredBy: r.headers.get("x-powered-by") || "" };
}
const sinEtiquetas = (h: string) => h.replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, " ").replace(/<[^>]+>/g, " ").replace(/&nbsp;|&#160;/g, " ").replace(/\s+/g, " ");

async function inspeccionar(url: string) {
  const t0 = Date.now();
  try {
    const p = await traer(url);
    const html = p.texto;
    const base = new URL(p.final);
    // Scripts de la página: externos (dominios) y propios (se revisan por dentro: ahí suelen estar las llamadas a la IA)
    const srcs = [...html.matchAll(/<script[^>]+src=["']([^"']+)["']/gi)].map((m) => { try { return new URL(m[1], base).href; } catch { return ""; } }).filter(Boolean);
    const dominios = [...new Set(srcs.map((s) => new URL(s).hostname))].filter((h) => h !== base.hostname);
    const propios = srcs.filter((s) => new URL(s).hostname === base.hostname || new URL(s).hostname.endsWith("." + base.hostname.replace(/^www\./, ""))).slice(0, 8);
    let codigo = html + "\n" + srcs.join("\n");
    const revisados: string[] = [];
    await Promise.all(propios.map(async (s) => { try { const j = await traer(s, 10000); if (j.ok) { codigo += "\n" + j.texto.slice(0, 1_500_000); revisados.push(s.split("/").pop()!.slice(0, 40)); } } catch { /* sigue */ } }));
    codigo += `\nserver:${p.servidor} powered:${p.poweredBy}`;
    const hallazgos: Record<string, string[]> = {};
    for (const [nombre, tipo, re] of HUELLAS) if (re.test(codigo)) (hallazgos[tipo] ||= []).push(nombre);
    const texto = sinEtiquetas(html);
    const frasesIA = [...new Set((texto.match(new RegExp(`.{0,60}${DICE_IA.source}.{0,60}`, "g")) || []).map((x) => x.trim()))].slice(0, 4);
    return {
      url, final: p.final, estado: p.status,
      titulo: (html.match(/<title[^>]*>([^<]*)/i)?.[1] || "").trim().slice(0, 120),
      descripcion: (html.match(/<meta[^>]+name=["']description["'][^>]+content=["']([^"']*)/i)?.[1] || "").slice(0, 200),
      ia: hallazgos["IA"] || [], chats: hallazgos["Chat"] || [], dinero: hallazgos["Dinero"] || [],
      medicion: hallazgos["Medición"] || [], tecnologia: hallazgos["Tecnología"] || [],
      la_pagina_dice: frasesIA, dominios_externos: dominios.slice(0, 25), archivos_revisados: revisados,
      palabras: texto.split(" ").length, segundos: (Date.now() - t0) / 1000,
    };
  } catch (e) { return { url, error: String((e as Error).message).slice(0, 200) }; }
}

async function sugerencias(q: string) {
  const r = await fetch(`https://suggestqueries.google.com/complete/search?client=firefox&hl=es-419&gl=mx&q=${encodeURIComponent(q)}`, { headers: UA, signal: AbortSignal.timeout(10000) });
  const buf = new Uint8Array(await r.arrayBuffer());
  let t = new TextDecoder("utf-8").decode(buf);
  if (t.includes("�")) t = new TextDecoder("latin1").decode(buf);
  return (JSON.parse(t)?.[1] || []).map((x: string) => String(x).toLowerCase());
}
async function verificar(frase: string) {
  const f = frase.toLowerCase().trim(), palabras = f.split(" ");
  // Se escribe solo el principio de la búsqueda, como lo haría una persona, y se ve si Google la completa igual
  for (const corte of [Math.max(2, Math.ceil(palabras.length * 0.6)), Math.max(2, palabras.length - 1)]) {
    const inicio = palabras.slice(0, corte).join(" ");
    try {
      const s = await sugerencias(inicio);
      const pos = s.indexOf(f);
      if (pos >= 0) return { frase, real: true, escribiendo: inicio, lugar: pos + 1, de: s.length };
    } catch { /* sigue */ }
  }
  return { frase, real: false };
}

Deno.serve(async (req) => {
  const db = createClient(env("SUPABASE_URL"), env("SUPABASE_SERVICE_ROLE_KEY"));
  const { data: conf } = await db.from("director_config").select("valor").eq("clave", "interno_llave").maybeSingle();
  if (!(conf as any)?.valor || req.headers.get("x-interno") !== (conf as any).valor) return json({ error: "No autorizado." }, 401);
  const accion = new URL(req.url).searchParams.get("accion") || "paginas";
  const b = await req.json().catch(() => ({}));
  try {
    if (accion === "verificar") {
      const frases = (Array.isArray(b.frases) ? b.frases : []).slice(0, 40).map(String);
      const res = [];
      for (let i = 0; i < frases.length; i += 6) res.push(...await Promise.all(frases.slice(i, i + 6).map(verificar)));
      return json({ ok: true, confirmadas: res.filter((x) => x.real).length, total: res.length, resultados: res });
    }
    const urls = (Array.isArray(b.urls) ? b.urls : []).slice(0, 20).map(String);
    return json({ ok: true, paginas: await Promise.all(urls.map(inspeccionar)) });
  } catch (e) { return json({ error: String((e as Error).message).slice(0, 300) }, 500); }
});
