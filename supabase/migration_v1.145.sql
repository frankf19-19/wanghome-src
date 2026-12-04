-- 汪喵回家 migration v1.145 — 台中大里路易（站長代發 4da82b75、農業部匯入 9668f4ab，同一隻、同一支電話）：飼主 12/3 在 Threads 公告「路易找到了」，案件改成「已找到」。可重複執行。
update public.cases
   set status = 'found', found_at = coalesce(found_at, now()), updated_at = now()
 where id in ('4da82b75-6264-487f-b689-6cadf73a4200','9668f4ab-9bdc-4613-b03d-1f281ab6c71f') and status <> 'found';
select id, source, status, found_at from public.cases where id in ('4da82b75-6264-487f-b689-6cadf73a4200','9668f4ab-9bdc-4613-b03d-1f281ab6c71f');
