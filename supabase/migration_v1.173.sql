-- v1.173 貝貝：站長說「可以發」（12/5），公開案件；先標記手動發文，避免自動發文
update public.cases set hidden = false, social_posted_at = coalesce(social_posted_at, now()), social_post = coalesce(social_post, jsonb_build_object('manual', true, 'at', now()))
 where id = '83ee615f-98ee-404f-89e2-e749d9f83488';
select id, name, hidden, social_posted_at is not null as posted from public.cases where id = '83ee615f-98ee-404f-89e2-e749d9f83488';
