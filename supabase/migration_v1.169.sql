-- v1.169 南投中寮・黑寶妹（臉書協尋社團，救援團體懸賞 3 萬，站長代發）：先隱藏，等站長看過 Reel 再公開發文
-- 同一隻：農業部遺失啟事匯入的「泡泡」00730f69（晶片名稱泡泡、電話同一支），先不動，等站長決定
insert into public.cases (id,status,name,species,breed,sex,size,colour,features,collar_desc,lost_at,lost_city,lost_district,lost_place,lost_lat,lost_lng,photos,contact_name,contact_phone,phone_public,has_chip,reward,notes,edit_token,owner_id,source,social_ok,hidden,by_admin,social_caption)
values ('2fdbb639-5dec-4e88-962b-a52c6c0bdb64','searching','黑寶妹','dog','米克斯（台灣土狗）','female','medium','全黑（嘴邊有白毛）',
 '全身黑色，身體細長、非常瘦，脊椎骨很明顯。嘴邊有白毛，尾巴細細的、會捲起來，耳朵立起來。有晶片，晶片名稱「泡泡」。走失時沒有項圈。膽小、不親狗，叫她不會過來，越叫她會走越快。','沒有項圈',
 '2026-11-15 12:00:00+08','南投縣','中寮鄉','南投中寮',23.8790,120.7667,
 array['https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796500000000-heibaomei-1.jpg','https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796500000000-heibaomei-2.jpg','https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796500000000-heibaomei-3.jpg'],
 '黑寶妹家人','0938168322',true,true,30000,
 '黑寶妹是救援回來的狗狗，流浪很久才終於有個家，在南投中寮走失。救援團體提供懸賞獎金新臺幣 30,000 元。她很膽小，看到請不要追、也不要叫她（越叫她會走越快），先拍照記下時間地點，再打 0938-168-322。',
 encode(sha256(convert_to(gen_random_uuid()::text,'UTF8')),'hex'),
 null,'site',true,true,true,
 jsonb_build_object('fb','(待站長看過 Reel 後確認)','ig','(待確認)','th','(待確認)'))
on conflict (id) do nothing;
select id,name,hidden,by_admin,array_length(photos,1) np from public.cases where id='2fdbb639-5dec-4e88-962b-a52c6c0bdb64';
