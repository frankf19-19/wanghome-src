-- v1.154 多多：FB／IG 貼文、FB／IG Reel、Threads 已手動發完
update public.cases set social_posted_at=now(), social_post=jsonb_build_object('manual',true,'at',now()) where id='5dcbec2e-1697-40f3-96fb-7d413a01cc68' and social_posted_at is null;
select id,social_posted_at from public.cases where id='5dcbec2e-1697-40f3-96fb-7d413a01cc68';
