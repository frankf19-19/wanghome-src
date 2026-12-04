-- v1.158 黃黃：FB／IG 貼文、FB／IG Reel、Threads 已手動發完
update public.cases set social_posted_at=now(), social_post=jsonb_build_object('manual',true,'at',now()) where id='b2e81abb-debf-4491-b2ff-16c0e87cefe4' and social_posted_at is null;
select id,social_posted_at from public.cases where id='b2e81abb-debf-4491-b2ff-16c0e87cefe4';
