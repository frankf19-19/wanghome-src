-- v1.164 照片焦點：每張毛孩照片的頭臉位置（AI 自動偵測），清單縮圖裁切時對準頭臉，不會切到
create table if not exists public.photo_focus (
  p text primary key,            -- storage 路徑（photos/ 後面、去掉 _t 和副檔名），例如 cases/1796400000000-a
  x smallint not null,           -- 頭臉中心：左右 0～100（%）
  y smallint not null,           -- 頭臉中心：上下 0～100（%）
  s real,                        -- 偵測分數（0＝沒找到，用預設）
  at timestamptz not null default now()
);
alter table public.photo_focus enable row level security;
drop policy if exists "photo_focus read" on public.photo_focus;
create policy "photo_focus read" on public.photo_focus for select using (true);
revoke all on public.photo_focus from anon, authenticated;
grant select on public.photo_focus to anon, authenticated;
create index if not exists photo_focus_at on public.photo_focus(at);
select 'ok' as v1_164;
