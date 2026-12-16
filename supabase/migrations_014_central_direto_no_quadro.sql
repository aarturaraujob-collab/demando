-- O pedido da Central entra DIRETO no quadro da BM (A fazer, sem equipe, criado por "Central"). O head ajusta e escala depois.
create or replace function public.demanda_da_solicitacao(s public.solicitacoes) returns text language plpgsql security definer set search_path to 'public' as $$
declare did text; tp text;
begin
  tp := case
    when s.tipos && array['Cobertura (foto e/ou vídeo)'] then 'Cobertura de evento'
    when s.tipos && array['Vídeo / reels'] then 'Vídeo'
    when s.tipos && array['Card / arte','Material impresso'] then 'Arte'
    when s.tipos && array['Divulgação de evento ou campanha'] then 'Campanha'
    when s.tipos && array['Matéria para o site','Nota oficial'] then 'Post'
    else 'Outro' end;
  did := 'dm' || substr(md5(random()::text || clock_timestamp()::text), 1, 12);
  insert into public.demandas (id, area_id, titulo, tipo, prazo, hora, local, status, prioridade, solicitante, secretaria, obs, link, criado_por, criado_por_nome, historico)
  values (did, 'asc', s.titulo, tp, coalesce(s.evento_data, s.prazo), s.evento_hora, s.evento_local, 'A fazer', 'Média', s.solicitante, s.secretaria,
    s.descricao || E'\n\nPedido: ' || array_to_string(s.tipos, ', ') || coalesce(E'\nPrazo de entrega: ' || to_char(s.prazo, 'DD/MM/YYYY'), '')
      || E'\nWhatsApp: ' || s.whatsapp || E'\nProtocolo: ' || s.protocolo || coalesce(E'\n' || s.obs, ''),
    s.link, null, 'Central',
    jsonb_build_array(jsonb_build_object('em', (extract(epoch from now()) * 1000)::bigint, 'por', 'central', 'txt', 'Criada pela Central (' || s.protocolo || ')')));
  update public.solicitacoes set status = 'aprovada', demanda_id = did, atualizado_em = now() where id = s.id;
  return did;
end $$;
revoke all on function public.demanda_da_solicitacao(public.solicitacoes) from public, anon, authenticated;

create or replace function public.t_solic_depois() returns trigger language plpgsql security definer set search_path to 'public' as $$
begin perform public.demanda_da_solicitacao(new); return null; end $$;
drop trigger if exists solic_depois on public.solicitacoes;
create trigger solic_depois after insert on public.solicitacoes for each row execute function public.t_solic_depois();

-- pedidos que ficaram na fila antes da mudança entram no quadro
do $$ declare s public.solicitacoes; begin
  for s in select * from public.solicitacoes where status = 'recebida' and demanda_id is null loop perform public.demanda_da_solicitacao(s); end loop;
end $$;

-- consulta aberta agora também avisa se a demanda foi cancelada
drop function if exists public.consultar_solicitacoes(text[], text);
create function public.consultar_solicitacoes(p_protocolos text[], p_whatsapp text) returns table (protocolo text, titulo text, tipos text[], status text, motivo text, criado_em timestamptz, etapa text, cancelada boolean)
language sql stable security definer set search_path to 'public' as $$
  select s.protocolo, s.titulo, s.tipos, s.status, s.motivo, s.criado_em, d.status, (d.cancelada_em is not null)
  from public.solicitacoes s left join public.demandas d on d.id = s.demanda_id
  where s.protocolo = any (p_protocolos[1:30]) and s.whatsapp = regexp_replace(coalesce(p_whatsapp, ''), '\D', '', 'g')
  order by s.criado_em desc;
$$;
grant execute on function public.consultar_solicitacoes(text[], text) to anon, authenticated;
