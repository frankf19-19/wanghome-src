-- v1.178 photo_focus 加「五官清楚度」fr（0～1：看得到兩隻眼睛的正面照＋頭夠大），Reel／海報挑封面用
alter table public.photo_focus add column if not exists fr real;
select count(*) as rows from public.photo_focus;
