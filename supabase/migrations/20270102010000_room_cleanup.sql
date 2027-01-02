-- 闲置房间自动清理 + 设置共享编辑支持

-- 0) 清理历史重复座位（同一用户在同一房间只保留一行），并加唯一约束
delete from public.members a
using public.members b
where a.room_code = b.room_code
  and a.user_id is not null
  and a.user_id = b.user_id
  and a.ctid > b.ctid;

create unique index if not exists members_room_user_uniq
  on public.members (room_code, user_id) where user_id is not null;

-- 1) 任何房间成员都可以修改房间设置（不再是房主专属），但房主身份不可被他人篡改
drop policy if exists rooms_update on public.rooms;
create policy rooms_update on public.rooms for update using (
  exists (
    select 1 from public.members m
    where m.room_code = rooms.code and m.user_id = auth.uid()
  )
) with check (
  exists (
    select 1 from public.members m
    where m.room_code = rooms.code and m.user_id = auth.uid()
  )
);

-- 2) updated_at 自动维护，并禁止非房主篡改 host_id
create or replace function public.rooms_guard() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if new.host_id is distinct from old.host_id and old.host_id is distinct from auth.uid() then
    raise exception '只有房主可以转让房主身份';
  end if;
  new.updated_at := now();
  return new;
end $$;

drop trigger if exists rooms_guard_trg on public.rooms;
create trigger rooms_guard_trg before update on public.rooms
for each row execute function public.rooms_guard();

-- 3) 闲置房间自动清理：2 小时无更新的房间连同成员一起删除
create extension if not exists pg_cron;

create or replace function public.purge_stale_rooms() returns void
language sql security definer set search_path = public as $$
  delete from public.rooms where updated_at < now() - interval '2 hours';
$$;

do $$
begin
  perform cron.unschedule('purge_stale_rooms');
exception when others then null;
end $$;

select cron.schedule('purge_stale_rooms', '*/15 * * * *', $$select public.purge_stale_rooms();$$);
