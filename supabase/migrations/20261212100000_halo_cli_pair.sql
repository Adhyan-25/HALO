begin;

create table public.halo_cli_pairs (
    device_hash text primary key check (device_hash ~ '^[0-9a-f]{64}$'),
    user_hash text not null unique check (user_hash ~ '^[0-9a-f]{64}$'),
    token_hash text unique check (token_hash ~ '^[0-9a-f]{64}$'),
    provider text not null check (provider in ('openai','anthropic','gemini','groq','openrouter')),
    model text not null check (model ~ '^[A-Za-z0-9._:/-]{1,120}$'),
    state text not null default 'pending' check (state in ('pending','approved','authorized','denied')),
    user_id uuid references auth.users(id) on delete cascade,
    connection_nonce text,
    expires_at timestamptz not null default (now() + interval '5 minutes'),
    next_poll_at timestamptz
);
create index halo_cli_pairs_expiry on public.halo_cli_pairs(expires_at);

create table public.halo_cli_pair_limits (
    bucket text primary key,
    uses integer not null,
    expires_at timestamptz not null
);
create index halo_cli_pair_limits_expiry on public.halo_cli_pair_limits(expires_at);

alter table public.halo_cli_pairs enable row level security;
alter table public.halo_cli_pair_limits enable row level security;
revoke all on public.halo_cli_pairs, public.halo_cli_pair_limits from public, anon, authenticated, service_role;

create function public.halo_cli_take_quota(bucket_name text, maximum integer)
returns boolean language sql set search_path = pg_catalog, pg_temp as $$
    with counted as (
        insert into public.halo_cli_pair_limits as limits values (bucket_name, 1, now() + interval '1 minute')
        on conflict (bucket) do update set
            uses = case when limits.expires_at <= now() then 1 else limits.uses + 1 end,
            expires_at = case when limits.expires_at <= now() then excluded.expires_at else limits.expires_at end
        where limits.expires_at <= now() or limits.uses < maximum
        returning 1
    ) select exists(select from counted)
$$;
revoke all on function public.halo_cli_take_quota(text,integer) from public, anon, authenticated, service_role;

-- The hosted service authenticates the browser user before providing user_id.
-- This function is the sole database entry point for device authorization.
create function public.halo_cli_pair(op text, data jsonb)
returns jsonb language plpgsql security definer set search_path = pg_catalog, pg_temp as $$
declare
    pair public.halo_cli_pairs;
    actor uuid;
    saved_nonce text;
    connection jsonb;
    unavailable constant jsonb := '{"status":"unavailable"}';
    expired constant jsonb := '{"status":"expired"}';
    slow constant jsonb := '{"status":"slow_down"}';
