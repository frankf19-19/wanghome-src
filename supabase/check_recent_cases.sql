select c.id,c.name,c.status,c.source,c.created_at,c.social_ok,c.social_posted_at is not null as posted,c.social_reel_url is not null as reel,(p.is_admin) adm,c.lost_city,c.lost_district,c.contact_name,c.phone_public,array_length(c.photos,1) np,c.photos[1] p1
from public.cases c left join public.profiles p on p.id=c.owner_id
where c.contact_phone like '%0977394001%' or c.name like '%旺來%' or c.created_at>now()-interval '6 days' order by c.created_at desc limit 8;
