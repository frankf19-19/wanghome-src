-- v1.147 新北林口・奶茶（飼主臉書協尋，站長代發）：先隱藏，等站長看過 Reel 再公開發文
insert into public.cases (id,status,name,species,breed,sex,size,colour,age_text,features,collar_desc,lost_at,lost_city,lost_district,lost_place,lost_lat,lost_lng,photos,contact_name,contact_phone,phone_public,notes,edit_token,owner_id,source,social_ok,hidden,social_caption)
values ('8631b686-dc97-4a43-9e73-62290eba6d27','searching','奶茶','cat','米克斯（橘貓）','male','small','橘色虎斑','7 歲',
 '橘色虎斑貓男生，7 歲，已結紮。很怕生。','紅色項圈（上面有主人電話）',
 '2026-11-29 12:00:00+08','新北市','林口區','忠福路 337 巷',25.0792284,121.3557968,
 array['https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796380000000-naicha-2.jpg','https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796380000000-naicha-1.jpg','https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796380000000-naicha-3.jpg','https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796380000000-naicha-4.jpg'],
 '奶茶家人','0939620151',true,
 '另一支聯絡電話：周小姐 0983163992（主要聯絡人蔡先生 0939620151）。走失地點在林口南勢里忠福路 337 巷 25 號附近。奶茶很怕生，看到請不要嘗試抓他，請直接聯絡家人，家人會馬上過去。',
 encode(sha256(convert_to(gen_random_uuid()::text,'UTF8')),'hex'),
 'ab132f08-7126-41d3-b5f1-6dc1fd11b4ac','site',true,true,
 jsonb_build_object('fb','(待確認)','ig','(待確認)','th','(待確認)'))
on conflict (id) do nothing;
select id,name,hidden,array_length(photos,1) np from public.cases where id='8631b686-dc97-4a43-9e73-62290eba6d27';
