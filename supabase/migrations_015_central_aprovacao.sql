-- O pedido da Central NÃO entra mais direto no quadro: fica "recebida" até o admin aprovar (vira demanda da BM) ou devolver (com motivo).
drop trigger if exists solic_depois on public.solicitacoes;
drop function if exists public.t_solic_depois();
-- demandas criadas automaticamente e ainda intocadas voltam pra fila de aprovação
with x as (
  select s.id sid, d.id did from public.solicitacoes s join public.demandas d on d.id = s.demanda_id
  where s.status = 'aprovada' and d.criado_por_nome = 'Central' and d.criado_por is null and d.status = 'A fazer' and coalesce(cardinality(d.equipe),0) = 0 and d.cancelada_em is null and d.arquivada_em is null),
u as (update public.solicitacoes s set status = 'recebida', demanda_id = null, atualizado_em = now() from x where s.id = x.sid returning x.did)
delete from public.demandas where id in (select did from u);
drop function if exists public.demanda_da_solicitacao(public.solicitacoes);
