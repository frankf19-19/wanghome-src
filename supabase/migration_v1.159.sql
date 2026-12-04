-- v1.159 民眾送養・防壞人（第三期）：領養履歷、數量上限、失聯標記、雙方確認交接、寵物登記變更、送養紀錄保存
-- 全部先關著：site_flags 的 rehome_v2 = false 時，原本流程完全不變；站長確認後再打開。可重複執行。
create table if not exists public.site_flags (key text primary key, on_ boolean not null default false, updated_at timestamptz not null default now());
alter table public.site_flags enable row level security;
revoke all on public.site_flags from anon, authenticated;
insert into public.site_flags(key, on_) values ('rehome_v2', false) on conflict (key) do nothing;
create or replace function public.flag_on(k text) returns boolean language sql stable security definer set search_path = public as
$$ select coalesce((select on_ from public.site_flags where key = k), false) $$;
grant execute on function public.flag_on(text) to anon, authenticated;

-- 手機號碼正規化後的雜湊（只存雜湊，不存號碼）：同一支手機換帳號重新申請，紀錄還跟得上
create or replace function public.phone_hash(p text) returns text language sql immutable as $$
  select case when length(d) >= 8 then encode(sha256(convert_to('wm-phone:' || right(d, 9), 'UTF8')), 'hex') end
    from (select regexp_replace(translate(coalesce(p,''), '０１２３４５６７８９', '0123456789'), '\D', '', 'g') d) x
$$;

-- 交接、寵物登記變更、失聯標記的欄位
alter table public.rehome_apps add column if not exists adopter_confirm_at timestamptz;   -- 領養人按「已經接回家」
alter table public.rehome_apps add column if not exists chip_done_at timestamptz;          -- 領養人回報已辦寵物登記變更
alter table public.rehome_apps add column if not exists chip_proof text check (chip_proof is null or chip_proof ~ '^https://nopyhfpaykkiieudvoko\.supabase\.co/storage/v1/object/public/photos/cases/[^\s''"<>]+$');

create table if not exists public.rehome_flags (
  id          uuid primary key default gen_random_uuid(),
  app_id      uuid references public.rehome_apps(id) on delete set null,
  adopter_hash text,                -- 領養人手機雜湊（帳號刪掉也留得住）
  adopter_id  uuid,                 -- 不設外鍵：帳號刪除後仍保留紀錄
  owner_id    uuid,
  kind        text not null check (kind in ('lost','concern')),
  note        text check (char_length(coalesce(note,'')) <= 300),
  created_at  timestamptz not null default now(),
  resolved_at timestamptz
);
create index if not exists rehome_flags_adopter on public.rehome_flags(adopter_id);
create index if not exists rehome_flags_hash on public.rehome_flags(adopter_hash);
alter table public.rehome_flags enable row level security;
revoke all on public.rehome_flags from anon, authenticated;

-- 送養紀錄簿：完成送養就記一筆，帳號刪除也保留 3 年（防止刪帳號重來）；只有系統函式讀得到
create table if not exists public.rehome_ledger (
  app_id       uuid primary key,
  rehome_id    uuid,
  owner_id     uuid,
  adopter_id   uuid,
  adopter_hash text,
  owner_hash   text,
  pet_name     text,
  species      text,
  adopted_at   timestamptz not null default now()
);
create index if not exists rehome_ledger_adopter on public.rehome_ledger(adopter_id);
create index if not exists rehome_ledger_hash on public.rehome_ledger(adopter_hash);
alter table public.rehome_ledger enable row level security;
revoke all on public.rehome_ledger from anon, authenticated;

create or replace function public.rehome_ledger_trg() returns trigger language plpgsql security definer set search_path = public as $$
declare r public.rehomes;
begin
  if new.status = 'adopted' and (tg_op = 'INSERT' or old.status is distinct from 'adopted') then
    select * into r from public.rehomes where id = new.rehome_id;
    insert into public.rehome_ledger(app_id, rehome_id, owner_id, adopter_id, adopter_hash, owner_hash, pet_name, species)
      values (new.id, new.rehome_id, r.owner_id, new.applicant_id, public.phone_hash(new.contact_phone), public.phone_hash(r.contact_phone), r.name, r.species)
      on conflict (app_id) do nothing;
  end if;
  return new;
end $$;
drop trigger if exists rehome_ledger_trg on public.rehome_apps;
create trigger rehome_ledger_trg after insert or update of status on public.rehome_apps for each row execute function public.rehome_ledger_trg();
-- 補記已經完成的
insert into public.rehome_ledger(app_id, rehome_id, owner_id, adopter_id, adopter_hash, owner_hash, pet_name, species, adopted_at)
  select a.id, r.id, r.owner_id, a.applicant_id, public.phone_hash(a.contact_phone), public.phone_hash(r.contact_phone), r.name, r.species, coalesce(r.adopted_at, a.updated_at)
    from public.rehome_apps a join public.rehomes r on r.id = a.rehome_id where a.status = 'adopted'
  on conflict (app_id) do nothing;

