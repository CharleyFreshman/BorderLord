-- Border Lord 联机：房间、成员、回合提交
-- 说明：房间状态（settings/state）以 jsonb 存储，前端房主客户端为权威端。

create table if not exists public.rooms (
  code        text primary key,
  host_id     uuid not null,
  settings    jsonb not null default '{}'::jsonb,
  state       jsonb,
  status      text not null default 'lobby',
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

create table if not exists public.members (
  room_code   text not null references public.rooms(code) on delete cascade,
  seat        int  not null,
  user_id     uuid,
  name        text not null,
  is_host     boolean not null default false,
  is_bot      boolean not null default false,
  ready       boolean not null default false,
  joined_at   timestamptz not null default now(),
  primary key (room_code, seat)
);

create table if not exists public.round_actions (
  room_code   text not null references public.rooms(code) on delete cascade,
  round_no    int  not null,
  seat        int  not null,
  action      jsonb not null,
  created_at  timestamptz not null default now(),
  primary key (room_code, round_no, seat)
);

alter table public.rooms         enable row level security;
alter table public.members       enable row level security;
alter table public.round_actions enable row level security;

-- 房间：所有人可读；登录者可建房（自己必须是房主）；只有房主可改/删
drop policy if exists rooms_read on public.rooms;
create policy rooms_read on public.rooms for select using (true);

drop policy if exists rooms_insert on public.rooms;
create policy rooms_insert on public.rooms for insert with check (host_id = auth.uid());

drop policy if exists rooms_update on public.rooms;
create policy rooms_update on public.rooms for update using (host_id = auth.uid()) with check (host_id = auth.uid());

drop policy if exists rooms_delete on public.rooms;
create policy rooms_delete on public.rooms for delete using (host_id = auth.uid());

-- 成员：所有人可读；自己入座或房主补人机；自己改自己的准备态；房主可踢人
drop policy if exists members_read on public.members;
create policy members_read on public.members for select using (true);

drop policy if exists members_insert on public.members;
create policy members_insert on public.members for insert with check (
  (user_id = auth.uid() and is_bot = false)
  or exists (select 1 from public.rooms r where r.code = room_code and r.host_id = auth.uid())
);

drop policy if exists members_update on public.members;
create policy members_update on public.members for update using (
  user_id = auth.uid()
  or exists (select 1 from public.rooms r where r.code = room_code and r.host_id = auth.uid())
) with check (
  user_id = auth.uid()
  or exists (select 1 from public.rooms r where r.code = room_code and r.host_id = auth.uid())
);

drop policy if exists members_delete on public.members;
create policy members_delete on public.members for delete using (
  user_id = auth.uid()
  or exists (select 1 from public.rooms r where r.code = room_code and r.host_id = auth.uid())
);

-- 回合提交：所有人可读；只能写自己的座位
drop policy if exists actions_read on public.round_actions;
create policy actions_read on public.round_actions for select using (true);

drop policy if exists actions_write on public.round_actions;
create policy actions_write on public.round_actions for insert with check (
  exists (
    select 1 from public.members m
    where m.room_code = room_code and m.seat = round_actions.seat and m.user_id = auth.uid()
  )
);

grant select, insert, update, delete on public.rooms         to anon, authenticated;
grant select, insert, update, delete on public.members       to anon, authenticated;
grant select, insert, update, delete on public.round_actions to anon, authenticated;

-- 实时订阅
do $$
begin
  begin
    alter publication supabase_realtime add table public.rooms;
  exception when duplicate_object then null;
  end;
  begin
    alter publication supabase_realtime add table public.members;
  exception when duplicate_object then null;
  end;
  begin
    alter publication supabase_realtime add table public.round_actions;
  exception when duplicate_object then null;
  end;
end $$;
