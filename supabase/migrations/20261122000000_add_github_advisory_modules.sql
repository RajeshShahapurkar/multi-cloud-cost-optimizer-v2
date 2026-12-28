  -- Additive migration for Repository Cloud Advisor and Resource Architecture Optimizer
  -- Does not alter or drop any existing tables or rows.

  create table if not exists public.github_repositories (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    repo_url text not null,
    repo_owner text not null,
    repo_name text not null,
    description text,
    default_branch text not null default 'main',
    stars integer not null default 0,
    primary_language text,
    is_private boolean not null default false,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (id, user_id),
    unique (user_id, repo_owner, repo_name)
  );

  create table if not exists public.repository_analysis (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    repository_id uuid not null,
    architecture_type text not null,
    detected_technologies jsonb not null default '{}'::jsonb,
    inspected_files jsonb not null default '[]'::jsonb,
    status text not null default 'completed' check (status in ('pending', 'completed', 'failed')),
    error_message text,
    created_at timestamptz not null default now(),
    unique (id, user_id),
    foreign key (repository_id, user_id) references public.github_repositories(id, user_id) on delete cascade
  );

  create table if not exists public.deployment_recommendations (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    analysis_id uuid not null,
    recommended_provider text not null,
    recommended_services jsonb not null default '[]'::jsonb,
    estimated_monthly_cost_min numeric(20,2),
    estimated_monthly_cost_max numeric(20,2),
    currency char(3) not null default 'USD',
    deployment_complexity text not null check (deployment_complexity in ('low', 'medium', 'high')),
    scalability text not null check (scalability in ('low', 'medium', 'high')),
    reasons jsonb not null default '[]'::jsonb,
    alternatives jsonb not null default '[]'::jsonb,
    assumptions jsonb not null default '[]'::jsonb,
    created_at timestamptz not null default now(),
    unique (id, user_id),
    foreign key (analysis_id, user_id) references public.repository_analysis(id, user_id) on delete cascade
  );

  create table if not exists public.architecture_analysis (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    analysis_id uuid references public.repository_analysis(id) on delete set null,
    title text not null,
    architecture_mode text not null check (architecture_mode in ('single_cloud', 'multi_cloud')),
    target_provider text,
    workload_assumptions jsonb not null default '{}'::jsonb,
    components jsonb not null default '[]'::jsonb,
    total_estimated_monthly_cost numeric(20,2),
    currency char(3) not null default 'USD',
    created_at timestamptz not null default now(),
    unique (id, user_id)
  );

  create table if not exists public.resource_recommendations (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    architecture_analysis_id uuid not null,
    component_name text not null,
    component_type text not null,
    selected_provider text not null,
    selected_service text not null,
    estimated_monthly_cost numeric(20,2),
    currency char(3) not null default 'USD',
    suitability_score numeric(5,2),
    alternatives jsonb not null default '[]'::jsonb,
    reasoning text not null,
    created_at timestamptz not null default now(),
    unique (id, user_id),
    foreign key (architecture_analysis_id, user_id) references public.architecture_analysis(id, user_id) on delete cascade
  );

  -- Indexes for performance
  create index if not exists idx_github_repos_user on public.github_repositories(user_id, created_at desc);
  create index if not exists idx_repo_analysis_user on public.repository_analysis(user_id, repository_id);
  create index if not exists idx_deployment_recs_user on public.deployment_recommendations(user_id, analysis_id);
  create index if not exists idx_arch_analysis_user on public.architecture_analysis(user_id, created_at desc);
  create index if not exists idx_resource_recs_user on public.resource_recommendations(user_id, architecture_analysis_id);

  -- Enable RLS
  alter table public.github_repositories enable row level security;
  alter table public.repository_analysis enable row level security;
  alter table public.deployment_recommendations enable row level security;
  alter table public.architecture_analysis enable row level security;
  alter table public.resource_recommendations enable row level security;

  -- RLS Policies
  drop policy if exists "users manage their github repos" on public.github_repositories;
  create policy "users manage their github repos" on public.github_repositories
    for all to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

  drop policy if exists "users manage their repo analysis" on public.repository_analysis;
  create policy "users manage their repo analysis" on public.repository_analysis
    for all to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

  drop policy if exists "users manage their deployment recommendations" on public.deployment_recommendations;
  create policy "users manage their deployment recommendations" on public.deployment_recommendations
    for all to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

  drop policy if exists "users manage their architecture analysis" on public.architecture_analysis;
  create policy "users manage their architecture analysis" on public.architecture_analysis
    for all to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

  drop policy if exists "users manage their resource recommendations" on public.resource_recommendations;
  create policy "users manage their resource recommendations" on public.resource_recommendations
    for all to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

  -- Grants
  grant usage on schema public to authenticated;
  grant select, insert, update, delete on table
    public.github_repositories,
    public.repository_analysis,
    public.deployment_recommendations,
    public.architecture_analysis,
    public.resource_recommendations
  to authenticated;

