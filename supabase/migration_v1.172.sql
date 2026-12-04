-- v1.172 新北三芝・貝貝（2024/11/17 在三芝橫山走失，救援人懸賞 5 萬，站長代發）：先隱藏，等站長看過 Reel 再公開發文
insert into public.cases (id,status,name,species,breed,sex,size,colour,features,collar_desc,lost_at,lost_city,lost_district,lost_place,lost_lat,lost_lng,photos,contact_name,contact_phone,phone_public,has_chip,neutered,reward,notes,edit_token,owner_id,source,social_ok,hidden,by_admin,social_caption)
values ('83ee615f-98ee-404f-89e2-e749d9f83488','searching','貝貝','dog','米克斯（台灣土狗）','female','medium','白色',
 '白色台灣土狗女生，身體瘦、腿長。耳朵立起來，沒有剪耳。舌頭有黑斑。已結紮、有晶片。很親人、也親狗。走失時戴深藍色、有白色骨頭圖案的項圈（可能已經舊了或脫落）。','深藍色骨頭圖案項圈（可能已脫落）',
 '2024-11-17 12:00:00+08','新北市','三芝區','橫山中路與隆山路附近（橫山）',25.2596889,121.5455162,
 array['https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796510000000-beibei-1.jpg','https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796510000000-beibei-2.jpg'],
 '陳小姐','0916183373',true,true,true,50000,
 '另一位聯絡人：李小姐 0927-324-351。貝貝是救援人從小救回來、送到台北協會送養的狗狗，2024/11/17 被領養人帶到新北三芝橫山中路與隆山路附近的山上，在不熟悉的地方走失。救援人一直沒有放棄，平安尋獲獎金新臺幣 50,000 元。看到請拍照、記下時間地點，打給陳小姐 0916-183-373 或李小姐 0927-324-351。',
 encode(sha256(convert_to(gen_random_uuid()::text,'UTF8')),'hex'),
 null,'site',true,true,true,
 jsonb_build_object('fb','(待站長看過 Reel 後確認)','ig','(待確認)','th','(待確認)'))
on conflict (id) do nothing;
select id,name,hidden,by_admin,array_length(photos,1) np from public.cases where id='83ee615f-98ee-404f-89e2-e749d9f83488';
