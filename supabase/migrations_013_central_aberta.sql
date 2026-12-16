-- Central de Demandas aberta: a secretaria NÃO precisa de perfil. Quem pede digita secretaria, nome e WhatsApp no próprio pedido.
-- O pedido entra pela função receber-solicitacao (limites + anti-spam); a consulta usa protocolo + WhatsApp.
alter table public.solicitacoes alter column perfil_id drop not null;
alter table public.solicitacoes alter column secretaria drop not null;
alter table public.solicitacoes alter column solicitante drop not null;
alter table public.solicitacoes add column if not exists ip_hash text;

create or replace function public.t_solic_antes() returns trigger language plpgsql security definer set search_path to 'public' as $$
declare p public.pessoas; ev boolean; alvo timestamptz; letras text := 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; sufixo text := ''; i int; zap text;
begin
  if new.perfil_id is not null then
    select * into p from public.pessoas where id = new.perfil_id;
    new.secretaria := p.secretaria; new.solicitante := p.nome;
  end if;
  new.secretaria := left(regexp_replace(btrim(coalesce(new.secretaria, '')), '\s+', ' ', 'g'), 60);
  new.solicitante := left(regexp_replace(btrim(coalesce(new.solicitante, '')), '\s+', ' ', 'g'), 60);
  if char_length(new.secretaria) < 3 then raise exception 'Escreva o nome da sua secretaria.' using errcode = 'P0001'; end if;
  if char_length(new.solicitante) < 2 then raise exception 'Escreva o seu nome.' using errcode = 'P0001'; end if;
  new.status := 'recebida'; new.motivo := null; new.demanda_id := null;
  new.titulo := btrim(new.titulo); new.descricao := btrim(new.descricao);
  zap := regexp_replace(new.whatsapp, '\D', '', 'g'); new.whatsapp := zap;
  if char_length(zap) not between 10 and 13 then raise exception 'Confira o WhatsApp, com DDD.' using errcode = 'P0001'; end if;
  if (select count(*) from public.solicitacoes where whatsapp = zap and criado_em > now() - interval '1 hour') >= 10
     or (new.perfil_id is not null and (select count(*) from public.solicitacoes where perfil_id = new.perfil_id and criado_em > now() - interval '1 hour') >= 10)
     or (new.ip_hash is not null and (select count(*) from public.solicitacoes where ip_hash = new.ip_hash and criado_em > now() - interval '1 hour') >= 20)
     or (select count(*) from public.solicitacoes where criado_em > now() - interval '1 hour') >= 100 then
    raise exception 'Muitos pedidos em pouco tempo. Tente de novo daqui a pouco.' using errcode = 'P0001';
  end if;
  ev := new.tipos && array['Cobertura (foto e/ou vídeo)','Divulgação de evento ou campanha','Atendimento à imprensa'];
  if ev and (new.evento_data is null or coalesce(btrim(new.evento_local), '') = '') then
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

-- consulta aberta: só devolve quem sabe o protocolo E o WhatsApp do pedido
create or replace function public.consultar_solicitacoes(p_protocolos text[], p_whatsapp text) returns table (protocolo text, titulo text, tipos text[], status text, motivo text, criado_em timestamptz, etapa text)
language sql stable security definer set search_path to 'public' as $$
  select s.protocolo, s.titulo, s.tipos, s.status, s.motivo, s.criado_em, d.status
  from public.solicitacoes s left join public.demandas d on d.id = s.demanda_id
  where s.protocolo = any (p_protocolos[1:30]) and s.whatsapp = regexp_replace(coalesce(p_whatsapp, ''), '\D', '', 'g')
  order by s.criado_em desc;
$$;
grant execute on function public.consultar_solicitacoes(text[], text) to anon, authenticated;
