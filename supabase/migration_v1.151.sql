-- v1.151 台中南區・多多（飼主臉書／Threads 協尋，站長代發）：先隱藏，等站長看過 Reel 再公開發文
insert into public.cases (id,status,name,species,breed,sex,size,colour,age_text,features,collar_desc,lost_at,lost_city,lost_district,lost_place,lost_lat,lost_lng,photos,contact_name,contact_phone,phone_public,reward,notes,edit_token,owner_id,source,social_ok,hidden,social_caption)
values ('5dcbec2e-1697-40f3-96fb-7d413a01cc68','searching','多多','dog','瑪爾濟斯','unknown','small','白色','13 歲',
 '白色瑪爾濟斯，13 歲，小型犬，很膽小、個性謹慎，可能會鑽進小縫裡。有心臟病，需要定時吃藥（目前身上的藥量不多）。沒有晶片。','',
 '2026-11-25 17:40:00+08','台中市','南區','高工路（大台中五金行附近）',24.1137070,120.6571904,
 array['https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796390000000-duoduo-1.jpg','https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796390000000-duoduo-2.jpg'],
 '多多家人','0918270275',true,10000,
 '多多 11/25 傍晚約 5:40 後，在台中南區高工路附近的寵物美容旅館走失（大台中五金行附近）。家人懸賞新臺幣 10,000 元。多多有心臟病、要按時吃藥，很膽小，看到請不要追，拍照記下時間地點，馬上打 0918-270-275。無論是否尋獲，任何線索家人都非常感謝。',
 encode(sha256(convert_to(gen_random_uuid()::text,'UTF8')),'hex'),
 'ab132f08-7126-41d3-b5f1-6dc1fd11b4ac','site',true,true,
 jsonb_build_object('fb','(待確認)','ig','(待確認)','th','(待確認)'))
on conflict (id) do nothing;
select id,name,hidden,reward,array_length(photos,1) np from public.cases where id='5dcbec2e-1697-40f3-96fb-7d413a01cc68';
