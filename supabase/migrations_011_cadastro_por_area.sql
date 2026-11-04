-- Cadastro sem código: a pessoa escolhe a ÁREA e o NOME na lista da equipe e cria a própria senha. O admin só libera com um toque.
alter table public.pessoas add column if not exists pedido_area text;      -- área que a pessoa pediu (some quando o admin libera)
-- Um nome da equipe só pode ter UM perfil (senão duas pessoas seriam "o Celso").
create unique index if not exists pessoas_nome_equipe_unico on public.pessoas (lower(nome_equipe)) where nome_equipe is not null;

-- O admin recusa um pedido: apaga o perfil pendente e o nome volta a ficar livre.
create or replace function public.recusar_pedido(p_id uuid) returns void
language plpgsql security definer set search_path = public, auth as $$
begin
  if not public.eh_admin() then raise exception 'Só o admin pode recusar um pedido.'; end if;
  delete from auth.users where id = p_id and exists (select 1 from public.pessoas where id = p_id and pedido_area is not null);
end $$;
revoke all on function public.recusar_pedido(uuid) from public, anon;
grant execute on function public.recusar_pedido(uuid) to authenticated;
