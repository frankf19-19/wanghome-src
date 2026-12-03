-- v1.138 散步冒險搶先體驗名單：站長指定的會員在 WALK_ON=false 時也能用散步冒險
-- 名單只存 user_id；email 用 md5 比對，原文不放進公開的 repo
create table if not exists public.walk_beta(user_id uuid primary key references auth.users(id) on delete cascade, added_at timestamptz not null default now());
alter table public.walk_beta enable row level security;
revoke all on public.walk_beta from anon, authenticated;
create or replace function public.walk_beta_me() returns boolean language sql stable security definer set search_path=public as $$
  select auth.uid() is not null and exists(select 1 from public.walk_beta where user_id=auth.uid())
$$;
revoke all on function public.walk_beta_me() from public;
grant execute on function public.walk_beta_me() to authenticated;
insert into public.walk_beta(user_id) select id from auth.users where md5(lower(email))='399fd1ecf915a006d36f5fc5501d7547' on conflict do nothing;
select count(*) as beta_members, (select count(*) from public.walk_beta b join auth.users u on u.id=b.user_id where md5(lower(u.email))='399fd1ecf915a006d36f5fc5501d7547') as jessica_added from public.walk_beta;
