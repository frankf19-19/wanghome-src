-- v1.152 多多：地點文字去掉重複的「附近」
update public.cases set lost_place='高工路 大台中五金行' where id='5dcbec2e-1697-40f3-96fb-7d413a01cc68';
select lost_place from public.cases where id='5dcbec2e-1697-40f3-96fb-7d413a01cc68';
