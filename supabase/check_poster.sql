-- 查發佈者類型（只讀；不輸出 email、電話等個資）
do $$ declare r text; begin
select string_agg(x, ' ｜ ') into r from (
  select 'P '||left(p.id::text,8)||' admin='||coalesce(p.is_admin,false)||' has_email='||(u.email is not null)||' prov='||coalesce(u.raw_app_meta_data->>'provider','-') x
    from public.profiles p left join auth.users u on u.id=p.id where p.id='ab132f08-7126-41d3-b5f1-6dc1fd11b4ac' or coalesce(p.is_admin,false)
  union all
  select 'C '||c.name||' owner='||coalesce(left(c.owner_id::text,8),'null')||' at='||to_char(c.created_at,'MM-DD') from (select * from public.cases where source='site' order by created_at desc limit 25) c) t;
raise exception 'RESULT>>%', r; end $$;
