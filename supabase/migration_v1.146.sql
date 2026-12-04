-- v1.146 旺來：站長說留最新的就好。11/24 那筆（8c1ffff8）跟 12/3 新建的（81ec346f）重複，舊的隱藏（不刪）。可重複執行。
update public.cases set hidden=true, updated_at=now() where id='8c1ffff8-8216-4f85-862a-52062a0a6add' and hidden is not true;
select id, name, status, hidden, created_at from public.cases where id in ('8c1ffff8-8216-4f85-862a-52062a0a6add','81ec346f-74bd-4779-a56b-a073663bce75');
