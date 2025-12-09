from sqlalchemy import Column, Integer, String, Boolean, DateTime, CheckConstraint, ForeignKey, JSON, Text, DECIMAL, Date, BigInteger, ARRAY
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
from app.database import Base


# =============================================================================
# STARTUP DISCOVERY MODELS
# =============================================================================

class StartupTag(Base):
    """Canonical tag definitions for consistent filtering"""
    __tablename__ = "startup_tags"

    tag_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tag_name = Column(String(100), nullable=False, unique=True)
    tag_category = Column(String(50), nullable=False)  # technology, focus_area, industry, business_model
    description = Column(Text)
    parent_tag_id = Column(UUID(as_uuid=True), ForeignKey('startup_tags.tag_id'), nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class Startup(Base):
    """Startup company for discovery and matching"""
    __tablename__ = "startups"

    startup_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    
    # Basic Info
    website = Column(Text)
    description = Column(Text)
    one_liner = Column(Text)
    
    # Stage & Age
    stage = Column(String(50))  # pre_seed, seed, series_a, series_b, series_c, growth
    founded_year = Column(Integer)
    founded_date = Column(Date)
    
    # Funding
    funding_total = Column(BigInteger)
    last_funding_amount = Column(BigInteger)
    last_funding_date = Column(Date)
    last_funding_round = Column(String(50))
    investors = Column(JSON)
    
    # YC Specific
    yc_batch = Column(String(20))
    yc_status = Column(String(50))
    
    # Team
    team_size = Column(Integer)
    team_size_range = Column(String(50))
    hiring_roles_count = Column(Integer)
    
    # Traction Signals
    traction_score = Column(Integer)
    traction_signals = Column(JSON)
    
    # Tags (denormalized for fast filtering)
    tags_array = Column(ARRAY(String))
    focus_areas = Column(ARRAY(String))
    industries = Column(ARRAY(String))
    tech_tags = Column(ARRAY(String))
    business_models = Column(ARRAY(String))
    
    # Industry & Tech
    industry = Column(String(100))
    tech_stack = Column(JSON)
    
    # Location & Remote
    hq_location = Column(String(255))
    remote_policy = Column(String(50))
    locations = Column(JSON)
    
    # Links
    careers_page = Column(Text)
    linkedin_url = Column(Text)
    twitter_url = Column(Text)
    crunchbase_url = Column(Text)
    greenhouse_url = Column(Text)
    lever_url = Column(Text)
    
    # Fit Scoring
    fit_score = Column(Integer)
    fit_breakdown = Column(JSON)
    fit_reasoning = Column(Text)
    
    # Filter criteria (precomputed)
    meets_stage_criteria = Column(Boolean, default=False)
    meets_funding_criteria = Column(Boolean, default=False)
    meets_traction_criteria = Column(Boolean, default=False)
    is_actively_hiring = Column(Boolean, default=True)
    
    # Discovery Metadata
    source = Column(String(100))
    external_id = Column(String(255))
    last_enriched_at = Column(DateTime)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    founders = relationship("Founder", back_populates="startup", cascade="all, delete-orphan")
    jobs = relationship("Job", back_populates="startup")

    __table_args__ = (
        CheckConstraint('fit_score >= 0 AND fit_score <= 100', name='check_startup_fit_score'),
        CheckConstraint('traction_score >= 0 AND traction_score <= 100', name='check_traction_score'),
    )


class Founder(Base):
    """Founder information for alignment scoring"""
    __tablename__ = "founders"

    founder_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    startup_id = Column(UUID(as_uuid=True), ForeignKey('startups.startup_id', ondelete='CASCADE'))
    
    # Basic Info
    name = Column(String(255), nullable=False)
    role = Column(String(100))
    
    # Profile Links
    linkedin_url = Column(Text)
    twitter_url = Column(Text)
    bio = Column(Text)
    
    # Professional History
    previous_companies = Column(JSON)  # [{"company": "Google", "role": "Staff Eng", "years": 3}]
    education = Column(JSON)           # [{"school": "Stanford", "degree": "CS"}]
    skills = Column(JSON)
    
    # Alignment Scoring
    background_overlap_score = Column(Integer)
    overlap_details = Column(JSON)
    
    # Metadata
    source = Column(String(100))
    external_id = Column(String(255))
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    startup = relationship("Startup", back_populates="founders")

    __table_args__ = (
        CheckConstraint('background_overlap_score >= 0 AND background_overlap_score <= 100', name='check_overlap_score'),
    )


class StartupTagLink(Base):
    """Many-to-many link between startups and tags"""
    __tablename__ = "startup_tag_links"

    startup_id = Column(UUID(as_uuid=True), ForeignKey('startups.startup_id', ondelete='CASCADE'), primary_key=True)
    tag_id = Column(UUID(as_uuid=True), ForeignKey('startup_tags.tag_id', ondelete='CASCADE'), primary_key=True)
    confidence = Column(DECIMAL(3, 2), default=1.0)
    source = Column(String(50))
    created_at = Column(DateTime, server_default=func.now())


class DiscoverySource(Base):
    """Configuration for discovery data sources"""
    __tablename__ = "discovery_sources"

    source_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False, unique=True)
    source_type = Column(String(50))
    base_url = Column(Text)
    config = Column(JSON)
    last_sync_at = Column(DateTime)
    sync_frequency_hours = Column(Integer, default=24)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())


