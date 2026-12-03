-- v1.141 桃園大溪・圓圓（飼主臉書協尋，站長代發）：先隱藏，等站長看過 Reel 再公開發文
insert into public.cases (id,status,name,species,breed,sex,size,colour,features,collar_desc,lost_at,lost_city,lost_district,lost_place,lost_lat,lost_lng,photos,contact_name,contact_phone,phone_public,notes,edit_token,owner_id,source,social_ok,hidden,social_caption)
values ('99d3a1f7-1420-4363-85c4-6752a6bc5aaa','searching','圓圓','cat','米克斯（三花貓）','female','small','三花（白底、橘色和黑灰虎斑）',
 '三花貓女生，沒有剪耳。有鼻涕和眼淚，走路時頭會歪一邊。','灰色項圈',
 '2026-11-24 01:30:00+08','桃園市','大溪區','三元二街 41 巷',24.8825870,121.2691429,
 array['https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796360000000-yuanyuan-1.jpg',
       'https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796360000000-yuanyuan-2.jpg',
       'https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796360000000-yuanyuan-3.jpg',
       'https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796360000000-yuanyuan-4.jpg'],
 '圓圓家人','0905354167',true,
 '另一支聯絡電話：0970342129。圓圓身體不太舒服（有鼻涕、眼淚，走路頭會歪），家人很擔心。協助找回圓圓，飼主提供懸賞金新臺幣 10,000 元。',
 encode(sha256(convert_to(gen_random_uuid()::text,'UTF8')),'hex'),
 'ab132f08-7126-41d3-b5f1-6dc1fd11b4ac','site',true,true,
 jsonb_build_object('fb','(待站長看過 Reel 後確認)','ig','(待確認)','th','(待確認)'))
on conflict (id) do nothing;
select id,name,hidden,array_length(photos,1) np from public.cases where id='99d3a1f7-1420-4363-85c4-6752a6bc5aaa';
