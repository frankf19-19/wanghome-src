-- 送養流程端到端測試（全部在交易裡跑，最後故意丟錯誤讓所有資料「復原」，不會留下任何東西）
do $$
declare
  o uuid; a uuid; rid uuid; rid2 uuid; aid uuid; aid2 uuid; cid uuid; L text[] := '{}'; v record; n int; t text;
  ph text[] := array['https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796400000000-huanghuang-1.jpg'];
  ans jsonb := '{"adult":"yes","city":"桃園市","housing":"own","family":"all_agree","kids":"none","exp":"now","daytime":"often","sleep":"indoor","cant_keep":"return","vet":"yes","followup":"yes","visit":"yes","contract":"yes","when":"month"}';
  procedure_ok boolean;
begin
  select id into o from public.profiles where username is not null and id <> 'ab132f08-7126-41d3-b5f1-6dc1fd11b4ac' order by created_at limit 1;
  a := 'ab132f08-7126-41d3-b5f1-6dc1fd11b4ac';
  -- 1 送養人刊登
  perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true);
  execute 'set local role authenticated';
  begin
    insert into public.rehomes(species,name,sex,photos,city,district,contact_name,contact_phone,req_cities,fee)
      values('dog','測試小黑','male',ph,'桃園市','平鎮區','王小姐','0912345678','{}',0) returning id into rid;
    L := L || ('1 刊登 OK '||rid);
  exception when others then L := L || ('1 刊登失敗：'||sqlerrm); end;
  begin
    insert into public.rehomes(species,name,photos,city,contact_name,contact_phone) values('dog','電話0912345678',ph,'桃園市','王','0912345678');
    L := L || '1b 名字放電話竟然可以刊登（應該擋）'::text;
  exception when others then L := L || ('1b 名字放電話被擋 OK：'||sqlerrm); end;
  begin
    insert into public.rehomes(species,name,photos,city,contact_name,contact_phone,story) values('dog','小白',ph,'桃園市','王','0912345678','售價 3000');
    L := L || '1c 售價竟然可以刊登（應該擋）'::text;
  exception when others then L := L || ('1c 買賣字眼被擋 OK：'||sqlerrm); end;
  begin
    insert into public.rehomes(species,name,photos,city,contact_name,contact_phone,fee) values('dog','小白',ph,'桃園市','王','0912345678',500);
    L := L || '1d 收費沒寫原因竟然可以（應該擋）'::text;
  exception when others then L := L || ('1d 收費沒寫原因被擋 OK：'||sqlerrm); end;
  insert into public.rehomes(species,name,photos,city,contact_name,contact_phone,req_cities) values('cat','測試小咪',ph,'臺北市','王小姐','0912345678',array['臺北市']) returning id into rid2;
  -- 2 公開列表不含電話
  execute 'reset role'; execute 'set local role anon';
  select count(*) into n from public.rehomes_public where id = rid; L := L || ('2 未登入看得到刊登：'||n);
  begin select contact_phone into t from public.rehomes where id = rid; L := L || ('2b 未登入讀得到 rehomes 電話？'||coalesce(t,'讀不到')); exception when others then L := L || ('2b 未登入讀 rehomes 被擋 OK'); end;
  execute 'reset role';
  -- 3 申請人申請
  perform set_config('request.jwt.claims', json_build_object('sub',a,'role','authenticated')::text, true);
  execute 'set local role authenticated';
  begin select contact_phone into t from public.rehomes where id = rid; L := L || ('3a 別人讀得到送養人電話？'||coalesce(t,'讀不到 OK')); exception when others then L := L || ('3a 讀 rehomes 被擋 OK'); end;
  begin aid := public.rehome_apply(rid, ans, '我很喜歡狗', '傅先生', '0987654321'); L := L || ('3 申請 OK'); exception when others then L := L || ('3 申請失敗：'||sqlerrm); end;
  begin perform public.rehome_apply(rid, ans, '再申請', '傅先生', '0987654321'); L := L || '3b 重複申請竟然可以'::text; exception when others then L := L || ('3b 重複申請被擋 OK：'||sqlerrm); end;
  begin perform public.rehome_apply(rid2, ans, '想領養', '傅先生', '0987654321'); L := L || '3c 縣市不符竟然可以申請'::text; exception when others then L := L || ('3c 縣市不符被擋 OK：'||sqlerrm); end;
  begin cid := public.chat_open('rehome', aid); L := L || '3d 還沒同意就能開聊天（應該擋）'::text; exception when others then L := L || ('3d 還沒回覆前不能聊天 OK：'||sqlerrm); end;
  select owner_phone into t from public.rehome_app_get(aid); L := L || ('3e 申請人看送養人電話（應該空）：'||coalesce(t,'空 OK'));
  begin perform public.rehome_app_set(aid,'meet'); L := L || '3f 申請人自己改成同意見面（應該擋）'::text; exception when others then L := L || ('3f 申請人不能自己同意 OK：'||sqlerrm); end;
  execute 'reset role';
  -- 4 送養人看申請、再聊聊、同意見面
  perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true);
  execute 'set local role authenticated';
  select contact_phone, status into v from public.rehome_apps_for(rid) where id = aid; L := L || ('4 送養人看到申請，電話（應該空）：'||coalesce(v.contact_phone,'空 OK')||' 狀態 '||v.status);
  select count(*) into n from public.rehome_inbox(); L := L || ('4b 送養人通知數：'||n);
  begin perform public.rehome_app_set(aid,'talking'); L := L || '4c 再聊聊 OK'::text; exception when others then L := L || ('4c 再聊聊失敗：'||sqlerrm); end;
  begin cid := public.chat_open('rehome', aid); L := L || ('4d 開聊天 OK'); exception when others then L := L || ('4d 開聊天失敗：'||sqlerrm); end;
  begin perform public.chat_send(cid, '你好', null); L := L || '4e 傳訊息 OK'::text; exception when others then L := L || ('4e 傳訊息失敗（可能參數不同）：'||sqlerrm); end;
  begin perform public.rehome_complete(aid); L := L || '4f 還沒見面就完成送養（應該擋）'::text; exception when others then L := L || ('4f 沒見面不能完成 OK：'||sqlerrm); end;
  begin perform public.rehome_app_set(aid,'meet'); L := L || '4g 同意見面 OK'::text; exception when others then L := L || ('4g 同意見面失敗：'||sqlerrm); end;
  begin perform public.rehome_meet_set(aid, now()+interval '2 days', '平鎮公園'); L := L || '4h 約時間地點 OK'::text; exception when others then L := L || ('4h 約時間失敗：'||sqlerrm); end;
  select contact_phone into t from public.rehome_apps_for(rid) where id = aid; L := L || ('4i 同意見面後送養人看到電話：'||coalesce(t,'空（錯）'));
  begin perform public.rehome_complete(aid); L := L || '4j 沒簽切結書就完成（應該擋）'::text; exception when others then L := L || ('4j 沒簽切結不能完成 OK：'||sqlerrm); end;
  begin perform public.rehome_agree(aid, false); L := L || '4k 沒核對證件就簽（應該擋）'::text; exception when others then L := L || ('4k 要核對證件 OK：'||sqlerrm); end;
  perform public.rehome_agree(aid, true);
  execute 'reset role';
  perform set_config('request.jwt.claims', json_build_object('sub',a,'role','authenticated')::text, true);
  execute 'set local role authenticated';
  select owner_phone into t from public.rehome_app_get(aid); L := L || ('5 申請人同意見面後看到送養人電話：'||coalesce(t,'空（錯）'));
  select count(*) into n from public.rehome_inbox(); L := L || ('5b 申請人通知數：'||n);
  begin perform public.rehome_meets(); L := L || '5c 見面提醒 OK'::text; exception when others then L := L || ('5c 見面提醒失敗：'||sqlerrm); end;
  perform public.rehome_agree(aid, false); L := L || '5d 申請人簽切結'::text;
  execute 'reset role';
  perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true);
  execute 'set local role authenticated';
  begin perform public.rehome_complete(aid); L := L || '6 完成送養 OK'::text; exception when others then L := L || ('6 完成送養失敗：'||sqlerrm); end;
  select status into t from public.rehomes where id = rid; L := L || ('6b 刊登狀態：'||t);
  begin update public.rehomes set status='open' where id = rid; select status into t from public.rehomes where id = rid; L := L || ('6c 完成後改回開放？現在：'||t); exception when others then L := L || ('6c 改狀態錯：'||sqlerrm); end;
  begin delete from public.rehomes where id = rid; get diagnostics n = row_count; L := L || ('6d 送養人刪刊登（應該擋）刪了 '||n); exception when others then L := L || ('6d 刪除被擋 OK：'||sqlerrm); end;
  execute 'reset role';
  perform set_config('request.jwt.claims', json_build_object('sub',a,'role','authenticated')::text, true);
  execute 'set local role authenticated';
  begin perform public.rehome_update_add(aid, '到家第一天很乖', null); L := L || '7 近況回報 OK'::text; exception when others then L := L || ('7 近況回報失敗：'||sqlerrm); end;
  begin perform public.rehome_share_set(aid, true); L := L || '7b 公開近況 OK'::text; exception when others then L := L || ('7b 公開近況失敗：'||sqlerrm); end;
  begin perform public.rehome_followups(); L := L || '7c 追蹤提醒 OK'::text; exception when others then L := L || ('7c 追蹤提醒失敗：'||sqlerrm); end;
  select count(*) into n from public.rehome_my_apps(); L := L || ('7d 我的申請數：'||n);
  execute 'reset role'; execute 'set local role anon';
  select count(*) into n from public.rehome_public_updates(rid); L := L || ('7e 公開近況（未登入）筆數：'||n);
  execute 'reset role';
  -- 8 撤回後重新申請、下架自動婉拒
  perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true);
  execute 'set local role authenticated';
  update public.rehomes set req_cities='{}' where id = rid2;
  execute 'reset role';
  perform set_config('request.jwt.claims', json_build_object('sub',a,'role','authenticated')::text, true);
  execute 'set local role authenticated';
  aid2 := public.rehome_apply(rid2, ans, '想領養', '傅先生', '0987654321');
  perform public.rehome_app_set(aid2,'withdrawn');
  begin aid2 := public.rehome_apply(rid2, ans, '想再申請', '傅先生', '0987654321'); L := L || '8 撤回後重新申請 OK'::text; exception when others then L := L || ('8 撤回後重新申請失敗：'||sqlerrm); end;
  execute 'reset role';
  perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true);
  execute 'set local role authenticated';
  update public.rehomes set status='closed' where id = rid2;
  execute 'reset role';
  select status into t from public.rehome_apps where id = aid2; L := L || ('8b 下架後申請狀態（應該 declined）：'||t);
  begin
    perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true);
    execute 'set local role authenticated';
    perform public.rehome_decline_note(aid2, '謝謝你');
    L := L || '8c 婉拒留言 OK'::text;
    execute 'reset role';
  exception when others then L := L || ('8c 婉拒留言：'||sqlerrm); execute 'reset role'; end;
  raise exception 'RESULT>>%', array_to_string(L, ' ## ');
end $$;
