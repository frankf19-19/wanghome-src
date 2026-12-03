-- v1.140 旺來：FB／IG 貼文、FB／IG Reel、Threads 已由站長手動發完，標記已發避免之後自動重發
update public.cases set social_posted_at=now(), social_post=jsonb_build_object('manual',true,'at',now()) where id='81ec346f-74bd-4779-a56b-a073663bce75' and social_posted_at is null;
select id,social_posted_at from public.cases where id='81ec346f-74bd-4779-a56b-a073663bce75';
