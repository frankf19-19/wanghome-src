select json_build_object(
 'errors',(select coalesce(json_agg(x),'[]') from (select msg, route, build, count(*) n, max(at) last, min(src) src, min(line) line from public.client_errors where at > now()-interval '14 days' group by msg, route, build order by n desc limit 60) x),
 'health',public.health_check(),
 'rehomes',(select json_agg(x) from (select status,hidden,count(*) n from public.rehomes group by 1,2) x),
 'apps',(select json_agg(x) from (select status,count(*) n from public.rehome_apps group by 1) x)
);
