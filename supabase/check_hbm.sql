-- 網友在網站發的協尋（非站長代發、協尋中、沒隱藏）發文狀況（只讀，不含個資）
do $$ declare r text; begin
select string_agg(concat_ws(' ',left(id::text,8),name,species,lost_city||lost_district,'lost='||to_char(lost_at,'MM-DD'),'at='||to_char(created_at,'MM-DD'),'ok='||coalesce(social_ok::text,'null'),'posted='||(social_posted_at is not null),'reel='||(social_reel_url is not null),'np='||coalesce(array_length(photos,1),0),'own='||(owner_id is not null)),' ｜ ' order by created_at desc) into r
 from public.cases where source='site' and not by_admin and status='searching' and not coalesce(hidden,false);
raise exception 'RESULT>>%', coalesce(r,'none'); end $$;
