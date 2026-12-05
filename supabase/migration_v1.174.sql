-- v1.174 桃園平鎮・黃黃：飼主 12/5 早上 7:40 在 Threads 公告「黃黃回家了」（自己走回家），案件改成「已回家」。可重複執行。
update public.cases set status = 'found', found_at = coalesce(found_at, now()), updated_at = now()
 where id = 'b2e81abb-debf-4491-b2ff-16c0e87cefe4' and status <> 'found';
select id, name, status, found_at from public.cases where id = 'b2e81abb-debf-4491-b2ff-16c0e87cefe4';
