begin;

create table public.halo_provider_connections (
    user_id uuid not null references auth.users(id) on delete cascade,
    provider text not null check (provider in ('anthropic', 'gemini', 'groq', 'openai', 'openrouter')),
    nonce text not null check (length(nonce) <= 32),
    ciphertext text not null check (length(ciphertext) between 12 and 2732),
    auth_tag text not null check (length(auth_tag) <= 32),
    key_version integer not null check (key_version > 0),
    masked_hint text not null check (masked_hint ~ '^[a-f0-9]{4}$'),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    primary key (user_id, provider)
);

alter table public.halo_provider_connections enable row level security;
revoke all on public.halo_provider_connections from public, anon, authenticated;
grant select, insert, update, delete on public.halo_provider_connections to service_role;

commit;
