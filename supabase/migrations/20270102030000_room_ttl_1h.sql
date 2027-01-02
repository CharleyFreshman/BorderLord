-- 闲置房间回收阈值改为 1 小时（幂等，可重复执行）
create or replace function public.purge_stale_rooms() returns void
language sql security definer set search_path = public as $$
  delete from public.rooms where updated_at < now() - interval '1 hour';
$$;

do $$
begin
  perform cron.unschedule('purge_stale_rooms');
exception when others then null;
end $$;

select cron.schedule('purge_stale_rooms', '*/15 * * * *', $$select public.purge_stale_rooms();$$);
