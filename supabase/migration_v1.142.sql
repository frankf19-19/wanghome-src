-- v1.142 圓圓：毛色改短，Reel 標籤才不會被切掉
update public.cases set colour='三花（白、橘、黑）' where id='99d3a1f7-1420-4363-85c4-6752a6bc5aaa';
select colour from public.cases where id='99d3a1f7-1420-4363-85c4-6752a6bc5aaa';
