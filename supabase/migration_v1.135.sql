-- 汪喵回家 migration v1.135 — 散步冒險 × 交朋友：
--   1. 名片上的遊戲角色（等級、本週公里）  walk_card_game()
--   2. 附近正在散步的毛孩（自己打開才會出現，只存約 300 公尺的大概位置，只回傳距離區間）  walk_here() / walk_gone() / walk_nearby()
--   3. 打招呼  walk_wave()
--   4. 好友送禮（從背包拿寶物送給好友）  walk_gift() / walk_gift_claim()
--   5. 腳印信（在地圖上留言給好友，好友走到附近才打得開）  walk_note_drop() / walk_notes_near() / walk_note_open()
--   6. 揪團散步＝團隊任務（合計公里、合力打頭目、真的碰面一起走加倍）  walk_meet_active() / walk_meet_progress() / walk_meet_hit() / walk_meet_claim()
--   7. 收件匣（打招呼、禮物）  walk_inbox()
-- 所有資料表都不開放直接讀寫，只能透過上面的函式。可重複執行。

-- ===== 資料表 =====
create table if not exists public.walk_presence (
  user_id    uuid primary key references auth.users(id) on delete cascade,
  pet_id     uuid not null references public.pets(id) on delete cascade,
  lat_r      numeric(7,3) not null,
  lng_r      numeric(8,3) not null,
  updated_at timestamptz not null default now()
);
create index if not exists walk_presence_t_idx on public.walk_presence(updated_at);
alter table public.walk_presence enable row level security;

create table if not exists public.walk_waves (
  id         bigserial primary key,
  from_user  uuid not null references auth.users(id) on delete cascade,
  to_user    uuid not null references auth.users(id) on delete cascade,
  from_pet   uuid references public.pets(id) on delete set null,
  emo        text not null default 'wave' check (emo in ('wave','heart','paw')),
  seen       boolean not null default false,
  created_at timestamptz not null default now()
);
create index if not exists walk_waves_to_idx on public.walk_waves(to_user, created_at desc);
create index if not exists walk_waves_from_idx on public.walk_waves(from_user, created_at desc);
alter table public.walk_waves enable row level security;

create table if not exists public.walk_gifts (
  id         bigserial primary key,
  from_user  uuid not null references auth.users(id) on delete cascade,
  to_user    uuid not null references auth.users(id) on delete cascade,
  from_pet   uuid references public.pets(id) on delete set null,
  item       text not null check (item in ('bone','ball','frisbee','toy','stick','star','gift')),
  n          int not null check (n between 1 and 5),
  msg        text check (char_length(coalesce(msg,'')) <= 60),
  claimed_at timestamptz,
  created_at timestamptz not null default now()
);
create index if not exists walk_gifts_to_idx on public.walk_gifts(to_user, created_at desc);
create index if not exists walk_gifts_from_idx on public.walk_gifts(from_user, created_at desc);
alter table public.walk_gifts enable row level security;

create table if not exists public.walk_notes (
  id         bigserial primary key,
  from_user  uuid not null references auth.users(id) on delete cascade,
  from_pet   uuid references public.pets(id) on delete set null,
  lat        numeric(8,5) not null,
  lng        numeric(9,5) not null,
  msg        text not null check (char_length(msg) between 1 and 80),
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default now() + interval '7 days'
);
create index if not exists walk_notes_from_idx on public.walk_notes(from_user, created_at desc);
alter table public.walk_notes enable row level security;

