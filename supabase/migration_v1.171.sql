-- v1.171 黑寶妹：站長說「發新的」（12/5）——公開黑寶妹；農業部匯入的同一隻「泡泡」00730f69 隱藏（可復原）
-- 先標記「手動發文中」，避免自動發文用到還沒定案的文案
update public.cases set social_posted_at = coalesce(social_posted_at, now()), social_post = coalesce(social_post, jsonb_build_object('manual', true, 'at', now())),
       hidden = false
 where id = '2fdbb639-5dec-4e88-962b-a52c6c0bdb64';
update public.cases set hidden = true where id::text like '00730f69%' and source = 'moa' and name = '泡泡';
select id, name, source, hidden, social_posted_at is not null as posted from public.cases where id = '2fdbb639-5dec-4e88-962b-a52c6c0bdb64' or (id::text like '00730f69%');
