-- 管理員先用 rehome_v2（v1.162／v1.163）測試：交易裡跑完就復原，不會留下資料
do $$
declare adm uuid; o uuid; u2 uuid; r1 uuid; r2 uuid; r3 uuid; a1 uuid; a2 uuid; a3 uuid; L text[] := '{}'; x record; g boolean;
  ph text[] := array['https://nopyhfpaykkiieudvoko.supabase.co/storage/v1/object/public/photos/cases/1796400000000-huanghuang-1.jpg'];
  ans jsonb := '{"adult":"yes","city":"桃園市","housing":"own","family":"all_agree","kids":"none","exp":"now","daytime":"often","sleep":"indoor","cant_keep":"return","vet":"yes","followup":"yes","visit":"yes","contract":"yes","when":"month"}';
begin
  select on_ into g from public.site_flags where key='rehome_v2'; L := array_append(L, ('0 全站開關（應該 false）：'||g)::text);
  select id into adm from public.profiles where is_admin order by created_at limit 1;
  select id into o from public.profiles where username is not null and not coalesce(is_admin,false) order by created_at limit 1;
  select id into u2 from public.profiles where username is not null and not coalesce(is_admin,false) and id<>o order by created_at limit 1;
  perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true); execute 'set local role authenticated';
  L := array_append(L, ('1 一般會員看到的開關（應該 false）：'||public.flag_on('rehome_v2'))::text);
  insert into public.rehomes(species,name,photos,city,contact_name,contact_phone,req_contract) values('dog','測一',ph,'桃園市','王','0912345678',false) returning id into r1;
  insert into public.rehomes(species,name,photos,city,contact_name,contact_phone,req_contract) values('dog','測二',ph,'桃園市','王','0912345678',false) returning id into r2;
  insert into public.rehomes(species,name,photos,city,contact_name,contact_phone,req_contract) values('cat','測三',ph,'桃園市','王','0912345678',false) returning id into r3;
  execute 'reset role';
  perform set_config('request.jwt.claims', json_build_object('sub',adm,'role','authenticated')::text, true); execute 'set local role authenticated';
  L := array_append(L, ('2 管理員看到的開關（應該 true）：'||public.flag_on('rehome_v2'))::text);
  a1 := public.rehome_apply(r1, ans, 'hi', '管', '0987654321'); a2 := public.rehome_apply(r2, ans, 'hi', '管', '0987654321'); a3 := public.rehome_apply(r3, ans, 'hi', '管', '0987654321');
  execute 'reset role';
  perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true); execute 'set local role authenticated';
  perform public.rehome_app_set(a1,'meet'); perform public.rehome_complete(a1);
  perform public.rehome_app_set(a2,'meet'); perform public.rehome_complete(a2);
  select * into x from public.rehome_app_extra(a1); L := array_append(L, ('3 一般送養人 × 管理員領養人：送養人那邊顯示新版（應該 true）：'||x.v2)::text);
  execute 'reset role';
  perform set_config('request.jwt.claims', json_build_object('sub',adm,'role','authenticated')::text, true); execute 'set local role authenticated';
  select * into x from public.rehome_app_extra(a1); L := array_append(L, ('4 領養人（管理員）那邊顯示新版（應該 true）：'||x.v2)::text);
  perform public.rehome_app_set(a3,'withdrawn');
  begin perform public.rehome_apply(r3, ans, 'again', '管', '0987654321'); L := array_append(L, '5 管理員三個月內第 3 隻竟然可以申請（錯）'::text); exception when others then L := array_append(L, ('5 管理員受新規則限制 OK：'||sqlerrm)::text); end;
  perform public.rehome_receive_confirm(a1); L := array_append(L, '6 管理員按「已接回家」OK'::text);
  execute 'reset role';
  if u2 is not null then
    perform set_config('request.jwt.claims', json_build_object('sub',u2,'role','authenticated')::text, true); execute 'set local role authenticated';
    a3 := public.rehome_apply(r3, ans, 'hi', '一般', '0911222333');
    execute 'reset role';
    perform set_config('request.jwt.claims', json_build_object('sub',o,'role','authenticated')::text, true); execute 'set local role authenticated';
    select * into x from public.rehome_app_extra(a3); L := array_append(L, ('7 兩個一般會員之間（應該 false，維持舊流程）：'||x.v2)::text);
    execute 'reset role';
  end if;
  raise exception 'RESULT>>%', array_to_string(L, ' ｜ ');
end $$;
