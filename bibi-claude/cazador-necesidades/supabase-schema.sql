-- Cazador de Necesidades — tablas en Supabase (plan gratis)
-- Corre esto en Supabase: SQL Editor → New query → pegar → Run.

create table if not exists public.oportunidades (
  id uuid primary key default gen_random_uuid(),
  fecha date not null default current_date,
  problema text not null,
  categoria text,
  -- cada frase es: {"texto": "...", "enlace": "...", "fuente": "Reddit r/mexico"}
  frases jsonb not null default '[]'::jsonb,
  num_quejas int not null default 0,
  soluciones_existentes text,
  apps_parecidas_play int not null default 0,
  idea_solucion text,
  como_ganar_dinero text,
  puntaje_demanda int check (puntaje_demanda between 1 and 10),
  puntaje_mal_resuelto int check (puntaje_mal_resuelto between 1 and 10),
  puntaje_gratis int check (puntaje_gratis between 1 and 10),
  puntaje_pagaria int check (puntaje_pagaria between 1 and 10),
  puntaje_total numeric(3,1),
  estado text not null default 'nueva',
  created_at timestamptz not null default now()
);

-- Registro de cada revisión, para saber si una fuente dejó de funcionar.
create table if not exists public.revisiones (
  id uuid primary key default gen_random_uuid(),
  fecha date not null default current_date,
  fuente text not null,
  revisados int not null default 0,
  encontrados int not null default 0,
  error text,
  created_at timestamptz not null default now()
);

alter table public.oportunidades enable row level security;
alter table public.revisiones enable row level security;

-- La página web (GitHub Pages) solo puede LEER oportunidades con la llave anónima.
-- Nadie escribe desde la web: solo el robot, con la llave de servicio en GitHub Secrets.
create policy "Lectura pública de oportunidades"
  on public.oportunidades for select using (true);