begin
    if jsonb_typeof(data) is distinct from 'object' then return unavailable; end if;
    if op = 'start' then
        if coalesce(data->>'device_hash','') !~ '^[0-9a-f]{64}$'
            or coalesce(data->>'user_hash','') !~ '^[0-9a-f]{64}$'
            or coalesce(data->>'client_bucket','') !~ '^[0-9a-f]{64}$'
            or coalesce(data->>'provider','') not in ('openai','anthropic','gemini','groq','openrouter')
            or coalesce(data->>'model','') !~ '^[A-Za-z0-9._:/-]{1,120}$'
            or data->>'model' = 'auto'
            or (data->>'provider' = 'openrouter' and data->>'model' like 'openrouter/%')
        then return unavailable; end if;
        if not public.halo_cli_take_quota('start-global',120)
            or not public.halo_cli_take_quota('start:' || (data->>'client_bucket'),6)
        then return slow; end if;
        delete from public.halo_cli_pairs where device_hash in
            (select device_hash from public.halo_cli_pairs where expires_at <= now() order by expires_at limit 64);
        delete from public.halo_cli_pair_limits where bucket in
            (select bucket from public.halo_cli_pair_limits where expires_at <= now() order by expires_at limit 64);
        insert into public.halo_cli_pairs(device_hash,user_hash,provider,model)
            values (data->>'device_hash',data->>'user_hash',data->>'provider',data->>'model')
            on conflict do nothing;
        if not found then return unavailable; end if;
        return '{"status":"pending"}';
    end if;

    if op in ('inspect','approve','deny') then
        if coalesce(data->>'user_hash','') !~ '^[0-9a-f]{64}$'
            or coalesce(data->>'user_id','') !~* '^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$'
        then return unavailable; end if;
        actor := (data->>'user_id')::uuid;
        if not exists(select from auth.users where id=actor and email_confirmed_at is not null
            and not coalesce(is_anonymous,false) and (banned_until is null or banned_until <= now()))
        then return unavailable; end if;
        if not public.halo_cli_take_quota('browser:' || actor::text,12) then return slow; end if;
        select * into pair from public.halo_cli_pairs where user_hash=data->>'user_hash' for update;
        if not found or pair.expires_at <= clock_timestamp() or pair.state <> 'pending'
            or (pair.user_id is not null and pair.user_id <> actor)
        then return unavailable; end if;
        if op = 'deny' then
            if pair.user_id is distinct from actor or pair.provider is distinct from data->>'provider'
                or pair.model is distinct from data->>'model' then return unavailable; end if;
            update public.halo_cli_pairs set state='denied' where device_hash=pair.device_hash;
            return '{"status":"denied"}';
        end if;
        select nonce into saved_nonce from public.halo_provider_connections
            where user_id=actor and provider=pair.provider for share;
        if not found or (pair.connection_nonce is not null and pair.connection_nonce <> saved_nonce)
        then return unavailable; end if;
        if op='inspect' then
            update public.halo_cli_pairs set user_id=actor, connection_nonce=saved_nonce where device_hash=pair.device_hash;
            return jsonb_build_object('status','ok','provider',pair.provider,'model',pair.model);
        end if;
        if pair.user_id is distinct from actor or pair.connection_nonce is distinct from saved_nonce
            or pair.provider is distinct from data->>'provider' or pair.model is distinct from data->>'model'
        then return unavailable; end if;
        update public.halo_cli_pairs set state='approved' where device_hash=pair.device_hash;
        return '{"status":"approved"}';
    end if;

    if op='poll' then
        if coalesce(data->>'device_hash','') !~ '^[0-9a-f]{64}$'
            or coalesce(data->>'token_hash','') !~ '^[0-9a-f]{64}$'
        then return unavailable; end if;
        select * into pair from public.halo_cli_pairs where device_hash=data->>'device_hash' for update;
        if not found or pair.expires_at <= clock_timestamp() or pair.state='authorized' then return expired; end if;
        if pair.state='denied' then return '{"status":"denied"}'; end if;
        if pair.next_poll_at > clock_timestamp() then return slow; end if;
        if pair.state='pending' then
            update public.halo_cli_pairs set next_poll_at=clock_timestamp()+interval '5 seconds' where device_hash=pair.device_hash;
            return '{"status":"pending"}';
        end if;
        update public.halo_cli_pairs set state='authorized', token_hash=data->>'token_hash',
            expires_at=clock_timestamp()+interval '2 minutes' where device_hash=pair.device_hash;
        return '{"status":"authorized"}';
    end if;

    if op='consume' then
        if coalesce(data->>'token_hash','') !~ '^[0-9a-f]{64}$' then return unavailable; end if;
        select * into pair from public.halo_cli_pairs where token_hash=data->>'token_hash' for update;
        if not found or pair.state <> 'authorized' or pair.expires_at <= clock_timestamp()
            or pair.provider is distinct from data->>'provider' or pair.model is distinct from data->>'model'
        then return unavailable; end if;
        select jsonb_build_object('user_id',c.user_id,'provider',c.provider,'nonce',c.nonce,
            'ciphertext',c.ciphertext,'auth_tag',c.auth_tag,'key_version',c.key_version)
            into connection from public.halo_provider_connections c join auth.users u on u.id=c.user_id
            where c.user_id=pair.user_id and c.provider=pair.provider and c.nonce=pair.connection_nonce
            and u.email_confirmed_at is not null and not coalesce(u.is_anonymous,false)
            and (u.banned_until is null or u.banned_until <= now()) for share of c,u;
        delete from public.halo_cli_pairs where device_hash=pair.device_hash;
        if connection is null then return unavailable; end if;
        return jsonb_build_object('status','ok','connection',connection);
    end if;
    return unavailable;
end;
$$;
revoke all on function public.halo_cli_pair(text,jsonb) from public, anon, authenticated;
grant execute on function public.halo_cli_pair(text,jsonb) to service_role;

commit;
