-- v1.168 管理後台「網友發佈」：寫清楚是誰發的——站長代發／會員／沒登入的網友（站長自己發的也列出來，標清楚）
alter table public.cases add column if not exists by_admin boolean not null default false;
revoke select (by_admin) on public.cases from anon;
update public.cases set by_admin = true
 where source = 'site' and not by_admin
   and (social_caption is not null or owner_id in (select id from public.profiles where coalesce(is_admin, false)));

create or replace function public.admin_site_posts(p_offset int default 0)
returns jsonb language plpgsql stable security definer set search_path = public, auth as $$
declare j jsonb;
begin
  if not public.is_admin() then raise exception '需要管理員權限'; end if;
  with adm as (select id from public.profiles where coalesce(is_admin, false)),
  feed as (
    select 'case'::text as type, c.id, c.created_at, c.name as title, c.species, c.status, c.hidden,
           concat_ws(' ', c.lost_city, c.lost_district, c.lost_place) as area,
           left(concat_ws(E'\n', nullif(c.features,''), nullif(c.notes,'')), 400) as body,
           c.photos[1] as photo, null::uuid as case_id, c.owner_id as uid,
           c.contact_name as who, c.contact_phone as phone, c.found_at as closed_at,
           case when c.by_admin or c.owner_id in (select id from adm) then 'admin' when c.owner_id is not null then 'member' else 'guest' end as by
      from public.cases c
     where c.source = 'site'
    union all
    select 'found', f.id, f.created_at, concat_ws('・', case when f.kind = 'found' then '撿到' else '看到' end, nullif(f.breed,''), nullif(f.colour,'')),
           null, f.status, f.hidden, concat_ws(' ', f.city, f.district, f.place_text),
           left(concat_ws(E'\n', nullif(f.features,''), nullif(f.notes,'')), 400), f.photos[1], null, f.owner_id,
           f.reporter_name, f.reporter_phone, null::timestamptz,
           case when f.owner_id in (select id from adm) then 'admin' when f.owner_id is not null then 'member' else 'guest' end
      from public.found_reports f
    union all
    select 'sighting', s.id, s.created_at, '目擊回報：' || coalesce(c.name, '案件'), null, s.status, false,
           concat_ws(' ', nullif(s.place_text,''), case when nullif(s.direction,'') is not null then '往' || s.direction end),
           left(coalesce(s.note,''), 400), s.photo_url, s.case_id, s.reporter_id,
           s.reporter_name, s.reporter_contact, null::timestamptz,
           case when s.reporter_id in (select id from adm) then 'admin' when s.reporter_id is not null then 'member' else 'guest' end
      from public.sightings s left join public.cases c on c.id = s.case_id
  )
  select coalesce(jsonb_agg(x order by x.created_at desc), '[]') into j from (
    select f.*, u.email as member_email, p.display_name, p.username,
           l.at as status_at, l.actor_kind as status_by, l.old_status as status_from, l.new_status as status_to
      from feed f left join auth.users u on u.id = f.uid left join public.profiles p on p.id = f.uid
      left join lateral (select sl.at, sl.actor_kind, sl.old_status, sl.new_status from public.status_log sl
                          where sl.kind = f.type and sl.ref_id = f.id order by sl.at desc limit 1) l on true
     order by f.created_at desc offset greatest(p_offset, 0) limit 50) x;
  return j;
end $$;
revoke all on function public.admin_site_posts(int) from public, anon;
grant execute on function public.admin_site_posts(int) to authenticated;
select (select count(*) from public.cases where by_admin) as by_admin_cases;
