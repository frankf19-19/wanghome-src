-- v1.163 管理員試用：申請的任一方是管理員，雙方都顯示新版交接區（交接確認、登記變更、聯絡不到）
create or replace function public.rehome_app_extra(p_app uuid)
returns table(adopter_confirm_at timestamptz, chip_done_at timestamptz, chip_proof text, flag_open text, flag_at timestamptz, v2 boolean)
language sql stable security definer set search_path = public as $$
  select a.adopter_confirm_at, a.chip_done_at, a.chip_proof,
         (select f.kind from public.rehome_flags f where f.app_id = a.id and f.resolved_at is null order by f.created_at desc limit 1),
         (select f.created_at from public.rehome_flags f where f.app_id = a.id and f.resolved_at is null order by f.created_at desc limit 1),
         public.flag_on('rehome_v2') or exists (select 1 from public.profiles p where p.id in (r.owner_id, a.applicant_id) and p.is_admin)
    from public.rehome_apps a join public.rehomes r on r.id = a.rehome_id
   where a.id = p_app and auth.uid() in (r.owner_id, a.applicant_id)
$$;

revoke all on function public.rehome_app_extra(uuid) from public, anon;
grant execute on function public.rehome_app_extra(uuid) to authenticated;
select 'ok' as v1_163;
