-- Central de Demandas: secretarias da Prefeitura se cadastram (papel 'solicitante'), mandam pedidos
-- e o admin triagem na fila "Novas solicitações" (aprova = vira demanda da BM; recusa = com motivo).
alter table public.pessoas add column if not exists secretaria text;
alter table public.pessoas drop constraint if exists pessoas_papel_check;
alter table public.pessoas add constraint pessoas_papel_check check (papel in ('admin','membro','leitor','solicitante'));

create table if not exists public.solicitacoes (
  id uuid primary key default gen_random_uuid(),
  protocolo text unique not null default 'tmp',
  perfil_id uuid not null references public.pessoas(id) on delete cascade,
  secretaria text not null,
  solicitante text not null,
  whatsapp text not null check (char_length(whatsapp) between 8 and 20),
  tipos text[] not null check (cardinality(tipos) between 1 and 10 and tipos <@ array['Card / arte','Cobertura (foto e/ou vídeo)','Matéria para o site','Nota oficial','Vídeo / reels','Divulgação de evento ou campanha','Material impresso','Carro de som / spot de rádio','Atendimento à imprensa','Outro']),
  titulo text not null check (char_length(btrim(titulo)) between 3 and 120),
  descricao text not null check (char_length(btrim(descricao)) between 3 and 1000),
  evento_data date, evento_hora time, evento_local text check (char_length(evento_local) <= 200),
  prazo date,
  link text check (char_length(link) <= 500),
  obs text check (char_length(obs) <= 1000),
  status text not null default 'recebida' check (status in ('recebida','aprovada','recusada')),
  motivo text, demanda_id text,
  criado_em timestamptz not null default now(),
  atualizado_em timestamptz not null default now()
);
create index if not exists solicitacoes_status_idx on public.solicitacoes (status, criado_em desc);
alter table public.solicitacoes enable row level security;
drop policy if exists solic_ler on public.solicitacoes;
create policy solic_ler on public.solicitacoes for select using (perfil_id = auth.uid() or public.eh_admin());
drop policy if exists solic_criar on public.solicitacoes;
create policy solic_criar on public.solicitacoes for insert
  with check (perfil_id = auth.uid() and exists (select 1 from public.pessoas p where p.id = auth.uid() and p.papel = 'solicitante' and p.ativo));
-- sem policy de update/delete: só as funções abaixo (security definer) mudam o status

-- antes de gravar: dados da pessoa vêm do perfil, regras de prazo (24h) e limite por hora, protocolo
create or replace function public.t_solic_antes() returns trigger language plpgsql security definer set search_path to 'public' as $$
declare p public.pessoas; ev boolean; alvo timestamptz; letras text := 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; sufixo text := ''; i int;
begin
  select * into p from public.pessoas where id = new.perfil_id;
  new.secretaria := p.secretaria; new.solicitante := p.nome; new.status := 'recebida'; new.motivo := null; new.demanda_id := null;
  new.titulo := btrim(new.titulo); new.descricao := btrim(new.descricao);
  if (select count(*) from public.solicitacoes where perfil_id = new.perfil_id and criado_em > now() - interval '1 hour') >= 10 then
    raise exception 'Muitos pedidos em pouco tempo. Tente de novo daqui a pouco.' using errcode = 'P0001';
  end if;
  ev := new.tipos && array['Cobertura (foto e/ou vídeo)','Divulgação de evento ou campanha','Atendimento à imprensa'];
  if ev and (new.evento_data is null or new.evento_local is null) then
    raise exception 'Informe a data e o local do evento.' using errcode = 'P0001';
  end if;
  if not ev and new.prazo is null then raise exception 'Informe até quando o material precisa estar pronto.' using errcode = 'P0001'; end if;
  alvo := (coalesce(new.evento_data, new.prazo)::timestamp + coalesce(new.evento_hora, time '23:59')) at time zone 'America/Maceio';
  if ev and new.prazo is not null then alvo := least(alvo, (new.prazo::timestamp + time '23:59') at time zone 'America/Maceio'); end if;
  if alvo < now() + interval '24 hours' then raise exception 'O pedido precisa chegar com pelo menos 24 horas de antecedência.' using errcode = 'P0001'; end if;
  for i in 1..4 loop sufixo := sufixo || substr(letras, 1 + floor(random() * length(letras))::int, 1); end loop;
  new.protocolo := 'BDM-' || to_char(now() at time zone 'America/Maceio', 'YYMMDD') || '-' || sufixo;
  return new;
