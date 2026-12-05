-- v1.175 網友協尋：這些之前已經手動發過 FB／IG（Business Suite 查得到），補上「已發文」標記；並列出還沒發的完整 id
update public.cases set social_posted_at = coalesce(social_posted_at, created_at + interval '1 hour'), social_post = coalesce(social_post, jsonb_build_object('manual', true, 'backfill', '2026-12-05'))
 where source = 'site' and not by_admin and status = 'searching' and social_posted_at is null
   and left(id::text, 8) in ('37023462','6f212dfe','c7c44bc4','2e091312','78289162','ca9bcc04','fa8e0a11','b222bbd9','e050637b','4eee7f15','cb646778','1271c49a','9e7e84d3','db9b4289');
select string_agg(id::text || ' ' || name, ' ｜ ') as unposted from public.cases
 where source = 'site' and not by_admin and status = 'searching' and not coalesce(hidden, false) and social_posted_at is null;