-- 近況回報該交的次數：接回家第 1、7、30、90、180、270、365 天（超過 7 天寬限才算遲交）
create or replace function public.rehome_due_count(adopted timestamptz) returns integer language sql immutable as $$
  select count(*)::int from unnest(array[1,7,30,90,180,270,365]) d where adopted + make_interval(days => d + 7) < now()
$$;

-- 一個人的領養履歷（用帳號＋手機雜湊一起找）
create or replace function public.rehome_history_core(p_user uuid, p_hash text)
returns jsonb language sql stable security definer set search_path = public as $$
  with L as (select * from public.rehome_ledger where adopter_id = p_user or (p_hash is not null and adopter_hash = p_hash)),
       A as (select a.id, r.adopted_at, r.req_followup,
                    (select count(*) from public.rehome_updates u where u.app_id = a.id)::int as ups
               from public.rehome_apps a join public.rehomes r on r.id = a.rehome_id
              where a.status = 'adopted' and a.applicant_id = p_user)
  select jsonb_build_object(
    'adopted_total', (select count(*) from L),
    'adopted_12m',   (select count(*) from L where adopted_at > now() - interval '365 days'),
    'adopted_90d',   (select count(*) from L where adopted_at > now() - interval '90 days'),
    'due',           (select coalesce(sum(public.rehome_due_count(adopted_at)),0) from A where req_followup),
    'done',          (select coalesce(sum(least(ups, public.rehome_due_count(adopted_at))),0) from A where req_followup),
    'overdue',       (select count(*) from A where req_followup and ups < public.rehome_due_count(adopted_at)),
    'lost_open',     (select count(*) from public.rehome_flags f where f.kind = 'lost' and f.resolved_at is null and (f.adopter_id = p_user or (p_hash is not null and f.adopter_hash = p_hash))),
    'flags_total',   (select count(*) from public.rehome_flags f where (f.adopter_id = p_user or (p_hash is not null and f.adopter_hash = p_hash))),
    'chip_missing',  (select count(*) from public.rehome_apps a join public.rehomes r on r.id = a.rehome_id where a.applicant_id = p_user and a.status = 'adopted' and a.chip_done_at is null and r.adopted_at < now() - interval '30 days'),
    'as_owner',      (select count(*) from public.rehome_ledger where owner_id = p_user)
  )
$$;
revoke all on function public.rehome_history_core(uuid, text) from public, anon, authenticated;

-- 送養人看某份申請人的履歷（或自己看自己的）
create or replace function public.rehome_history_for(p_app uuid) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare a public.rehome_apps; r public.rehomes;
begin
  select * into a from public.rehome_apps where id = p_app;
  if a.id is null then raise exception '找不到這份申請'; end if;
  select * into r from public.rehomes where id = a.rehome_id;
  if auth.uid() is null or auth.uid() not in (r.owner_id, a.applicant_id) then raise exception '找不到這份申請'; end if;
  return public.rehome_history_core(a.applicant_id, public.phone_hash(a.contact_phone));
end $$;
revoke all on function public.rehome_history_for(uuid) from public, anon;
grant execute on function public.rehome_history_for(uuid) to authenticated;

-- 申請前的安全檢查（rehome_v2 打開才擋）
create or replace function public.rehome_apply_guard(p_user uuid, p_phone text) returns void
language plpgsql stable security definer set search_path = public as $$
declare h jsonb; n int;
begin
  if not public.flag_on('rehome_v2') then return; end if;
  h := public.rehome_history_core(p_user, public.phone_hash(p_phone));
  if (h->>'lost_open')::int > 0 then raise exception '有送養人聯絡不到你，請先回報那隻毛孩的近況，之後才能再申請'; end if;
  if (h->>'overdue')::int > 0 then raise exception '你有領養的毛孩還沒按時回報近況，先回報之後才能再申請'; end if;
  if (h->>'chip_missing')::int > 0 then raise exception '你有領養的毛孩還沒回報寵物登記變更，辦好之後才能再申請'; end if;
  if (h->>'adopted_90d')::int >= 2 then raise exception '最近 3 個月已經領養 2 隻了，先好好照顧他們，3 個月後再來申請'; end if;
  if (h->>'adopted_12m')::int >= 4 then raise exception '一年內已經領養 4 隻了，為了毛孩的安全，暫時不能再申請'; end if;
  select count(*) into n from public.rehome_apps where applicant_id = p_user and status in ('pending','talking','meet');
  if n >= 3 then raise exception '同時最多申請 3 隻，先等送養人回覆，或撤回其中一份'; end if;
