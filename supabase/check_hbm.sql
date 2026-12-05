-- 麥麥照片的頭臉分數（只讀）
do $$ declare r text; begin
select string_agg(p||' s='||s||' x='||x||' y='||y,' ｜ ') into r from public.photo_focus where p in ('cases/1796395125083-qvbxfk','cases/1796395126334-r1wm6c','cases/1796395127270-7cpxnk','cases/1796395128353-h2bjyu');
raise exception 'RESULT>>%', coalesce(r,'none'); end $$;
