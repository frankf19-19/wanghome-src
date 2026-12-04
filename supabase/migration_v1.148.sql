-- v1.148 奶茶：第一張照片換成沒有海報文字的裁切
update public.cases set photos[1]='https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796380000001-naicha-2.jpg' where id='8631b686-dc97-4a43-9e73-62290eba6d27';
select photos[1] from public.cases where id='8631b686-dc97-4a43-9e73-62290eba6d27';
