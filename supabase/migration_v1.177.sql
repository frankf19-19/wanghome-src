-- v1.177 網友協尋補發：麥麥、咕咕、米酒、布丁（b68c0733）FB／IG 貼文、FB／IG Reel、Threads 已手動發完（12/5）
update public.cases set social_posted_at = coalesce(social_posted_at, now()), social_post = coalesce(social_post, jsonb_build_object('manual', true, 'at', now()))
 where id in ('3cd4eb02-4c0c-417f-aaeb-8b2b386f43ae','b96076b0-8b65-4ec0-a61a-afbb9b718882','6aa27152-668a-4b44-be64-955af8547b91','b68c0733-eb61-4404-a3f8-7dbcfa90ad2f');
select name, social_posted_at is not null as posted from public.cases where id in ('3cd4eb02-4c0c-417f-aaeb-8b2b386f43ae','b96076b0-8b65-4ec0-a61a-afbb9b718882','6aa27152-668a-4b44-be64-955af8547b91','b68c0733-eb61-4404-a3f8-7dbcfa90ad2f');
