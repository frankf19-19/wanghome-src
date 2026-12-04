-- 查貝貝是否已經有案件（只讀）
do $$ declare r text; begin
select string_agg(concat_ws(' ',left(id::text,8),name,lost_city||lost_district,'src='||source,'hidden='||hidden,'lost='||to_char(lost_at,'YYYY-MM-DD'),'ph='||right(contact_phone,3),'posted='||(social_posted_at is not null),'np='||coalesce(array_length(photos,1),0)),' ｜ ') into r
 from public.cases where name like '%貝貝%' or (lost_district like '%三芝%');
raise exception 'RESULT>>%', coalesce(r,'none'); end $$;