end $$;
revoke all on function public.rehome_apply_guard(uuid, text) from public, anon, authenticated;

-- 送出申請：加上安全檢查（其他跟 v1.87 一樣）
create or replace function public.rehome_apply(p_rehome uuid, p_answers jsonb, p_intro text, p_name text, p_phone text)
returns uuid language plpgsql security definer set search_path = public as $$
declare me uuid := auth.uid(); r public.rehomes; aid uuid; st text; c text;
begin
  if me is null then raise exception '請先登入'; end if;
  if public.is_banned() then raise exception '帳號暫停使用'; end if;
  if not exists (select 1 from public.profiles where id = me and username is not null) then raise exception '申請領養前，請先設定會員 ID'; end if;
  select * into r from public.rehomes where id = p_rehome and not hidden;
  if r.id is null then raise exception '找不到這則送養'; end if;
  if r.owner_id = me then raise exception '這是你刊登的'; end if;
  if r.status <> 'open' then raise exception '這隻目前沒有開放申請'; end if;
  if public.chat_blocked(me, r.owner_id) then raise exception '無法申請這則送養'; end if;
  if jsonb_typeof(coalesce(p_answers, '{}'::jsonb)) <> 'object' or length(p_answers::text) > 6000 then raise exception '問卷格式錯誤'; end if;
  if coalesce(p_answers->>'adult', '') <> 'yes' then raise exception '領養人需要年滿 20 歲'; end if;
  c := p_answers->>'city';
  if coalesce(array_length(r.req_cities, 1), 0) > 0 and (c is null or not (c = any(r.req_cities))) then
    raise exception '送養人只送養到：%', array_to_string(r.req_cities, '、');
  end if;
  if char_length(btrim(coalesce(p_name, ''))) not between 1 and 20 then raise exception '請填怎麼稱呼你'; end if;
  if not public.rehome_phone_ok(p_phone) then raise exception '請填正確的手機號碼'; end if;
  if not public.rehome_text_ok(p_intro) then raise exception '內容不符合送養區規定'; end if;
  select id, status into aid, st from public.rehome_apps where rehome_id = p_rehome and applicant_id = me;
  if aid is not null and st <> 'withdrawn' then raise exception '你已經申請過這隻了'; end if;
  if (select count(*) from public.rehome_apps where applicant_id = me and created_at > now() - interval '1 day') >= 5 then
    raise exception '一天最多申請 5 隻，請先跟已申請的送養人聊聊';
  end if;
  perform public.rehome_apply_guard(me, p_phone);
  if aid is not null then
    update public.rehome_apps set answers = p_answers, intro = nullif(btrim(p_intro), ''), contact_name = btrim(p_name),
           contact_phone = btrim(p_phone), status = 'pending', id_checked = false, owner_agree_at = null, applicant_agree_at = null,
           created_at = now(), updated_at = now()
     where id = aid;
  else
    insert into public.rehome_apps(rehome_id, applicant_id, answers, intro, contact_name, contact_phone)
      values (p_rehome, me, p_answers, nullif(btrim(p_intro), ''), btrim(p_name), btrim(p_phone)) returning id into aid;
  end if;
  return aid;
end $$;

-- 領養人：已經接回家
create or replace function public.rehome_receive_confirm(p_app uuid) returns void
language plpgsql security definer set search_path = public as $$
declare a public.rehome_apps;
begin
  select * into a from public.rehome_apps where id = p_app;
  if a.id is null or a.applicant_id <> auth.uid() then raise exception '找不到這份領養紀錄'; end if;
  if a.status <> 'adopted' then raise exception '送養人按「完成送養」之後才能確認'; end if;
  update public.rehome_apps set adopter_confirm_at = coalesce(adopter_confirm_at, now()) where id = p_app;
end $$;

-- 領養人：已辦好寵物登記變更（可附照片）
create or replace function public.rehome_chip_done(p_app uuid, p_photo text default null) returns void
language plpgsql security definer set search_path = public as $$
declare a public.rehome_apps;
begin
  select * into a from public.rehome_apps where id = p_app;
  if a.id is null or a.applicant_id <> auth.uid() then raise exception '找不到這份領養紀錄'; end if;
  if a.status <> 'adopted' then raise exception '完成送養之後才能回報'; end if;
  update public.rehome_apps set chip_done_at = now(), chip_proof = coalesce(p_photo, chip_proof) where id = p_app;
end $$;

