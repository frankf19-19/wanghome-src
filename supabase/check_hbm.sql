-- 查黑寶妹是否已經有案件（只讀）
do $$ declare r text; begin
select string_agg(left(id::text,8)||' '||name||' '||coalesce(lost_city,'')||coalesce(lost_district,'')||' src='||source||' hidden='||hidden||' '||to_char(created_at,'MM-DD'),' ｜ ') into r
 from public.cases where name like '%黑寶%' or name like '%泡泡%' or (lost_district like '%中寮%' and created_at > now()-interval '30 days');
raise exception 'RESULT>>%', coalesce(r,'none'); end $$;
