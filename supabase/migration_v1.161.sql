-- v1.161 民眾送養：送養人的公開紀錄（給想領養的人看，防假送養）：成功送養幾隻、刊登過幾次、被停權過沒有（不含任何個資）
create or replace function public.rehome_owner_stats(p_owner uuid) returns jsonb
language sql stable security definer set search_path = public as $$
  select jsonb_build_object(
    'done',   (select count(*) from public.rehome_ledger where owner_id = p_owner),
    'listed', (select count(*) from public.rehomes where owner_id = p_owner and not hidden),
    'hidden', (select count(*) from public.rehomes where owner_id = p_owner and hidden),
    'confirmed', (select count(*) from public.rehome_apps a join public.rehomes r on r.id = a.rehome_id where r.owner_id = p_owner and a.adopter_confirm_at is not null),
    'joined', (select created_at from public.profiles where id = p_owner))
$$;
revoke all on function public.rehome_owner_stats(uuid) from public;
grant execute on function public.rehome_owner_stats(uuid) to anon, authenticated;
select public.rehome_owner_stats('ab132f08-7126-41d3-b5f1-6dc1fd11b4ac') as v1_161;
