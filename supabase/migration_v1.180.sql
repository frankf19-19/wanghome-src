-- v1.180 送養新規則（rehome_v2）全站打開：站長 2026-12-05 確認上線。可重複執行。
insert into public.site_flags(key, on_) values ('rehome_v2', true) on conflict (key) do update set on_ = true;
select jsonb_build_object('rehome_v2', (select on_ from public.site_flags where key='rehome_v2')) as v1_180;
