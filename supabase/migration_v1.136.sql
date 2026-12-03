-- 汪喵回家 migration v1.136 — 文山木柵黑色米克斯女生（d81fab25）飼主在 FB 私訊告知已找到：案件改成「已找到」。可重複執行。
update public.cases
   set status = 'found', found_at = coalesce(found_at, now()), updated_at = now()
 where id = 'd81fab25-9d5d-4f22-bc44-f200638e0216' and status <> 'found';
select id, status, found_at from public.cases where id = 'd81fab25-9d5d-4f22-bc44-f200638e0216';