end $$;
drop trigger if exists solic_antes on public.solicitacoes;
create trigger solic_antes before insert on public.solicitacoes for each row execute function public.t_solic_antes();

-- admin aprova: vira demanda da BM (A fazer, sem equipe; o head escala depois)
create or replace function public.aprovar_solicitacao(p_id uuid, p_prioridade text default 'Média') returns text
language plpgsql security definer set search_path to 'public' as $$
declare s public.solicitacoes; did text; tp text; nome_adm text; ev boolean;
begin
  if not public.eh_admin() then raise exception 'Só o admin triagem as solicitações.'; end if;
  select * into s from public.solicitacoes where id = p_id and status = 'recebida' for update;
  if not found then raise exception 'Essa solicitação já foi tratada.'; end if;
  tp := case
    when s.tipos && array['Cobertura (foto e/ou vídeo)'] then 'Cobertura de evento'
    when s.tipos && array['Vídeo / reels'] then 'Vídeo'
    when s.tipos && array['Card / arte','Material impresso'] then 'Arte'
    when s.tipos && array['Divulgação de evento ou campanha'] then 'Campanha'
    when s.tipos && array['Matéria para o site','Nota oficial'] then 'Post'
    else 'Outro' end;
  did := 'dm' || substr(md5(random()::text || clock_timestamp()::text), 1, 12);
  select nome into nome_adm from public.pessoas where id = auth.uid();
  insert into public.demandas (id, area_id, titulo, tipo, prazo, hora, local, status, prioridade, solicitante, secretaria, obs, link, criado_por, criado_por_nome, historico)
  values (did, 'asc', s.titulo, tp, coalesce(s.evento_data, s.prazo), s.evento_hora, s.evento_local, 'A fazer',
    case when p_prioridade in ('Alta','Média','Baixa') then p_prioridade else 'Média' end, s.solicitante, s.secretaria,
    s.descricao || E'\n\nPedido: ' || array_to_string(s.tipos, ', ') || coalesce(E'\nPrazo de entrega: ' || to_char(s.prazo, 'DD/MM/YYYY'), '')
      || E'\nWhatsApp: ' || s.whatsapp || E'\nProtocolo: ' || s.protocolo || coalesce(E'\n' || s.obs, ''),
    s.link, auth.uid(), nome_adm,
    jsonb_build_array(jsonb_build_object('em', (extract(epoch from now()) * 1000)::bigint, 'por', auth.uid(), 'txt', 'Criada pela solicitação ' || s.protocolo)));
  update public.solicitacoes set status = 'aprovada', demanda_id = did, atualizado_em = now() where id = p_id;
  return did;
end $$;

create or replace function public.recusar_solicitacao(p_id uuid, p_motivo text) returns void
language plpgsql security definer set search_path to 'public' as $$
begin
  if not public.eh_admin() then raise exception 'Só o admin triagem as solicitações.'; end if;
  if char_length(btrim(coalesce(p_motivo, ''))) < 3 then raise exception 'Escreva o motivo da recusa.'; end if;
  update public.solicitacoes set status = 'recusada', motivo = left(btrim(p_motivo), 300), atualizado_em = now() where id = p_id and status = 'recebida';
  if not found then raise exception 'Essa solicitação já foi tratada.'; end if;
end $$;
revoke all on function public.aprovar_solicitacao(uuid, text), public.recusar_solicitacao(uuid, text) from public, anon;
grant execute on function public.aprovar_solicitacao(uuid, text), public.recusar_solicitacao(uuid, text) to authenticated;

-- status do pedido pra quem pediu: aprovada mostra a etapa atual da demanda
create or replace function public.minhas_solicitacoes() returns table (id uuid, protocolo text, titulo text, tipos text[], status text, motivo text, criado_em timestamptz, evento_data date, prazo date, etapa text)
language sql stable security definer set search_path to 'public' as $$
  select s.id, s.protocolo, s.titulo, s.tipos, s.status, s.motivo, s.criado_em, s.evento_data, s.prazo, d.status
  from public.solicitacoes s left join public.demandas d on d.id = s.demanda_id
  where s.perfil_id = auth.uid() order by s.criado_em desc limit 100;
$$;
revoke all on function public.minhas_solicitacoes() from public, anon;
grant execute on function public.minhas_solicitacoes() to authenticated;