class DiscoveryRun(Base):
    """Track scraping/discovery operations"""
    __tablename__ = "discovery_runs"

    run_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id = Column(UUID(as_uuid=True), ForeignKey('discovery_sources.source_id'))
    started_at = Column(DateTime, server_default=func.now())
    completed_at = Column(DateTime)
    status = Column(String(50))
    
    # Stats
    startups_found = Column(Integer, default=0)
    startups_new = Column(Integer, default=0)
    startups_updated = Column(Integer, default=0)
    founders_found = Column(Integer, default=0)
    jobs_found = Column(Integer, default=0)
    
    error_message = Column(Text)
    created_at = Column(DateTime, server_default=func.now())


class FitScoreHistory(Base):
    """Track fit score changes over time"""
    __tablename__ = "fit_score_history"

    history_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    startup_id = Column(UUID(as_uuid=True), ForeignKey('startups.startup_id'))
    job_id = Column(UUID(as_uuid=True), ForeignKey('jobs.job_id'))
    
    score = Column(Integer, nullable=False)
    breakdown = Column(JSON, nullable=False)
    reasoning = Column(Text)
    
    profile_id = Column(UUID(as_uuid=True), ForeignKey('resume_profiles.profile_id'))
    profile_snapshot = Column(JSON)
    
    created_at = Column(DateTime, server_default=func.now())

class Job(Base):
    __tablename__ = "jobs"

    job_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False)
    company = Column(String(255), nullable=False)
    url = Column(Text)
    discovered_date = Column(DateTime, server_default=func.now())
    
    # Scoring and Status
    fit_score = Column(Integer)
    fit_breakdown = Column(JSON)
    status = Column(String(50))
    
    # Requirements
    required_skills = Column(JSON)
    nice_to_have_skills = Column(JSON)
    
    # Details
    salary_range = Column(JSON)
    location = Column(String(255))
    remote_policy = Column(String(50))
    application_deadline = Column(Date)
    
    # Metadata
    raw_description = Column(Text)
    company_size = Column(String(50))
    industry = Column(String(100))
    
    # Link to startup
    startup_id = Column(UUID(as_uuid=True), ForeignKey('startups.startup_id'), nullable=True)
    source = Column(String(100))
    external_id = Column(String(255))
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    startup = relationship("Startup", back_populates="jobs")

    __table_args__ = (
        CheckConstraint('fit_score >= 0 AND fit_score <= 100', name='check_fit_score'),
        CheckConstraint("status IN ('discovered', 'analyzed', 'applied', 'responded', 'rejected', 'passed')", name='check_status'),
    )

class Network(Base):
    __tablename__ = "network"

    person_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    current_title = Column(String(255))
    current_company = Column(String(255))
    
    # Relationship Tracking
    relationship_strength = Column(Integer)
    last_contact_date = Column(Date)
    contact_history = Column(JSON)
    
    # Network Mapping
    can_introduce_to = Column(JSON)
    works_at_companies = Column(JSON)
    
    # Source and Profile
    source = Column(String(100))
    linkedin_url = Column(Text)
    email = Column(String(255))
    phone = Column(String(50))
    
    # Context
    notes = Column(Text)
    tags = Column(JSON)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint('relationship_strength >= 0 AND relationship_strength <= 100', name='check_rel_strength'),
    )

class ResumeProfile(Base):
    __tablename__ = "resume_profiles"

    profile_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_name = Column(String(255))
    
    # The Core NoSQL Document
    # Structure: { "basics": {}, "work_experience": [], "skills": [], "education": [] }
    content = Column(JSON, default={})
    
    # Metadata
    owner_id = Column(UUID(as_uuid=True)) # Link to User if needed later
    is_active = Column(Boolean, default=True)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class Decision(Base):
    __tablename__ = "decisions"

    decision_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime, server_default=func.now())
    
    # Agent Information
    agent = Column(String(50), nullable=False)
    action_taken = Column(String(255), nullable=False)
    reasoning = Column(Text, nullable=False)
    confidence_score = Column(DECIMAL(3, 2))
    
    # Context
    context = Column(JSON, nullable=False)
    alternatives_considered = Column(JSON)
    
    # Outcome Tracking
    outcome = Column(String(50))
    outcome_details = Column(JSON)
    user_override = Column(Boolean, default=False)
    user_feedback = Column(Text)
    
    # References
    related_job_id = Column(UUID(as_uuid=True), ForeignKey('jobs.job_id'), nullable=True)
    related_person_id = Column(UUID(as_uuid=True), ForeignKey('network.person_id'), nullable=True)
    related_resume_profile_id = Column(UUID(as_uuid=True), ForeignKey('resume_profiles.profile_id'), nullable=True)
    related_resume_version_id = Column(UUID(as_uuid=True), ForeignKey('resume_versions.version_id'), nullable=True)
    
    created_at = Column(DateTime, server_default=func.now())

    __table_args__ = (
        CheckConstraint('confidence_score >= 0 AND confidence_score <= 1', name='check_confidence'),
    )

