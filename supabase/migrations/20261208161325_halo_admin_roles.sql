begin;

create table public.halo_user_roles (
    user_id uuid not null references auth.users(id) on delete cascade,
    role text not null check (role in ('admin', 'owner')),
    created_by uuid references auth.users(id) on delete set null,
    created_at timestamptz not null default now(),
    primary key (user_id, role)
);

create table public.halo_admin_audit (
    id bigint generated always as identity primary key,
    actor_user_id uuid references auth.users(id) on delete set null,
    action text not null check (action in ('owner_bootstrapped', 'owner_revoked', 'admin_role_granted', 'admin_role_revoked', 'metadata_updated')),
    target_user_id uuid references auth.users(id) on delete set null,
    details jsonb not null default '{}'::jsonb check (jsonb_typeof(details) = 'object'),
    created_at timestamptz not null default now()
);

alter table public.halo_user_roles enable row level security;
alter table public.halo_admin_audit enable row level security;
revoke all on public.halo_user_roles, public.halo_admin_audit from public, anon, authenticated;
grant select, insert, delete on public.halo_user_roles to service_role;
grant select, insert on public.halo_admin_audit to service_role;
grant usage, select on sequence public.halo_admin_audit_id_seq to service_role;

create function public.halo_bootstrap_first_owner(target uuid)
returns void
language plpgsql
security definer
set search_path = pg_catalog, public, auth
as $$
begin
    perform pg_advisory_xact_lock(hashtextextended('halo-first-owner-bootstrap', 0));
    if not exists (select 1 from auth.users where id = target and email_confirmed_at is not null) then
        raise exception 'Target must be an existing email-verified Auth user.';
    end if;
    if exists (select 1 from public.halo_user_roles where role = 'owner') then
        raise exception 'An owner is already configured.';
    end if;
    insert into public.halo_user_roles(user_id, role) values (target, 'owner');
    insert into public.halo_admin_audit(action, target_user_id, details)
      values ('owner_bootstrapped', target, jsonb_build_object('role', 'owner'));
end;
$$;

create function public.halo_revoke_owner(target uuid)
returns void
language plpgsql
security definer
set search_path = pg_catalog, public, auth
as $$
declare
    owner_count bigint;
begin
    perform pg_advisory_xact_lock(hashtextextended('halo-first-owner-bootstrap', 0));
    select count(*) into owner_count from public.halo_user_roles where role = 'owner';
    if not exists (select 1 from public.halo_user_roles where user_id = target and role = 'owner') then
        raise exception 'Target is not an owner.';
    end if;
    if owner_count <= 1 then
        raise exception 'The last owner cannot be revoked.';
    end if;
    delete from public.halo_user_roles where user_id = target and role = 'owner';
    insert into public.halo_admin_audit(action, target_user_id, details)
      values ('owner_revoked', target, jsonb_build_object('role', 'owner'));
end;
$$;

revoke all on function public.halo_bootstrap_first_owner(uuid) from public, anon, authenticated;
revoke all on function public.halo_revoke_owner(uuid) from public, anon, authenticated;
grant execute on function public.halo_bootstrap_first_owner(uuid) to service_role;
grant execute on function public.halo_revoke_owner(uuid) to service_role;

commit;
