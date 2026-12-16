-- demandas de arte: aba própria 'Artes' no app. Ao aprovar uma solicitação, o admin escolhe se é arte (padrão: tipo Arte).
alter table public.demandas add column if not exists arte boolean not null default false;
drop function if exists public.aprovar_solicitacao(uuid, text);
create or replace function public.aprovar_solicitacao(p_id uuid, p_prioridade text default 'Média', p_arte boolean default null) returns text
language plpgsql security definer set search_path to 'public' as $$
declare s public.solicitacoes; did text; tp text; nome_adm text;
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
  insert into public.demandas (id, area_id, titulo, tipo, prazo, hora, local, status, prioridade, solicitante, secretaria, obs, link, criado_por, criado_por_nome, historico, arte)
  values (did, 'asc', s.titulo, tp, coalesce(s.evento_data, s.prazo), s.evento_hora, s.evento_local, 'A fazer',
    case when p_prioridade in ('Alta','Média','Baixa') then p_prioridade else 'Média' end, s.solicitante, s.secretaria,
    s.descricao || E'\n\nPedido: ' || array_to_string(s.tipos, ', ') || coalesce(E'\nPrazo de entrega: ' || to_char(s.prazo, 'DD/MM/YYYY'), '')
      || E'\nWhatsApp: ' || s.whatsapp || E'\nProtocolo: ' || s.protocolo || coalesce(E'\n' || s.obs, ''),
    s.link, auth.uid(), nome_adm,
    jsonb_build_array(jsonb_build_object('em', (extract(epoch from now()) * 1000)::bigint, 'por', auth.uid(), 'txt', 'Criada pela solicitação ' || s.protocolo)),
    coalesce(p_arte, tp = 'Arte'));
  update public.solicitacoes set status = 'aprovada', demanda_id = did, atualizado_em = now() where id = p_id;
  return did;
end $$;
revoke all on function public.aprovar_solicitacao(uuid, text, boolean) from public, anon;
grant execute on function public.aprovar_solicitacao(uuid, text, boolean) to authenticated;
