-- 查黑寶妹相關案件細節（只讀）
do $$ declare r text; begin
select string_agg(concat_ws(' ',left(id::text,8),name,'lost='||to_char(lost_at,'MM-DD'),'st='||status,'sex='||sex,'col='||colour,'place='||lost_place,'feat='||left(features,100),'notes='||left(notes,100),'chip='||has_chip,'ph='||right(contact_phone,3),'np='||coalesce(array_length(photos,1),0),'posted='||(social_posted_at is not null)),' ｜ ') into r
 from public.cases where id::text like '00730f69%';
raise exception 'RESULT>>%', coalesce(r,'none'); end $$;
