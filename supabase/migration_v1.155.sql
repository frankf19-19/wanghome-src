-- v1.155 桃園平鎮・黃黃（飼主臉書社團／Threads 協尋，站長代發）：先隱藏，等站長看過 Reel 再公開發文
insert into public.cases (id,status,name,species,breed,sex,size,colour,age_text,features,collar_desc,lost_at,lost_city,lost_district,lost_place,lost_lat,lost_lng,photos,contact_name,contact_phone,phone_public,has_chip,notes,edit_token,owner_id,source,social_ok,hidden,social_caption)
values ('b2e81abb-debf-4491-b2ff-16c0e87cefe4','searching','黃黃','dog','米克斯','unknown','large','虎斑','',
 '虎斑米克斯，身材壯碩，約 20 公斤。尾巴像鐮刀一樣彎，耳朵有時一隻立、一隻垂。很親人、很愛吃。有晶片。走失時身上沒有項圈。','沒有項圈',
 '2026-11-28 17:30:00+08','桃園市','平鎮區','中豐路／南勢二路（平鎮大潤發附近）',24.9160047,121.2106737,
 array['https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796400000000-huanghuang-1.jpg','https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796400000000-huanghuang-2.jpg','https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796400000000-huanghuang-3.jpg'],
 '應小姐','0936674337',true,true,
 '黃黃 11/28 傍晚 5:30 在桃園平鎮中豐路／南勢二路附近，被突然的警笛聲嚇到跑走。監視器拍到往南平路、楊梅（埔心）方向跑，可能嚇到躲起來。身上沒有項圈，但有晶片。看到請不要追，拍照記下時間地點，打給應小姐 0936-674-337。家人說找到一定紅包致謝。',
 encode(sha256(convert_to(gen_random_uuid()::text,'UTF8')),'hex'),
 'ab132f08-7126-41d3-b5f1-6dc1fd11b4ac','site',true,true,
 jsonb_build_object('fb','(待確認)','ig','(待確認)','th','(待確認)'))
on conflict (id) do nothing;
select id,name,hidden,array_length(photos,1) np from public.cases where id='b2e81abb-debf-4491-b2ff-16c0e87cefe4';
