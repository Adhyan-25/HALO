begin;

create table public.halo_profiles (
    user_id uuid primary key references auth.users(id) on delete cascade,
    display_name text not null default '',
    constraint halo_display_name_limit check (char_length(display_name) <= 80)
);

alter table public.halo_profiles enable row level security;
revoke all on public.halo_profiles from public, anon, authenticated;
grant select, insert, update on public.halo_profiles to authenticated;

create policy halo_read_own_profile on public.halo_profiles
    for select to authenticated
    using (user_id = (select auth.uid()) and (select auth.jwt()->>'is_anonymous') = 'false');

create policy halo_insert_own_profile on public.halo_profiles
    for insert to authenticated
    with check (user_id = (select auth.uid()) and (select auth.jwt()->>'is_anonymous') = 'false');

create policy halo_update_own_profile on public.halo_profiles
    for update to authenticated
    using (user_id = (select auth.uid()) and (select auth.jwt()->>'is_anonymous') = 'false')
    with check (user_id = (select auth.uid()) and (select auth.jwt()->>'is_anonymous') = 'false');

commit;
