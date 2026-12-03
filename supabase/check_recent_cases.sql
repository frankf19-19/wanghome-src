select (select json_agg(x) from (select jobname,schedule,active from cron.job where jobname like 'wanghome-social%') x) jobs,
(select json_agg(y) from (select d.status,d.start_time,left(d.return_message,100) m from cron.job_run_details d join cron.job j on j.jobid=d.jobid where j.jobname='wanghome-social' order by d.start_time desc limit 3) y) runs,
(select json_agg(z) from (select id,status_code,left(content,700) c,created from net._http_response order by created desc limit 4) z) http;
