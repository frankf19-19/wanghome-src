-- v1.170 黑寶妹：地點只寫到中寮鄉（原本重複「南投中寮」），拿掉海報那張照片（文字太多，Reel 背景很亂）
update public.cases set lost_place = null,
  photos = array['https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796500000000-heibaomei-1.jpg','https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796500000000-heibaomei-2.jpg']
 where id = '2fdbb639-5dec-4e88-962b-a52c6c0bdb64';
select id, lost_place, array_length(photos,1) np from public.cases where id = '2fdbb639-5dec-4e88-962b-a52c6c0bdb64';
