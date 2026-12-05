-- v1.176 布丁（b68c0733）：飼主在補充裡寫「更正年紀是4歲」，年紀欄位照飼主更正
update public.cases set age_text = '4歲' where id = 'b68c0733-eb61-4404-a3f8-7dbcfa90ad2f' and age_text like '7%';
select id, name, age_text from public.cases where id = 'b68c0733-eb61-4404-a3f8-7dbcfa90ad2f';
