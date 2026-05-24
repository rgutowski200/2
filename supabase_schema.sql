create table if not exists public.scenarios (
    id uuid default gen_random_uuid() primary key,
    created_at timestamp with time zone default timezone('utc'::text, now()) not null,
    user_email text,
    user_id text,
    scenario_name text,
    name text,
    data jsonb,
    payload jsonb
);

alter table public.scenarios disable row level security;
