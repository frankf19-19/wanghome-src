select c.id,c.name,c.source,c.created_at,c.owner_id,c.social_ok,c.social_posted_at,c.social_reel_url,c.social_poster_url,c.social_post,c.lost_city,c.lost_district,c.lost_place,c.lost_at,c.contact_name,c.phone_public,c.sex,c.age_text,c.breed,c.colour,c.features,c.has_chip,c.species,c.photos
from public.cases c join public.profiles p on p.id=c.owner_id and p.is_admin
order by c.created_at desc limit 2;