class WorkflowExecution(Base):
    __tablename__ = "workflow_executions"

    execution_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    started_at = Column(DateTime, server_default=func.now())
    completed_at = Column(DateTime)
    
    # Strategy
    strategy_selected = Column(String(50), nullable=False)
    user_goal = Column(Text)
    
    # Progress
    steps_completed = Column(JSON)
    current_step = Column(String(100))
    status = Column(String(50))
    
    # Results
    decisions_made = Column(JSON)
    time_elapsed = Column(Integer)
    final_outcome = Column(String(50))
    outcome_summary = Column(Text)
    
    # Metrics
    jobs_discovered = Column(Integer, default=0)
    jobs_applied = Column(Integer, default=0)
    connections_made = Column(Integer, default=0)
    resumes_generated = Column(Integer, default=0)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class ResumeVersion(Base):
    """
    Resume Version Management
    
    Each version represents a snapshot of a resume tailored for specific purposes:
    - Master version (base profile)
    - Job-tailored versions (customized for specific applications)
    - Role-type versions (e.g., "Backend Engineer", "Tech Lead")
    """
    __tablename__ = "resume_versions"

    version_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Link to master profile
    profile_id = Column(UUID(as_uuid=True), ForeignKey('resume_profiles.profile_id'), nullable=False)
    
    # Version metadata
    version_name = Column(String(255), nullable=False)
    version_number = Column(Integer, default=1)
    description = Column(Text)
    
    # Targeting info
    targeted_role_type = Column(String(100))  # e.g., "Backend Engineer", "Tech Lead"
    targeted_company = Column(String(255))     # Company this version was tailored for
    targeted_job_id = Column(UUID(as_uuid=True), ForeignKey('jobs.job_id'), nullable=True)
    
    # The actual resume content (snapshot)
    content = Column(JSON, nullable=False)
    
    # Key customizations made
    key_skills_emphasized = Column(JSON)      # Skills highlighted for this version
    sections_modified = Column(JSON)          # Which sections were customized
    bullets_selected = Column(JSON)           # IDs of accomplishments included
    
    # Rendered outputs
    rendered_formats = Column(JSON)           # {"pdf_url": "...", "latex_url": "..."}
    
    # Performance tracking
    performance_metrics = Column(JSON)        # {"views": 0, "applications": 0, "interviews": 0}
    
    # Status
    is_active = Column(Boolean, default=True)
    is_master = Column(Boolean, default=False)  # Is this the master/base version?
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class UserPreference(Base):
    __tablename__ = "user_preferences"

    user_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Job Search Criteria
    target_roles = Column(JSON)
    min_salary = Column(Integer)
    max_salary = Column(Integer)
    preferred_locations = Column(JSON)
    remote_preference = Column(String(50))
    
    # Skills and Experience
    core_skills = Column(JSON)
    years_experience = Column(Integer)
    industries_of_interest = Column(JSON)
    
    # Preferences
    company_size_preference = Column(JSON)
    deal_breakers = Column(JSON)
    
    # Automation Settings
    auto_apply_enabled = Column(Boolean, default=False)
    auto_network_enabled = Column(Boolean, default=False)
    confidence_threshold = Column(DECIMAL(3, 2), default=0.80)
    
    # Tag-based preferences for startup discovery
    interested_tags = Column(JSON, default={"must_have": [], "nice_to_have": [], "excluded": []})
    interested_focus_areas = Column(JSON, default=[])
    interested_industries = Column(JSON, default=[])
    excluded_tags = Column(JSON, default=[])
    excluded_industries = Column(JSON, default=[])
    expertise_tags = Column(JSON, default=[])
    
    # Startup stage preferences
    preferred_stages = Column(JSON, default=["seed", "series_a", "series_b"])
    preferred_min_funding = Column(Integer, default=1000000)
    preferred_max_funding = Column(Integer, default=50000000)
    preferred_min_team_size = Column(Integer, default=10)
    preferred_max_team_size = Column(Integer, default=100)
    preferred_min_traction_score = Column(Integer, default=40)
    preferred_founded_after = Column(Integer, default=2021)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
