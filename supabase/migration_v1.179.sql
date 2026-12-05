-- v1.179 麥麥：第 4 張是正面、看得到五官，換成第一張（封面）
update public.cases set photos = array[photos[4], photos[1], photos[2], photos[3]]
 where id = '3cd4eb02-4c0c-417f-aaeb-8b2b386f43ae' and array_length(photos,1) = 4 and photos[4] like '%1796395128353-h2bjyu%';
select array_length(photos,1) n, photos[1] like '%h2bjyu%' as front_first from public.cases where id = '3cd4eb02-4c0c-417f-aaeb-8b2b386f43ae';
