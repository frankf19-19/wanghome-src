-- v1.162 送養新規則（rehome_v2）先讓管理員用：管理員本人操作時視為打開，一般會員仍是關著
create or replace function public.flag_on(k text) returns boolean language sql stable security definer set search_path = public as
$$ select coalesce((select on_ from public.site_flags where key = k), false)
       or (k = 'rehome_v2' and exists (select 1 from public.profiles p where p.id = auth.uid() and p.is_admin)) $$;
grant execute on function public.flag_on(text) to anon, authenticated;
select jsonb_build_object('rehome_v2_global', (select on_ from public.site_flags where key='rehome_v2'), 'admins', (select count(*) from public.profiles where is_admin)) as v1_162;