-- 送養人：聯絡不到領養人／擔心毛孩 → 標記，通知站長；領養人回報近況後「失聯」自動解除
create or replace function public.rehome_flag(p_app uuid, p_kind text, p_note text default null) returns void
language plpgsql security definer set search_path = public as $$
declare a public.rehome_apps; r public.rehomes; last timestamptz;
begin
  select * into a from public.rehome_apps where id = p_app;
  if a.id is null then raise exception '找不到這份申請'; end if;
  select * into r from public.rehomes where id = a.rehome_id;
  if r.owner_id <> auth.uid() then raise exception '只有送養人可以標記'; end if;
  if a.status <> 'adopted' then raise exception '完成送養之後才能標記'; end if;
  if p_kind not in ('lost','concern') then raise exception '格式錯誤'; end if;
  if p_kind = 'lost' then
    select max(created_at) into last from public.rehome_updates where app_id = p_app;
    if last is null and r.adopted_at > now() - interval '14 days' then raise exception '接回家還不到 14 天，先傳訊息問問看'; end if;
    if last > now() - interval '14 days' then raise exception '最近 14 天內對方有回報過，先傳訊息問問看'; end if;
    if exists (select 1 from public.rehome_flags where app_id = p_app and kind = 'lost' and resolved_at is null) then raise exception '已經標記過了'; end if;
  end if;
  insert into public.rehome_flags(app_id, adopter_hash, adopter_id, owner_id, kind, note)
    values (p_app, public.phone_hash(a.contact_phone), a.applicant_id, r.owner_id, p_kind, nullif(btrim(coalesce(p_note,'')), ''));
  insert into public.reports(target_type, target_id, reason, note, reporter_id)
    values ('user', a.applicant_id, 'other', left((case when p_kind = 'lost' then '【送養・領養人失聯】' else '【送養・擔心毛孩】' end) || r.name || '：' || coalesce(p_note,''), 500), auth.uid());
end $$;

create or replace function public.rehome_flag_resolve(p_app uuid) returns void
language plpgsql security definer set search_path = public as $$
declare a public.rehome_apps; r public.rehomes;
begin
  select * into a from public.rehome_apps where id = p_app;
  select * into r from public.rehomes where id = a.rehome_id;
  if a.id is null or not (r.owner_id = auth.uid() or public.is_admin()) then raise exception '找不到這份申請'; end if;
  update public.rehome_flags set resolved_at = now() where app_id = p_app and resolved_at is null;
end $$;

create or replace function public.rehome_flags_resolve_trg() returns trigger language plpgsql security definer set search_path = public as $$
begin
  update public.rehome_flags set resolved_at = now() where app_id = new.app_id and kind = 'lost' and resolved_at is null;
  return new;
end $$;
drop trigger if exists rehome_flags_resolve_trg on public.rehome_updates;
create trigger rehome_flags_resolve_trg after insert on public.rehome_updates for each row execute function public.rehome_flags_resolve_trg();

-- 一份申請的額外狀態（交接確認、登記變更、失聯標記），雙方都看得到
create or replace function public.rehome_app_extra(p_app uuid)
returns table(adopter_confirm_at timestamptz, chip_done_at timestamptz, chip_proof text, flag_open text, flag_at timestamptz, v2 boolean)
language sql stable security definer set search_path = public as $$
  select a.adopter_confirm_at, a.chip_done_at, a.chip_proof,
         (select f.kind from public.rehome_flags f where f.app_id = a.id and f.resolved_at is null order by f.created_at desc limit 1),
         (select f.created_at from public.rehome_flags f where f.app_id = a.id and f.resolved_at is null order by f.created_at desc limit 1),
         public.flag_on('rehome_v2')
    from public.rehome_apps a join public.rehomes r on r.id = a.rehome_id
   where a.id = p_app and auth.uid() in (r.owner_id, a.applicant_id)
$$;

revoke all on function public.rehome_receive_confirm(uuid), public.rehome_chip_done(uuid, text), public.rehome_flag(uuid, text, text),
  public.rehome_flag_resolve(uuid), public.rehome_app_extra(uuid) from public, anon;
grant execute on function public.rehome_receive_confirm(uuid), public.rehome_chip_done(uuid, text), public.rehome_flag(uuid, text, text),
  public.rehome_flag_resolve(uuid), public.rehome_app_extra(uuid) to authenticated;

-- 紀錄簿保存 3 年（每天健檢時順便清）
create or replace function public.rehome_ledger_cleanup() returns void language sql security definer set search_path = public as $$
  delete from public.rehome_ledger where adopted_at < now() - interval '3 years';
  delete from public.rehome_flags where created_at < now() - interval '3 years';
$$;
revoke all on function public.rehome_ledger_cleanup() from public, anon, authenticated;

select jsonb_build_object('flag', public.flag_on('rehome_v2'), 'ledger', (select count(*) from public.rehome_ledger)) as v1_159;
