-- 查黑寶妹相關案件細節（只讀）
do $$ declare r text; begin
select string_agg(left(id::text,8)||' '||name||' lost='||to_char(lost_at,'MM-DD HH24:MI')||' st='||status||' sex='||coalesce(sex,'')||' col='||coalesce(colour,'')||' place='||coalesce(lost_place,'')||' feat='||left(coalesce(features,''),80)||' notes='||left(coalesce(notes,''),80)||' ph='||coalesce(right(contact_phone,3),'')||' np='||coalesce(array_length(photos,1),0)||' posted='||(social_posted_at is not null),' ｜ ') into r
 from public.cases where id::text like '00730f69%' or id::text like '709a80ef%';
raise exception 'RESULT>>%', coalesce(r,'none'); end $$;
