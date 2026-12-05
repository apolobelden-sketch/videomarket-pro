-- Tablas del Cazador de Necesidades (versión Claude), proyecto "Cerebro ia".
create table if not exists public.cazador_oportunidades (
  id bigint generated always as identity primary key,
  fecha date not null default (now() at time zone 'America/Hermosillo')::date,
  problema text not null, categoria text, quien text,
  evidencia jsonb not null default '[]'::jsonb, num_evidencias int not null default 0,
  ya_existe text, apps_parecidas jsonb, idea text, como_ganar text, primer_paso text,
  puntaje_demanda numeric(3,1), puntaje_mal_resuelto numeric(3,1), puntaje_facil numeric(3,1), puntaje_pagaria numeric(3,1),
  puntaje_groq numeric(3,1), puntaje_gemini numeric(3,1), puntaje_total numeric(3,1),
  estado text not null default 'nueva' check (estado in ('nueva','revisada','descartada','en_construccion')),
  created_at timestamptz not null default now()
);
create table if not exists public.cazador_corridas (
  id bigint generated always as identity primary key, inicio timestamptz not null default now(),
  fuentes jsonb not null default '{}'::jsonb, total_frases int not null default 0,
  oportunidades int not null default 0, error text, segundos numeric
);
alter table public.cazador_oportunidades enable row level security;
alter table public.cazador_corridas enable row level security;
create policy "lectura publica cazador" on public.cazador_oportunidades for select using (true);
-- Tarea diaria: 7:40 pm hora de Sonora (02:40 UTC)
-- select cron.schedule('cazador-necesidades-diario', '40 2 * * *', $$ ...net.http_post a /functions/v1/cazador?accion=cazar con x-interno... $$);
