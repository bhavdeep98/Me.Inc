-- Core Tables for Job Agent System (Verification)
-- See job-agent-system-design.md for full documentation

-- =============================================================================
-- STARTUP DISCOVERY TABLES
-- =============================================================================

-- Canonical tag definitions for consistent filtering
CREATE TABLE startup_tags (
    tag_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tag_name VARCHAR(100) NOT NULL UNIQUE,
    tag_category VARCHAR(50) NOT NULL,  -- technology, focus_area, industry, business_model
    description TEXT,
    parent_tag_id UUID REFERENCES startup_tags(tag_id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_startup_tags_category ON startup_tags(tag_category);
CREATE INDEX idx_startup_tags_name ON startup_tags(tag_name);

-- Startups table (Company-centric discovery)
CREATE TABLE startups (
    startup_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    
    -- Basic Info
    website TEXT,
    description TEXT,
    one_liner TEXT,
    
    -- Stage & Age
    stage VARCHAR(50),                 -- pre_seed, seed, series_a, series_b, series_c, growth
    founded_year INTEGER,
    founded_date DATE,
    
    -- Funding
    funding_total BIGINT,              -- Total raised in USD
    last_funding_amount BIGINT,
    last_funding_date DATE,
    last_funding_round VARCHAR(50),
    investors JSONB,                   -- ["a16z", "Sequoia", "YC"]
    
    -- YC Specific
    yc_batch VARCHAR(20),              -- "W24", "S23"
    yc_status VARCHAR(50),             -- active, acquired, dead
    
    -- Team
    team_size INTEGER,
    team_size_range VARCHAR(50),       -- "11-50", "51-100"
    hiring_roles_count INTEGER,
    
    -- Traction Signals
    traction_score INTEGER CHECK (traction_score >= 0 AND traction_score <= 100),
    traction_signals JSONB,
    
    -- Tags (denormalized for fast filtering)
    tags_array TEXT[],
    focus_areas TEXT[],
    industries TEXT[],
    tech_tags TEXT[],
    business_models TEXT[],
    
    -- Industry & Tech
    industry VARCHAR(100),
    tech_stack JSONB,
    
    -- Location & Remote
    hq_location VARCHAR(255),
    remote_policy VARCHAR(50),
    locations JSONB,
    
    -- Links
    careers_page TEXT,
    linkedin_url TEXT,
    twitter_url TEXT,
    crunchbase_url TEXT,
    greenhouse_url TEXT,
    lever_url TEXT,
    
    -- Fit Scoring
    fit_score INTEGER CHECK (fit_score >= 0 AND fit_score <= 100),
    fit_breakdown JSONB,
    fit_reasoning TEXT,
    
    -- Filter criteria (precomputed)
    meets_stage_criteria BOOLEAN DEFAULT false,
    meets_funding_criteria BOOLEAN DEFAULT false,
    meets_traction_criteria BOOLEAN DEFAULT false,
    is_actively_hiring BOOLEAN DEFAULT true,
    
    -- Discovery Metadata
    source VARCHAR(100),
    external_id VARCHAR(255),
    last_enriched_at TIMESTAMP,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_startups_fit_score ON startups(fit_score DESC);
CREATE INDEX idx_startups_traction ON startups(traction_score DESC);
CREATE INDEX idx_startups_stage ON startups(stage);
CREATE INDEX idx_startups_funding ON startups(funding_total);
CREATE INDEX idx_startups_founded ON startups(founded_year);
CREATE INDEX idx_startups_yc_batch ON startups(yc_batch);
CREATE INDEX idx_startups_tags ON startups USING GIN(tags_array);
CREATE INDEX idx_startups_focus ON startups USING GIN(focus_areas);
CREATE INDEX idx_startups_industries ON startups USING GIN(industries);
CREATE INDEX idx_startups_source ON startups(source, external_id);

-- Founders table
CREATE TABLE founders (
    founder_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    startup_id UUID REFERENCES startups(startup_id) ON DELETE CASCADE,
    
    -- Basic Info
    name VARCHAR(255) NOT NULL,
    role VARCHAR(100),                 -- CEO, CTO, Co-founder
    
    -- Profile Links
    linkedin_url TEXT,
    twitter_url TEXT,
    bio TEXT,
    
    -- Professional History
    previous_companies JSONB,          -- [{"company": "Google", "role": "Staff Eng", "years": 3}]
    education JSONB,                   -- [{"school": "Stanford", "degree": "CS"}]
    skills JSONB,
    
    -- Alignment Scoring
    background_overlap_score INTEGER CHECK (background_overlap_score >= 0 AND background_overlap_score <= 100),
    overlap_details JSONB,
    
    -- Metadata
    source VARCHAR(100),
    external_id VARCHAR(255),
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_founders_startup ON founders(startup_id);
CREATE INDEX idx_founders_overlap ON founders(background_overlap_score DESC);

-- Startup-Tag link table (many-to-many)
CREATE TABLE startup_tag_links (
    startup_id UUID REFERENCES startups(startup_id) ON DELETE CASCADE,
    tag_id UUID REFERENCES startup_tags(tag_id) ON DELETE CASCADE,
    confidence DECIMAL(3,2) DEFAULT 1.0,
    source VARCHAR(50),                -- manual, scraped, inferred
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (startup_id, tag_id)
);

CREATE INDEX idx_startup_tag_links_startup ON startup_tag_links(startup_id);
CREATE INDEX idx_startup_tag_links_tag ON startup_tag_links(tag_id);

-- Discovery sources
CREATE TABLE discovery_sources (
    source_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL UNIQUE,
    source_type VARCHAR(50),           -- directory, job_board, api
    base_url TEXT,
    config JSONB,
    last_sync_at TIMESTAMP,
    sync_frequency_hours INTEGER DEFAULT 24,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Discovery runs tracking
CREATE TABLE discovery_runs (
    run_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id UUID REFERENCES discovery_sources(source_id),
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    status VARCHAR(50),                -- running, completed, failed
    
    -- Stats
    startups_found INTEGER DEFAULT 0,
    startups_new INTEGER DEFAULT 0,
    startups_updated INTEGER DEFAULT 0,
    founders_found INTEGER DEFAULT 0,
    jobs_found INTEGER DEFAULT 0,
    
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_discovery_runs_source ON discovery_runs(source_id);
CREATE INDEX idx_discovery_runs_status ON discovery_runs(status);

-- Fit score history
CREATE TABLE fit_score_history (
    history_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    startup_id UUID REFERENCES startups(startup_id),
    job_id UUID REFERENCES jobs(job_id),
    
    score INTEGER NOT NULL,
    breakdown JSONB NOT NULL,
    reasoning TEXT,
    
    profile_id UUID REFERENCES resume_profiles(profile_id),
    profile_snapshot JSONB,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_fit_history_startup ON fit_score_history(startup_id);

-- =============================================================================
-- JOBS TABLE (Updated with startup link)
-- =============================================================================

CREATE TABLE jobs (
    job_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(255) NOT NULL,
    company VARCHAR(255) NOT NULL,
    url TEXT,
    discovered_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fit_score INTEGER CHECK (fit_score >= 0 AND fit_score <= 100),
    fit_breakdown JSONB,
    status VARCHAR(50) CHECK (status IN ('discovered', 'analyzed', 'applied', 'responded', 'rejected', 'passed')),
    required_skills JSONB,
    nice_to_have_skills JSONB,
    salary_range JSONB,
    location VARCHAR(255),
    remote_policy VARCHAR(50),
    application_deadline DATE,
    raw_description TEXT,
    company_size VARCHAR(50),
    industry VARCHAR(100),
    
    -- Link to startup
    startup_id UUID REFERENCES startups(startup_id),
    source VARCHAR(100),
    external_id VARCHAR(255),
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_jobs_startup ON jobs(startup_id);
CREATE INDEX idx_jobs_fit_score ON jobs(fit_score DESC);
CREATE INDEX idx_jobs_status ON jobs(status);

CREATE TABLE network (
    person_id UUID PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    current_title VARCHAR(255),
    current_company VARCHAR(255),
    relationship_strength INTEGER CHECK (relationship_strength >= 0 AND relationship_strength <= 100),
    last_contact_date DATE,
    contact_history JSONB,
    can_introduce_to JSONB,
    works_at_companies JSONB,
    source VARCHAR(100),
    linkedin_url TEXT,
    email VARCHAR(255),
    phone VARCHAR(50),
    notes TEXT,
    tags JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE resume_profiles (
    profile_id UUID PRIMARY KEY,
    profile_name VARCHAR(255),
    content JSONB DEFAULT '{}',
    owner_id UUID,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE resume_versions (
    version_id UUID PRIMARY KEY,
    profile_id UUID NOT NULL REFERENCES resume_profiles(profile_id),
    version_name VARCHAR(255) NOT NULL,
    version_number INTEGER DEFAULT 1,
    description TEXT,
    targeted_role_type VARCHAR(100),
    targeted_company VARCHAR(255),
    targeted_job_id UUID REFERENCES jobs(job_id),
    content JSONB NOT NULL,
    key_skills_emphasized JSONB,
    sections_modified JSONB,
    bullets_selected JSONB,
    rendered_formats JSONB,
    performance_metrics JSONB DEFAULT '{"views": 0, "applications": 0, "interviews": 0, "offers": 0}',
    is_active BOOLEAN DEFAULT true,
    is_master BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index for faster version lookups by profile
CREATE INDEX idx_resume_versions_profile_id ON resume_versions(profile_id);
CREATE INDEX idx_resume_versions_is_master ON resume_versions(profile_id, is_master) WHERE is_master = true;

CREATE TABLE decisions (
    decision_id UUID PRIMARY KEY,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    agent VARCHAR(50) NOT NULL,
    action_taken VARCHAR(255) NOT NULL,
    reasoning TEXT NOT NULL,
    confidence_score DECIMAL(3,2) CHECK (confidence_score >= 0 AND confidence_score <= 1),
    context JSONB NOT NULL,
    alternatives_considered JSONB,
    outcome VARCHAR(50),
    outcome_details JSONB,
    user_override BOOLEAN DEFAULT false,
    user_feedback TEXT,
    related_job_id UUID REFERENCES jobs(job_id),
    related_person_id UUID REFERENCES network(person_id),
    related_resume_version_id UUID REFERENCES resume_versions(version_id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE workflow_executions (
    execution_id UUID PRIMARY KEY,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    strategy_selected VARCHAR(50) NOT NULL,
    user_goal TEXT,
    steps_completed JSONB,
    current_step VARCHAR(100),
    status VARCHAR(50),
    decisions_made JSONB,
    time_elapsed INTEGER,
    final_outcome VARCHAR(50),
    outcome_summary TEXT,
    jobs_discovered INTEGER DEFAULT 0,
    jobs_applied INTEGER DEFAULT 0,
    connections_made INTEGER DEFAULT 0,
    resumes_generated INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE user_preferences (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    target_roles JSONB,
    min_salary INTEGER,
    max_salary INTEGER,
    preferred_locations JSONB,
    remote_preference VARCHAR(50),
    core_skills JSONB,
    years_experience INTEGER,
    industries_of_interest JSONB,
    company_size_preference JSONB,
    deal_breakers JSONB,
    auto_apply_enabled BOOLEAN DEFAULT false,
    auto_network_enabled BOOLEAN DEFAULT false,
    confidence_threshold DECIMAL(3,2) DEFAULT 0.80,
    
    -- Tag-based preferences for startup discovery
    interested_tags JSONB DEFAULT '{"must_have": [], "nice_to_have": [], "excluded": []}',
    interested_focus_areas JSONB DEFAULT '[]',
    interested_industries JSONB DEFAULT '[]',
    excluded_tags JSONB DEFAULT '[]',
    excluded_industries JSONB DEFAULT '[]',
    expertise_tags JSONB DEFAULT '[]',
    
    -- Startup stage preferences
    preferred_stages JSONB DEFAULT '["seed", "series_a", "series_b"]',
    min_funding INTEGER DEFAULT 1000000,
    max_funding INTEGER DEFAULT 50000000,
    min_team_size INTEGER DEFAULT 10,
    max_team_size INTEGER DEFAULT 100,
    min_traction_score INTEGER DEFAULT 40,
    preferred_founded_after INTEGER DEFAULT 2021,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
