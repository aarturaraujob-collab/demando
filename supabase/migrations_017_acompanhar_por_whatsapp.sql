-- Acompanhar: com o WhatsApp do pedido (e sem protocolo) lista todos os pedidos desse número, mais recentes primeiro.
create or replace function public.consultar_solicitacoes(p_protocolos text[], p_whatsapp text)
returns table(protocolo text, titulo text, tipos text[], status text, motivo text, criado_em timestamptz, etapa text, cancelada boolean)
language sql stable security definer set search_path to 'public' as $$
  select s.protocolo, s.titulo, s.tipos, s.status, s.motivo, s.criado_em, d.status, (d.cancelada_em is not null)
  from public.solicitacoes s left join public.demandas d on d.id = s.demanda_id
  where s.whatsapp = regexp_replace(coalesce(p_whatsapp, ''), '\D', '', 'g') and length(regexp_replace(coalesce(p_whatsapp, ''), '\D', '', 'g')) >= 10
    and (coalesce(cardinality(p_protocolos), 0) = 0 or s.protocolo = any (p_protocolos[1:30]))
  order by s.criado_em desc limit 50;
$$;
