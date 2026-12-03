-- v1.139 站長代發協尋：cases.social_caption {fb,ig,th} 寫好每隻毛孩各別的文案，auto-reel 和 social-post 就會自動做 Reel 並發整套
alter table public.cases add column if not exists social_caption jsonb;
revoke select (social_caption) on public.cases from anon, authenticated;

-- 嘉義民雄・旺來（飼主臉書協尋，站長代發）
insert into public.cases (id,status,name,species,breed,sex,size,colour,age_text,features,has_chip,lost_at,lost_city,lost_district,lost_place,lost_lat,lost_lng,photos,contact_name,contact_phone,phone_public,notes,edit_token,owner_id,source,social_ok,social_caption)
values ('81ec346f-74bd-4779-a56b-a073663bce75','searching','旺來','dog','貴賓','male','small','杏色（淺棕色）捲毛','14 歲',
 '杏色捲毛的貴賓男生，14 歲，有晶片。走失時有包尿布。',true,
 '2026-11-24 11:00:00+08','嘉義縣','民雄鄉','山中村',23.5171366,120.4107596,
 array['https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796300000000-wanglai-1.jpg',
       'https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796300000000-wanglai-4.jpg',
       'https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796300000000-wanglai-5.jpg',
       'https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796300000000-wanglai-2.jpg',
       'https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796300000000-wanglai-3.jpg'],
 '旺來的姐姐','0977394001',true,
 '旺來有心臟病，需要三餐吃藥。只有走失當天的監視器有拍到，之後就沒有其他消息。嘉義地區的朋友看到請聯絡姐姐。',
 encode(sha256(convert_to(gen_random_uuid()::text,'UTF8')),'hex'),
 'ab132f08-7126-41d3-b5f1-6dc1fd11b4ac','site',true,
 jsonb_build_object(
 'fb',$c$「旺來已經 9 天沒回家了。他 14 歲、心臟不好，每天三餐都要吃藥。」

🐾 旺來｜14 歲的杏色貴賓男生，有晶片
📍 嘉義縣民雄鄉山中村
🕚 11/24 早上約 11 點走失
👀 走失時身上包著尿布

只有當天的監視器拍到他，之後就再也沒有消息。年紀這麼大、又要吃藥，在外面多待一天都很辛苦。

住嘉義、民雄附近的朋友，騎車、散步、倒垃圾的時候，請幫忙多看一眼騎樓、草叢、車底和廟口。

看到請不要追、不要大聲叫，先拍照、記下時間和地點，馬上打給姐姐：
0977394001
旺來的姐姐

線索也可以到汪喵回家回報：https://wangmiaotw.com/p/81ec346f-74bd-4779-a56b-a073663bce75

汪喵回家只是幫忙集中力量的網站，完全免費。做這個網站的初衷很簡單：希望每一隻走失的毛孩，都能早一點回到家人身邊。

⭐ 想知道旺來有沒有回家？點這裡一鍵追蹤，有人看到、平安回家都會第一時間通知你：
https://wangmiaotw.com/p/81ec346f-74bd-4779-a56b-a073663bce75?f=1

你不用很會找狗，只要住在附近、願意多看一眼就夠了。加入汪喵回家，下次你家附近有毛孩走失，你就是多出來的那雙眼睛 🐾

#汪喵回家 #走失協尋 #狗狗走失 #嘉義狗狗走失 #民雄
Android／電腦免下載，直接打開：https://wangmiaotw.com/app
App Store 搜尋『汪喵回家』$c$,
 'ig',$c$「旺來已經 9 天沒回家了。他 14 歲、心臟不好，每天三餐都要吃藥。」

🐾 旺來｜14 歲的杏色貴賓男生，有晶片
📍 嘉義縣民雄鄉山中村
🕚 11/24 早上約 11 點走失
👀 走失時身上包著尿布

只有當天的監視器拍到他，之後就再也沒有消息。年紀這麼大、又要吃藥，在外面多待一天都很辛苦。

住嘉義、民雄附近的朋友，出門時請幫忙多看一眼騎樓、草叢、車底和廟口。

看到請不要追、不要大聲叫，先拍照、記下時間和地點，馬上打給姐姐：
0977394001
旺來的姐姐

線索也可以到汪喵回家回報（網址在個人簡介）

汪喵回家只是幫忙集中力量的網站，完全免費。做這個網站的初衷很簡單：希望每一隻走失的毛孩，都能早一點回到家人身邊。

⭐ 想知道旺來有沒有回家？點個人簡介的連結，找到旺來按「追蹤」，有消息第一時間通知你

你不用很會找狗，只要住在附近、願意多看一眼就夠了。加入汪喵回家，下次你家附近有毛孩走失，你就是多出來的那雙眼睛 🐾

#汪喵回家 #走失協尋 #狗狗走失 #嘉義狗狗走失 #民雄 #貴賓
Android 免下載：點個人簡介的連結就能用
App Store 搜尋『汪喵回家』$c$,
 'th',$c$旺來 14 歲了，心臟不好、要三餐吃藥，已經走失 9 天 🥺

📍 嘉義縣民雄鄉山中村
🕚 11/24 早上約 11 點
🐩 杏色貴賓男生，有晶片，走失時包著尿布

嘉義、民雄的朋友，出門時幫忙多看一眼。看到請不要追，拍照記下地點，打給姐姐：
0977394001
旺來的姐姐

汪喵回家只是幫忙集中力量的免費網站，初衷是讓每一隻走失的毛孩都能早點回家。加入汪喵回家，附近有毛孩走失時你會收到通知，一起當附近毛孩的眼睛 🐾
App Store 搜尋『汪喵回家』$c$))
on conflict (id) do nothing;
select id,name,status,array_length(photos,1) np,length(social_caption->>'th') th_len from public.cases where id='81ec346f-74bd-4779-a56b-a073663bce75';
