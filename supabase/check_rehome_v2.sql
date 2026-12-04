-- 送養防壞人（v1.159）測試：交易裡跑完就復原，不會留下資料
do $$
declare o uuid; a uuid; r1 uuid; r2 uuid; r3 uuid; a1 uuid; a2 uuid; a3 uuid; L text[] := '{}'; j jsonb; t text; x record;
  ph text[] := array['https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796400000000-huanghuang-1.jpg'];
  ans jsonb := '{"adult":"yes","city":"桃園市","housing":"own","family":"all_agree","kids":"none","exp":"now","daytime":"often","sleep":"indoor","cant_keep":"return","vet":"yes","followup":"yes","visit":"yes","contract":"yes","when":"month"}';
begin
  update public.site_flags set on_ = true where key = 'rehome_v2';
  select id into o from public.profiles where username is not null and id <> 'ab132f08-7126-41d3-b5f1-6dc1fd11b4ac' order by created_at limit 1;
  a := 'ab132f08-7126-41d3-b5f1-6dc1fd11b4ac';
  perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true); execute 'set local role authenticated';
  insert into public.rehomes(species,name,photos,city,contact_name,contact_phone,req_contract) values('dog','測一',ph,'桃園市','王','0912345678',false) returning id into r1;
  insert into public.rehomes(species,name,photos,city,contact_name,contact_phone,req_contract) values('dog','測二',ph,'桃園市','王','0912345678',false) returning id into r2;
  insert into public.rehomes(species,name,photos,city,contact_name,contact_phone,req_contract) values('cat','測三',ph,'桃園市','王','0912345678',false) returning id into r3;
  execute 'reset role';
  -- 領養人申請三隻
  perform set_config('request.jwt.claims', json_build_object('sub',a,'role','authenticated')::text, true); execute 'set local role authenticated';
  a1 := public.rehome_apply(r1, ans, 'hi', '傅', '0987-654-321');
  a2 := public.rehome_apply(r2, ans, 'hi', '傅', '0987654321');
  a3 := public.rehome_apply(r3, ans, 'hi', '傅', '0987654321');
  L := array_append(L, '1 同時申請 3 隻 OK'::text);
  execute 'reset role';
  -- 送養人完成兩隻
  perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true); execute 'set local role authenticated';
  perform public.rehome_app_set(a1,'meet'); perform public.rehome_complete(a1);
  perform public.rehome_app_set(a2,'meet'); perform public.rehome_complete(a2);
  j := public.rehome_history_for(a3); L := array_append(L, ('2 送養人看第三份申請的履歷：'||j::text)::text);
  execute 'reset role';
  select count(*) into x from public.rehome_ledger where app_id in (a1,a2); L := array_append(L, ('3 紀錄簿筆數：'||(select count(*) from public.rehome_ledger where app_id in (a1,a2)))::text);
  -- 第三份撤回後重新申請：3 個月內已 2 隻 → 應該擋
  perform set_config('request.jwt.claims', json_build_object('sub',a,'role','authenticated')::text, true); execute 'set local role authenticated';
  perform public.rehome_app_set(a3,'withdrawn');
  begin perform public.rehome_apply(r3, ans, 'again', '傅', '0987654321'); L := array_append(L, '4 三個月內第 3 隻竟然可以申請（錯）'::text); exception when others then L := array_append(L, ('4 數量上限擋住 OK：'||sqlerrm)::text); end;
  -- 交接確認、寵物登記
  perform public.rehome_receive_confirm(a1); perform public.rehome_chip_done(a1, null);
  select * into x from public.rehome_app_extra(a1); L := array_append(L, ('5 交接確認 '||(x.adopter_confirm_at is not null)||'・登記變更 '||(x.chip_done_at is not null)||'・v2 '||x.v2)::text);
  begin perform public.rehome_flag(a1,'lost','test'); L := array_append(L, '6 領養人自己標記失聯（錯）'::text); exception when others then L := array_append(L, ('6 領養人不能標記 OK：'||sqlerrm)::text); end;
  execute 'reset role';
  -- 送養人：剛完成就標記失聯 → 應該擋（14 天）
  perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true); execute 'set local role authenticated';
  begin perform public.rehome_flag(a2,'lost','聯絡不到'); L := array_append(L, '7 剛完成就能標記失聯（錯）'::text); exception when others then L := array_append(L, ('7 14 天內不能標記 OK：'||sqlerrm)::text); end;
  execute 'reset role';
  perform set_config('request.jwt.claims', '', true);
  update public.rehomes set adopted_at = now() - interval '40 days' where id = r2;
  perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true); execute 'set local role authenticated';
  begin perform public.rehome_flag(a2,'lost','打電話都沒接'); L := array_append(L, '8 40 天沒回報標記失聯 OK'::text); exception when others then L := array_append(L, ('8 標記失聯失敗：'||sqlerrm)::text); end;
  j := public.rehome_history_for(a3); L := array_append(L, ('9 標記後履歷：'||j::text)::text);
  execute 'reset role';
  select count(*) into x from public.reports where target_id = a and note like '【送養・領養人失聯】%'; L := array_append(L, ('10 站長收到檢舉：'||(select count(*) from public.reports where target_id = a and note like '【送養・領養人失聯】%'))::text);
  -- 換一個帳號、同一支手機申請 → 履歷要跟著（用雜湊比對）
  L := array_append(L, ('11 同手機換帳號的履歷：'||public.rehome_history_core(o, public.phone_hash('0987 654 321'))::text)::text);
  -- 領養人回報近況 → 失聯自動解除
  perform set_config('request.jwt.claims', json_build_object('sub',a,'role','authenticated')::text, true); execute 'set local role authenticated';
  perform public.rehome_update_add(a2, '很好喔', null);
  execute 'reset role';
  L := array_append(L, ('12 回報後還有未解除的失聯：'||(select count(*) from public.rehome_flags where app_id = a2 and resolved_at is null))::text);
  -- 開關關掉：原本流程不擋
  update public.site_flags set on_ = false where key = 'rehome_v2';
  perform set_config('request.jwt.claims', json_build_object('sub',a,'role','authenticated')::text, true); execute 'set local role authenticated';
  begin perform public.rehome_apply(r3, ans, 'again', '傅', '0987654321'); L := array_append(L, '13 開關關掉時照舊可以申請 OK'::text); exception when others then L := array_append(L, ('13 開關關掉卻被擋：'||sqlerrm)::text); end;
  execute 'reset role';
  raise exception 'RESULT>>%', array_to_string(L, ' ## ');
end $$;
