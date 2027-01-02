-- 去重历史座位并加唯一约束（幂等，可重复执行）
delete from public.members a
using public.members b
where a.room_code = b.room_code
  and a.user_id is not null
  and a.user_id = b.user_id
  and a.ctid > b.ctid;

create unique index if not exists members_room_user_uniq
  on public.members (room_code, user_id) where user_id is not null;

-- 确保房间设置对全体成员开放修改（幂等重建策略）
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