create table if not exists public.walk_note_opens (
  note_id    bigint not null references public.walk_notes(id) on delete cascade,
  user_id    uuid not null references auth.users(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (note_id, user_id)
);
alter table public.walk_note_opens enable row level security;

create table if not exists public.walk_meet_log (
  meet_id    uuid not null references public.pet_meets(id) on delete cascade,
  user_id    uuid not null references auth.users(id) on delete cascade,
  pet_id     uuid references public.pets(id) on delete set null,
  km         numeric(5,2) not null default 0,
  dmg        int not null default 0,
  last_hit   timestamptz,
  together   boolean not null default false,
  claimed_at timestamptz,
  updated_at timestamptz not null default now(),
  primary key (meet_id, user_id)
);
alter table public.walk_meet_log enable row level security;

-- ===== 小工具 =====
create or replace function public.walk_blocked(x uuid, y uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.user_blocks b where (b.blocker = x and b.blocked = y) or (b.blocker = y and b.blocked = x))
      or exists (select 1 from public.bans b where b.user_id in (x, y) and (b.expires_at is null or b.expires_at > now()))
$$;
revoke all on function public.walk_blocked(uuid, uuid) from public, anon, authenticated;

create or replace function public.walk_is_friend(x uuid, y uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.friends f where f.status = 'accepted' and f.a = least(x, y) and f.b = greatest(x, y))
$$;
revoke all on function public.walk_is_friend(uuid, uuid) from public, anon, authenticated;

-- 公尺距離（短距離用平面近似就夠準）
create or replace function public.walk_m(a1 numeric, o1 numeric, a2 numeric, o2 numeric) returns numeric
language sql immutable as $$
  select sqrt(power((a2 - a1) * 111320, 2) + power((o2 - o1) * 111320 * cos(radians((a1 + a2) / 2)), 2))
$$;

-- 背包裡某樣寶物有幾個（散步撿到的 − 賣掉／送出的 ＋ 收到的）
create or replace function public.walk_bag_n(p_pet uuid, k text) returns int
language sql stable security definer set search_path = public as $$
  select (coalesce((select sum(coalesce((loot->>k)::int, 0)) from public.pet_walks where pet_id = p_pet), 0)
        - coalesce((select (sold->>k)::int from public.pet_game where pet_id = p_pet), 0))::int
$$;
revoke all on function public.walk_bag_n(uuid, text) from public, anon, authenticated;

-- 經驗值（跟 App 的 walkXpOf 一樣的算法＋打頭目的經驗）
create or replace function public.walk_xp(p_pet uuid) returns int
language sql stable security definer set search_path = public as $$
  select (coalesce((select sum(10 + least(30, round(coalesce(w.minutes, 0) / 3.0)) + least(50, round(least(coalesce(w.km, 0), 60) * 10))
            + least(30, coalesce((select sum(least(99, greatest(0, case when v ~ '^\d+$' then v::int else 0 end))) from jsonb_each_text(coalesce(w.loot, '{}'::jsonb)) as e(kk, v) where kk in ('bone','ball','frisbee','toy','stick','star','gift')), 0)) * 3)
          from public.pet_walks w where w.pet_id = p_pet), 0)
        + coalesce((select bxp from public.pet_game where pet_id = p_pet), 0))::int
$$;
revoke all on function public.walk_xp(uuid) from public, anon, authenticated;

-- ===== 1. 名片上的遊戲角色 =====
create or replace function public.walk_card_game(p_ids uuid[])
returns table (pet_id uuid, art text, species text, breed text, colour text, xp int, week_km numeric, week_days int)
language sql stable security definer set search_path = public as $$
  with wk as (select (date_trunc('week', now() at time zone 'Asia/Taipei'))::date as d0)
  select p.id, p.art, p.species, p.breed, p.colour, public.walk_xp(p.id),
         coalesce((select round(sum(least(coalesce(w.km, 0), 60)), 1) from public.pet_walks w, wk where w.pet_id = p.id and w.walked_on >= wk.d0), 0),
         coalesce((select count(distinct w.walked_on)::int from public.pet_walks w, wk where w.pet_id = p.id and w.walked_on >= wk.d0), 0)
    from public.pets p join public.pet_cards c on c.pet_id = p.id and not c.hidden
   where p.id = any (p_ids[1:60])
     and exists (select 1 from public.pet_walks w where w.pet_id = p.id)
$$;
revoke all on function public.walk_card_game(uuid[]) from public;
grant execute on function public.walk_card_game(uuid[]) to anon, authenticated;

-- ===== 2. 附近正在散步的毛孩 =====
create or replace function public.walk_here(p_pet uuid, p_lat float8, p_lng float8) returns void
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null or not exists (select 1 from public.pets where id = p_pet and owner_id = auth.uid()) then raise exception 'not_owner'; end if;
  if p_lat is null or p_lng is null or p_lat not between 20 and 27 or p_lng not between 118 and 123 then return; end if;
  insert into public.walk_presence (user_id, pet_id, lat_r, lng_r, updated_at)
  values (auth.uid(), p_pet, round((p_lat / 0.003)::numeric) * 0.003, round((p_lng / 0.003)::numeric) * 0.003, now())
  on conflict (user_id) do update set pet_id = excluded.pet_id, lat_r = excluded.lat_r, lng_r = excluded.lng_r, updated_at = now();
  delete from public.walk_presence where updated_at < now() - interval '2 hours';
end $$;
revoke all on function public.walk_here(uuid, float8, float8) from public, anon;
grant execute on function public.walk_here(uuid, float8, float8) to authenticated;

create or replace function public.walk_gone() returns void
language sql security definer set search_path = public as $$
  delete from public.walk_presence where user_id = auth.uid()
$$;
revoke all on function public.walk_gone() from public, anon;
grant execute on function public.walk_gone() to authenticated;

-- 只有自己也打開「讓附近的人看到我」才看得到別人；只回傳距離區間（最少 300 公尺），不回傳位置
create or replace function public.walk_nearby()
returns table (user_id uuid, pet_id uuid, name text, species text, breed text, colour text, art text, owner_name text, dist int, xp int, friend text, liked boolean, has_card boolean, waved boolean)
language sql stable security definer set search_path = public as $$
  with me as (select * from public.walk_presence where user_id = auth.uid() and updated_at > now() - interval '15 minutes')
  select o.user_id, o.pet_id, p.name, p.species, p.breed, p.colour, p.art, coalesce(nullif(pr.display_name, ''), '會員'),
         (greatest(300, ceil(public.walk_m(me.lat_r, me.lng_r, o.lat_r, o.lng_r) / 100) * 100))::int,
         public.walk_xp(o.pet_id),
         (select f.status from public.friends f where f.a = least(me.user_id, o.user_id) and f.b = greatest(me.user_id, o.user_id)),
         exists (select 1 from public.pet_card_likes l where l.pet_id = o.pet_id and l.user_id = me.user_id),
         exists (select 1 from public.pet_cards c where c.pet_id = o.pet_id and not c.hidden),
         exists (select 1 from public.walk_waves w where w.from_user = me.user_id and w.to_user = o.user_id and w.created_at > now() - interval '30 minutes')
    from me join public.walk_presence o on o.user_id <> me.user_id and o.updated_at > now() - interval '12 minutes'
     and abs(o.lat_r - me.lat_r) < 0.03 and abs(o.lng_r - me.lng_r) < 0.035
    join public.pets p on p.id = o.pet_id
    left join public.profiles pr on pr.id = o.user_id
   where not public.walk_blocked(me.user_id, o.user_id)
   order by public.walk_m(me.lat_r, me.lng_r, o.lat_r, o.lng_r)
   limit 20
$$;
revoke all on function public.walk_nearby() from public, anon;
grant execute on function public.walk_nearby() to authenticated;

-- ===== 3. 打招呼 =====
create or replace function public.walk_wave(p_to uuid, p_pet uuid, p_emo text default 'wave') returns jsonb
language plpgsql security definer set search_path = public as $$
declare me uuid := auth.uid();
begin
  if me is null or not exists (select 1 from public.pets where id = p_pet and owner_id = me) then raise exception 'not_owner'; end if;
  if p_to = me or public.walk_blocked(me, p_to) then return jsonb_build_object('ok', false, 'why', 'blocked'); end if;
  -- 對方要是好友，或兩個人現在都在附近散步
  if not public.walk_is_friend(me, p_to) and not exists (
      select 1 from public.walk_presence a join public.walk_presence b on b.user_id = p_to
       where a.user_id = me and a.updated_at > now() - interval '15 minutes' and b.updated_at > now() - interval '15 minutes'
         and public.walk_m(a.lat_r, a.lng_r, b.lat_r, b.lng_r) < 3500) then
    return jsonb_build_object('ok', false, 'why', 'far');
  end if;
  if exists (select 1 from public.walk_waves where from_user = me and to_user = p_to and created_at > now() - interval '30 minutes') then
    return jsonb_build_object('ok', false, 'why', 'again');
  end if;
  if (select count(*) from public.walk_waves where from_user = me and created_at > now() - interval '1 day') >= 30 then
    return jsonb_build_object('ok', false, 'why', 'limit');
  end if;
  insert into public.walk_waves (from_user, to_user, from_pet, emo) values (me, p_to, p_pet, case when p_emo in ('wave','heart','paw') then p_emo else 'wave' end);
  return jsonb_build_object('ok', true);
end $$;
revoke all on function public.walk_wave(uuid, uuid, text) from public, anon;
grant execute on function public.walk_wave(uuid, uuid, text) to authenticated;

-- ===== 4. 好友送禮 =====
create or replace function public.walk_gift(p_pet uuid, p_to uuid, p_item text, p_n int default 1, p_msg text default null) returns jsonb
language plpgsql security definer set search_path = public as $$
declare me uuid := auth.uid(); n int := greatest(1, least(coalesce(p_n, 1), 5)); have int;
begin
  if me is null or not exists (select 1 from public.pets where id = p_pet and owner_id = me) then raise exception 'not_owner'; end if;
  if p_item not in ('bone','ball','frisbee','toy','stick','star','gift') then raise exception 'bad_item'; end if;
  if p_to = me or not public.walk_is_friend(me, p_to) or public.walk_blocked(me, p_to) then return jsonb_build_object('ok', false, 'why', 'friend'); end if;
  if p_msg is not null and not public.pals_text_ok(p_msg) then return jsonb_build_object('ok', false, 'why', 'text'); end if;
  if (select count(*) from public.walk_gifts where from_user = me and created_at > (date_trunc('day', now() at time zone 'Asia/Taipei') at time zone 'Asia/Taipei')) >= 3 then
    return jsonb_build_object('ok', false, 'why', 'limit');
  end if;
  insert into public.pet_game (pet_id) values (p_pet) on conflict (pet_id) do nothing;
  perform 1 from public.pet_game where pet_id = p_pet for update;
  have := public.walk_bag_n(p_pet, p_item);
  if have < n then return jsonb_build_object('ok', false, 'why', 'bag'); end if;
  update public.pet_game set sold = sold || jsonb_build_object(p_item, coalesce((sold->>p_item)::int, 0) + n), updated_at = now() where pet_id = p_pet;
  insert into public.walk_gifts (from_user, to_user, from_pet, item, n, msg) values (me, p_to, p_pet, p_item, n, nullif(trim(coalesce(p_msg, '')), ''));
  return jsonb_build_object('ok', true, 'sold', (select sold from public.pet_game where pet_id = p_pet));
end $$;
revoke all on function public.walk_gift(uuid, uuid, text, int, text) from public, anon;
grant execute on function public.walk_gift(uuid, uuid, text, int, text) to authenticated;

create or replace function public.walk_gift_claim(p_id bigint, p_pet uuid) returns jsonb
language plpgsql security definer set search_path = public as $$
declare me uuid := auth.uid(); gf public.walk_gifts;
begin
  if me is null or not exists (select 1 from public.pets where id = p_pet and owner_id = me) then raise exception 'not_owner'; end if;
  select * into gf from public.walk_gifts where id = p_id and to_user = me and claimed_at is null for update;
  if not found then return jsonb_build_object('ok', false, 'why', 'gone'); end if;
  insert into public.pet_game (pet_id) values (p_pet) on conflict (pet_id) do nothing;
  update public.pet_game set sold = sold || jsonb_build_object(gf.item, coalesce((sold->>gf.item)::int, 0) - gf.n), updated_at = now() where pet_id = p_pet;
  update public.walk_gifts set claimed_at = now() where id = p_id;
  return jsonb_build_object('ok', true, 'item', gf.item, 'n', gf.n, 'sold', (select sold from public.pet_game where pet_id = p_pet));
end $$;
revoke all on function public.walk_gift_claim(bigint, uuid) from public, anon;
grant execute on function public.walk_gift_claim(bigint, uuid) to authenticated;

-- ===== 5. 腳印信 =====
create or replace function public.walk_note_drop(p_pet uuid, p_lat float8, p_lng float8, p_msg text) returns jsonb
language plpgsql security definer set search_path = public as $$
declare me uuid := auth.uid();
begin
  if me is null or not exists (select 1 from public.pets where id = p_pet and owner_id = me) then raise exception 'not_owner'; end if;
  if p_lat not between 20 and 27 or p_lng not between 118 and 123 then return jsonb_build_object('ok', false, 'why', 'where'); end if;
  if char_length(trim(coalesce(p_msg, ''))) < 1 or char_length(p_msg) > 80 or not public.pals_text_ok(p_msg) then return jsonb_build_object('ok', false, 'why', 'text'); end if;
  if (select count(*) from public.walk_notes where from_user = me and created_at > now() - interval '1 day') >= 5 then
    return jsonb_build_object('ok', false, 'why', 'limit');
  end if;
  insert into public.walk_notes (from_user, from_pet, lat, lng, msg) values (me, p_pet, round(p_lat::numeric, 5), round(p_lng::numeric, 5), trim(p_msg));
  return jsonb_build_object('ok', true);
end $$;
revoke all on function public.walk_note_drop(uuid, float8, float8, text) from public, anon;
grant execute on function public.walk_note_drop(uuid, float8, float8, text) to authenticated;

-- 好友留的腳印信（附近 3 公里內）。還沒打開的看不到內容，只看得到位置和誰留的
create or replace function public.walk_notes_near(p_lat float8, p_lng float8)
returns table (id bigint, lat numeric, lng numeric, pet_name text, species text, art text, breed text, colour text, owner_name text, opened boolean, msg text, created_at timestamptz)
language sql stable security definer set search_path = public as $$
  select n.id, n.lat, n.lng, p.name, p.species, p.art, p.breed, p.colour, coalesce(nullif(pr.display_name, ''), '好友'),
         o.note_id is not null, case when o.note_id is not null then n.msg else null end, n.created_at
    from public.walk_notes n
    left join public.pets p on p.id = n.from_pet
    left join public.profiles pr on pr.id = n.from_user
    left join public.walk_note_opens o on o.note_id = n.id and o.user_id = auth.uid()
   where n.expires_at > now() and n.from_user <> auth.uid()
     and public.walk_is_friend(auth.uid(), n.from_user) and not public.walk_blocked(auth.uid(), n.from_user)
     and abs(n.lat - p_lat::numeric) < 0.03 and abs(n.lng - p_lng::numeric) < 0.035
   order by n.created_at desc limit 30
$$;
revoke all on function public.walk_notes_near(float8, float8) from public, anon;
grant execute on function public.walk_notes_near(float8, float8) to authenticated;

-- 走到 80 公尺內才能打開；第一次打開送一根骨頭
create or replace function public.walk_note_open(p_id bigint, p_pet uuid, p_lat float8, p_lng float8) returns jsonb
language plpgsql security definer set search_path = public as $$
declare me uuid := auth.uid(); nt public.walk_notes; rc int := 0; first boolean := false;
begin
  if me is null or not exists (select 1 from public.pets where id = p_pet and owner_id = me) then raise exception 'not_owner'; end if;
  select * into nt from public.walk_notes where id = p_id and expires_at > now();
  if not found or not public.walk_is_friend(me, nt.from_user) then return jsonb_build_object('ok', false, 'why', 'gone'); end if;
  if public.walk_m(nt.lat, nt.lng, p_lat::numeric, p_lng::numeric) > 80 then return jsonb_build_object('ok', false, 'why', 'far'); end if;
  insert into public.walk_note_opens (note_id, user_id) values (p_id, me) on conflict do nothing;
  get diagnostics rc = row_count; first := rc > 0;
  if first then
    insert into public.pet_game (pet_id) values (p_pet) on conflict (pet_id) do nothing;
    update public.pet_game set sold = sold || jsonb_build_object('bone', coalesce((sold->>'bone')::int, 0) - 1), updated_at = now() where pet_id = p_pet;
  end if;
  return jsonb_build_object('ok', true, 'msg', nt.msg, 'first', first);
end $$;
revoke all on function public.walk_note_open(bigint, uuid, float8, float8) from public, anon;
grant execute on function public.walk_note_open(bigint, uuid, float8, float8) to authenticated;

-- 我留的腳印信（看有幾個好友打開了）
create or replace function public.walk_my_notes()
returns table (id bigint, msg text, created_at timestamptz, expires_at timestamptz, opens int)
language sql stable security definer set search_path = public as $$
  select n.id, n.msg, n.created_at, n.expires_at, (select count(*)::int from public.walk_note_opens o where o.note_id = n.id)
    from public.walk_notes n where n.from_user = auth.uid() and n.expires_at > now() order by n.created_at desc limit 20
$$;
revoke all on function public.walk_my_notes() from public, anon;
grant execute on function public.walk_my_notes() to authenticated;

-- ===== 6. 揪團散步＝團隊任務 =====
-- 進行中的揪團：開始前 1 小時到開始後 4 小時；自己是發起人或已報名
create or replace function public.walk_meet_active()
returns table (meet_id uuid, title text, place text, starts_at timestamptz, members int, walkers int, team_km numeric, goal_km numeric,
               boss_hp int, boss_max int, together int, my_km numeric, my_dmg int, my_together boolean, claimed boolean, done boolean)
language sql stable security definer set search_path = public as $$
  with mm as (
    select m.id, m.title, m.place, m.starts_at,
           (select count(*) from (select m.owner_id union select j.user_id from public.pet_meet_joins j where j.meet_id = m.id) x)::int as members
      from public.pet_meets m
     where not m.hidden and m.starts_at between now() - interval '4 hours' and now() + interval '1 hour'
       and (m.owner_id = auth.uid() or exists (select 1 from public.pet_meet_joins j where j.meet_id = m.id and j.user_id = auth.uid()))
  ), agg as (
    select l.meet_id, count(*) filter (where l.km >= 0.3)::int as walkers, coalesce(sum(least(l.km, 20)), 0) as km, coalesce(sum(l.dmg), 0)::int as dmg,
           count(*) filter (where l.together)::int as together
      from public.walk_meet_log l where l.meet_id in (select id from mm) group by l.meet_id
  )
  select mm.id, mm.title, mm.place, mm.starts_at, mm.members, coalesce(a.walkers, 0), round(coalesce(a.km, 0), 2),
         greatest(2, mm.members)::numeric,
         greatest(0, 300 * greatest(2, mm.members) - coalesce(a.dmg, 0)), 300 * greatest(2, mm.members), coalesce(a.together, 0),
         coalesce(me.km, 0), coalesce(me.dmg, 0), coalesce(me.together, false), me.claimed_at is not null,
         coalesce(a.walkers, 0) >= 2 and (coalesce(a.km, 0) >= greatest(2, mm.members) or coalesce(a.dmg, 0) >= 300 * greatest(2, mm.members))
    from mm left join agg a on a.meet_id = mm.id
    left join public.walk_meet_log me on me.meet_id = mm.id and me.user_id = auth.uid()
   order by mm.starts_at limit 3
$$;
revoke all on function public.walk_meet_active() from public, anon;
grant execute on function public.walk_meet_active() to authenticated;

create or replace function public.walk_meet_ok(p_meet uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.pet_meets m where m.id = p_meet and not m.hidden
                   and m.starts_at between now() - interval '4 hours' and now() + interval '1 hour'
                   and (m.owner_id = auth.uid() or exists (select 1 from public.pet_meet_joins j where j.meet_id = m.id and j.user_id = auth.uid())))
$$;
revoke all on function public.walk_meet_ok(uuid) from public, anon, authenticated;

-- 回報這次散步走了幾公里（只會變多，一次最多加 3 公里）；順便判斷有沒有跟其他團員在同一個地方（真的碰面一起走）
create or replace function public.walk_meet_progress(p_meet uuid, p_pet uuid, p_km numeric) returns jsonb
language plpgsql security definer set search_path = public as $$
declare me uuid := auth.uid(); old numeric; tg boolean; v numeric := least(greatest(coalesce(p_km, 0), 0), 20);
begin
  if me is null or not exists (select 1 from public.pets where id = p_pet and owner_id = me) then raise exception 'not_owner'; end if;
  if not public.walk_meet_ok(p_meet) then return jsonb_build_object('ok', false, 'why', 'meet'); end if;
  select km into old from public.walk_meet_log where meet_id = p_meet and user_id = me;
  tg := exists (
    select 1 from public.walk_presence a join public.walk_presence b on b.user_id <> a.user_id
      join public.walk_meet_log l on l.meet_id = p_meet and l.user_id = b.user_id
     where a.user_id = me and a.updated_at > now() - interval '10 minutes' and b.updated_at > now() - interval '10 minutes'
       and public.walk_m(a.lat_r, a.lng_r, b.lat_r, b.lng_r) <= 450);
  insert into public.walk_meet_log (meet_id, user_id, pet_id, km, together)
  values (p_meet, me, p_pet, least(v, 3), tg)
  on conflict (meet_id, user_id) do update
    set km = least(greatest(walk_meet_log.km, least(v, walk_meet_log.km + 3)), 20),
        pet_id = excluded.pet_id, together = walk_meet_log.together or tg, updated_at = now();
  return jsonb_build_object('ok', true, 'together', tg);
end $$;
revoke all on function public.walk_meet_progress(uuid, uuid, numeric) from public, anon;
grant execute on function public.walk_meet_progress(uuid, uuid, numeric) to authenticated;

-- 合力打頭目：每 4 秒最多打一下，一下 5～25（一起走的時候傷害加倍）
create or replace function public.walk_meet_hit(p_meet uuid, p_dmg int) returns jsonb
language plpgsql security definer set search_path = public as $$
declare me uuid := auth.uid(); l public.walk_meet_log; d int;
begin
  if me is null then raise exception 'login'; end if;
  if not public.walk_meet_ok(p_meet) then return jsonb_build_object('ok', false, 'why', 'meet'); end if;
  select * into l from public.walk_meet_log where meet_id = p_meet and user_id = me for update;
  if not found or l.km < 0.1 then return jsonb_build_object('ok', false, 'why', 'walk'); end if;
  if l.last_hit is not null and l.last_hit > now() - interval '4 seconds' then return jsonb_build_object('ok', false, 'why', 'cd'); end if;
  d := greatest(5, least(coalesce(p_dmg, 0), 25)) * case when l.together then 2 else 1 end;
  update public.walk_meet_log set dmg = least(dmg + d, 5000), last_hit = now(), updated_at = now() where meet_id = p_meet and user_id = me;
  return jsonb_build_object('ok', true, 'dmg', d);
end $$;
revoke all on function public.walk_meet_hit(uuid, int) from public, anon;
grant execute on function public.walk_meet_hit(uuid, int) to authenticated;

-- 任務完成（至少 2 個人真的走了 0.3 公里以上，而且合計公里達標或頭目被打倒）→ 每人 80 金幣＋一個玩偶；真的碰面一起走再加 80 金幣和一顆星星
create or replace function public.walk_meet_claim(p_meet uuid, p_pet uuid) returns jsonb
language plpgsql security definer set search_path = public as $$
declare me uuid := auth.uid(); r record; l public.walk_meet_log; c int; tg boolean;
begin
  if me is null or not exists (select 1 from public.pets where id = p_pet and owner_id = me) then raise exception 'not_owner'; end if;
  select * into r from public.walk_meet_active() a where a.meet_id = p_meet;
  if not found or not r.done then return jsonb_build_object('ok', false, 'why', 'notyet'); end if;
  select * into l from public.walk_meet_log where meet_id = p_meet and user_id = me for update;
  if not found or l.km < 0.3 then return jsonb_build_object('ok', false, 'why', 'walk'); end if;
  if l.claimed_at is not null then return jsonb_build_object('ok', false, 'why', 'claimed'); end if;
  tg := l.together; c := case when tg then 160 else 80 end;
  insert into public.pet_game (pet_id) values (p_pet) on conflict (pet_id) do nothing;
  update public.pet_game set coins = least(coins + c, 9999999),
         sold = sold || jsonb_build_object('toy', coalesce((sold->>'toy')::int, 0) - 1)
                     || case when tg then jsonb_build_object('star', coalesce((sold->>'star')::int, 0) - 1) else '{}'::jsonb end,
         updated_at = now() where pet_id = p_pet;
  update public.walk_meet_log set claimed_at = now() where meet_id = p_meet and user_id = me;
  return jsonb_build_object('ok', true, 'coins', c, 'together', tg, 'game', (select to_jsonb(g) from public.pet_game g where g.pet_id = p_pet));
end $$;
revoke all on function public.walk_meet_claim(uuid, uuid) from public, anon;
grant execute on function public.walk_meet_claim(uuid, uuid) to authenticated;

-- ===== 7. 收件匣 =====
create or replace function public.walk_inbox(p_mark boolean default false) returns jsonb
language plpgsql security definer set search_path = public as $$
declare me uuid := auth.uid(); res jsonb;
begin
  if me is null then return '{}'::jsonb; end if;
  select jsonb_build_object(
    'waves', coalesce((select jsonb_agg(x order by x.created_at desc) from (
        select w.id, w.emo, w.seen, w.created_at, w.from_user, p.name as pet_name, p.species, p.art, p.breed, p.colour,
               coalesce(nullif(pr.display_name, ''), '會員') as owner_name,
               (select f.status from public.friends f where f.a = least(me, w.from_user) and f.b = greatest(me, w.from_user)) as friend
          from public.walk_waves w left join public.pets p on p.id = w.from_pet left join public.profiles pr on pr.id = w.from_user
         where w.to_user = me and w.created_at > now() - interval '3 days' and not public.walk_blocked(me, w.from_user)
         order by w.created_at desc limit 20) x), '[]'::jsonb),
    'gifts', coalesce((select jsonb_agg(x order by x.created_at desc) from (
        select g.id, g.item, g.n, g.msg, g.created_at, p.name as pet_name, p.species, p.art, p.breed, p.colour,
               coalesce(nullif(pr.display_name, ''), '好友') as owner_name
          from public.walk_gifts g left join public.pets p on p.id = g.from_pet left join public.profiles pr on pr.id = g.from_user
         where g.to_user = me and g.claimed_at is null and g.created_at > now() - interval '30 days'
         order by g.created_at desc limit 20) x), '[]'::jsonb),
    'gifts_left', greatest(0, 3 - (select count(*) from public.walk_gifts where from_user = me and created_at > (date_trunc('day', now() at time zone 'Asia/Taipei') at time zone 'Asia/Taipei')))::int
  ) into res;
  if p_mark then update public.walk_waves set seen = true where to_user = me and not seen; end if;
  return res;
end $$;
revoke all on function public.walk_inbox(boolean) from public, anon;
grant execute on function public.walk_inbox(boolean) to authenticated;

-- 好友名單（送禮用）：已加好友，和他們的毛孩
create or replace function public.walk_friend_pets()
returns table (user_id uuid, owner_name text, pet_id uuid, name text, species text, breed text, colour text, art text)
language sql stable security definer set search_path = public as $$
  select pe.uid, coalesce(nullif(pr.display_name, ''), '好友'), p.id, p.name, p.species, p.breed, p.colour, p.art
    from (select case when f.a = auth.uid() then f.b else f.a end as uid from public.friends f
           where f.status = 'accepted' and auth.uid() in (f.a, f.b)) pe
    join public.pets p on p.owner_id = pe.uid
    left join public.profiles pr on pr.id = pe.uid
   where not public.walk_blocked(auth.uid(), pe.uid)
   order by pr.display_name, p.name limit 60
$$;
revoke all on function public.walk_friend_pets() from public, anon;
grant execute on function public.walk_friend_pets() to authenticated;

select 'walk social v1.135 installed' as result;
