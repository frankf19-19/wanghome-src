-- v1.144 圓圓：FB／IG 貼文、FB／IG Reel、Threads 已手動發完
update public.cases set social_posted_at=now(), social_post=jsonb_build_object('manual',true,'at',now()) where id='99d3a1f7-1420-4363-85c4-6752a6bc5aaa' and social_posted_at is null;
select id,social_posted_at from public.cases where id='99d3a1f7-1420-4363-85c4-6752a6bc5aaa';
