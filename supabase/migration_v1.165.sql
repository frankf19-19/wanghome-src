-- v1.165 photo_focus：讓主機（service_role）可以寫入
grant select, insert, update, delete on public.photo_focus to service_role;
select 'ok' as v1_165;
