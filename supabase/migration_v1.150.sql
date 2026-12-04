-- v1.150 奶茶：FB／IG 貼文、FB／IG Reel（含街景）、Threads 已手動發完
update public.cases set social_posted_at=now(), social_post=jsonb_build_object('manual',true,'at',now()) where id='8631b686-dc97-4a43-9e73-62290eba6d27' and social_posted_at is null;
select id,social_posted_at from public.cases where id='8631b686-dc97-4a43-9e73-62290eba6d27';
