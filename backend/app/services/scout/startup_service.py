"""
Startup Service - Main service for startup discovery and management

Provides:
- Startup search with filters
- Startup CRUD operations
- Discovery pipeline management
- Fit score calculations
"""

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from typing import Dict, Any, List, Optional
from datetime import datetime
import uuid
import logging

from app.models import (
    Startup, Founder, StartupTag, StartupTagLink,
    DiscoverySource, DiscoveryRun, FitScoreHistory,
    UserPreference, ResumeProfile, Job
)
from .fit_scorer import FitScorer
from .traction_scorer import TractionScorer
from .tag_taxonomy import TagTaxonomy, seed_tags

logger = logging.getLogger(__name__)


class StartupSearchFilters:
    """Search filters for startup discovery"""
    
    def __init__(
        self,
        # Tag filters
        tags: List[str] = None,
        focus_areas: List[str] = None,
        industries: List[str] = None,
        business_models: List[str] = None,
        exclude_tags: List[str] = None,
        exclude_industries: List[str] = None,
        
        # Stage filters
        stages: List[str] = None,
        min_funding: int = None,
        max_funding: int = None,
        founded_after: int = None,
        founded_before: int = None,
        min_team_size: int = None,
        max_team_size: int = None,
        
        # Traction filters
        min_traction_score: int = None,
        min_fit_score: int = None,
        
        # Other filters
        yc_batches: List[str] = None,
        is_hiring: bool = None,
        remote_policy: str = None,
        
        # Sorting
        sort_by: str = "fit_score",
        sort_desc: bool = True,
        
        # Pagination
        limit: int = 20,
        offset: int = 0
    ):
        self.tags = tags
        self.focus_areas = focus_areas
        self.industries = industries
        self.business_models = business_models
        self.exclude_tags = exclude_tags
        self.exclude_industries = exclude_industries
        
        self.stages = stages or ["seed", "series_a", "series_b"]
        self.min_funding = min_funding
        self.max_funding = max_funding
        self.founded_after = founded_after
        self.founded_before = founded_before
        self.min_team_size = min_team_size
        self.max_team_size = max_team_size
        
        self.min_traction_score = min_traction_score
        self.min_fit_score = min_fit_score
        
        self.yc_batches = yc_batches
        self.is_hiring = is_hiring
        self.remote_policy = remote_policy
        
        self.sort_by = sort_by
        self.sort_desc = sort_desc
        self.limit = limit
        self.offset = offset


class StartupService:
    """Main service for startup discovery and management"""
    
    def __init__(self, db: Session):
        self.db = db
        self.fit_scorer = FitScorer()
        self.traction_scorer = TractionScorer()
        self.tag_taxonomy = TagTaxonomy(db)
    
    # =========================================================================
    # SEARCH & DISCOVERY
    # =========================================================================
    
    def search_startups(
        self,
        filters: StartupSearchFilters,
        user_id: uuid.UUID = None
    ) -> Dict[str, Any]:
        """
        Search startups with filters.
        
        Args:
            filters: Search filters
            user_id: Optional user ID for personalized scoring
            
        Returns:
            Dict with results, total count, and applied filters
        """
        query = self.db.query(Startup)
        
        # Apply tag filters (any match within arrays)
        if filters.tags:
            query = query.filter(
                Startup.tags_array.overlap(filters.tags)
            )
        
        if filters.focus_areas:
            query = query.filter(
                Startup.focus_areas.overlap(filters.focus_areas)
            )
        
        if filters.industries:
            query = query.filter(
                Startup.industries.overlap(filters.industries)
            )
        
        if filters.business_models:
            query = query.filter(
                Startup.business_models.overlap(filters.business_models)
            )
        
        # Apply exclusion filters
        if filters.exclude_tags:
            for tag in filters.exclude_tags:
                query = query.filter(
                    ~Startup.tags_array.contains([tag])
                )
        
        if filters.exclude_industries:
            for industry in filters.exclude_industries:
                query = query.filter(
                    ~Startup.industries.contains([industry])
                )
        
        # Stage filter
        if filters.stages:
            query = query.filter(Startup.stage.in_(filters.stages))
        
        # Funding filters
        if filters.min_funding is not None:
            query = query.filter(Startup.funding_total >= filters.min_funding)
        
        if filters.max_funding is not None:
            query = query.filter(Startup.funding_total <= filters.max_funding)
        
        # Founded year filters
        if filters.founded_after is not None:
            query = query.filter(Startup.founded_year >= filters.founded_after)
        
        if filters.founded_before is not None:
            query = query.filter(Startup.founded_year <= filters.founded_before)
        
        # Team size filters
        if filters.min_team_size is not None:
            query = query.filter(Startup.team_size >= filters.min_team_size)
        
        if filters.max_team_size is not None:
            query = query.filter(Startup.team_size <= filters.max_team_size)
        
        # Traction score filter
        if filters.min_traction_score is not None:
            query = query.filter(Startup.traction_score >= filters.min_traction_score)
        
        # Fit score filter
        if filters.min_fit_score is not None:
            query = query.filter(Startup.fit_score >= filters.min_fit_score)
        
        # YC batch filter
        if filters.yc_batches:
            query = query.filter(Startup.yc_batch.in_(filters.yc_batches))
        
        # Hiring filter
        if filters.is_hiring is not None:
            query = query.filter(Startup.is_actively_hiring == filters.is_hiring)
        
        # Remote policy filter
        if filters.remote_policy:
            query = query.filter(Startup.remote_policy == filters.remote_policy)
        
        # Get total count before pagination
        total_count = query.count()
        
        # Apply sorting
        sort_column = getattr(Startup, filters.sort_by, Startup.fit_score)
        if filters.sort_desc:
            query = query.order_by(desc(sort_column))
        else:
            query = query.order_by(sort_column)
        
        # Apply pagination
        query = query.offset(filters.offset).limit(filters.limit)
        
        # Execute query
        startups = query.all()
        
        # Format results
        results = []
        for startup in startups:
            founders = self.db.query(Founder).filter(
                Founder.startup_id == startup.startup_id
            ).all()
            
            results.append(self._format_startup_result(startup, founders))
        
        return {
            "results": results,
            "total": total_count,
            "page": filters.offset // filters.limit + 1,
            "total_pages": (total_count + filters.limit - 1) // filters.limit,
            "filters_applied": self._summarize_filters(filters)
        }
    
    def get_recommended_startups(
        self,
        user_id: uuid.UUID,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Get personalized startup recommendations for a user.
        
        Args:
            user_id: User ID
            limit: Max results to return
            
        Returns:
            List of recommended startups with fit scores
        """
        # Get user preferences
        prefs = self.db.query(UserPreference).filter(
            UserPreference.user_id == user_id
        ).first()
        
        if not prefs:
            # Return top startups by traction if no preferences
            return self.search_startups(
                StartupSearchFilters(sort_by="traction_score", limit=limit)
            )["results"]
        
        # Build filters from preferences
        filters = StartupSearchFilters(
            tags=prefs.interested_tags.get("must_have", []) if prefs.interested_tags else [],
            focus_areas=prefs.interested_focus_areas or [],
            industries=prefs.interested_industries or [],
            exclude_tags=prefs.excluded_tags or [],
            exclude_industries=prefs.excluded_industries or [],
            stages=prefs.preferred_stages or ["seed", "series_a", "series_b"],
            min_funding=prefs.preferred_min_funding,
            max_funding=prefs.preferred_max_funding,
            min_team_size=prefs.preferred_min_team_size,
            max_team_size=prefs.preferred_max_team_size,
            min_traction_score=prefs.preferred_min_traction_score,
            sort_by="fit_score",
            limit=limit
        )
        
        return self.search_startups(filters, user_id)["results"]
    
    def search_by_tags(
        self,
        tags: List[str],
        match_all: bool = False,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Quick search by tags only.
        
        Args:
            tags: List of tags to search
            match_all: If True, startup must have all tags
            limit: Max results
            
        Returns:
            List of matching startups
        """
        query = self.db.query(Startup)
        
        if match_all:
            query = query.filter(Startup.tags_array.contains(tags))
        else:
            query = query.filter(Startup.tags_array.overlap(tags))
        
        query = query.order_by(desc(Startup.fit_score)).limit(limit)
        
        startups = query.all()
        return [self._format_startup_result(s) for s in startups]
    
    # =========================================================================
    # CRUD OPERATIONS
    # =========================================================================
    
    def create_startup(self, data: Dict[str, Any]) -> Startup:
        """Create a new startup"""
        # Extract founders data
        founders_data = data.pop("founders", [])
        
        # Create startup
        startup = Startup(**data)
        self.db.add(startup)
        self.db.flush()
        
        # Create founders
        for founder_data in founders_data:
            founder = Founder(
                startup_id=startup.startup_id,
                **founder_data
            )
            self.db.add(founder)
        
        self.db.commit()
        self.db.refresh(startup)
        
        return startup
    
    def get_startup(self, startup_id: uuid.UUID) -> Optional[Startup]:
        """Get startup by ID"""
        return self.db.query(Startup).filter(
            Startup.startup_id == startup_id
        ).first()
    
    def get_startup_by_external_id(
        self,
        source: str,
        external_id: str
    ) -> Optional[Startup]:
        """Get startup by external ID (for deduplication)"""
        return self.db.query(Startup).filter(
            and_(
                Startup.source == source,
                Startup.external_id == external_id
            )
        ).first()
    
    def update_startup(
        self,
        startup_id: uuid.UUID,
        updates: Dict[str, Any]
    ) -> Optional[Startup]:
        """Update a startup"""
        startup = self.get_startup(startup_id)
        if not startup:
            return None
        
        for key, value in updates.items():
            if hasattr(startup, key):
                setattr(startup, key, value)
        
        startup.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(startup)
        
        return startup
    
    def upsert_startup(self, data: Dict[str, Any]) -> Startup:
        """Create or update startup (for scraper ingestion)"""
        source = data.get("source")
        external_id = data.get("external_id")
        
        if source and external_id:
            existing = self.get_startup_by_external_id(source, external_id)
            if existing:
                # Update existing
                founders_data = data.pop("founders", [])
                for key, value in data.items():
                    if hasattr(existing, key):
                        setattr(existing, key, value)
                existing.updated_at = datetime.utcnow()
                
                # Update founders
                self._update_founders(existing.startup_id, founders_data)
                
                self.db.commit()
                self.db.refresh(existing)
                return existing
        
        # Create new
        return self.create_startup(data)
    
    def _update_founders(
        self,
        startup_id: uuid.UUID,
        founders_data: List[Dict]
    ):
        """Update founders for a startup"""
        # Get existing founders
        existing = {
            f.name: f for f in self.db.query(Founder).filter(
                Founder.startup_id == startup_id
            ).all()
        }
        
        for data in founders_data:
            name = data.get("name")
            if name in existing:
                # Update existing founder
                founder = existing[name]
                for key, value in data.items():
                    if hasattr(founder, key):
                        setattr(founder, key, value)
            else:
                # Create new founder
                founder = Founder(startup_id=startup_id, **data)
                self.db.add(founder)
    
    # =========================================================================
    # FIT SCORING
    # =========================================================================
    
    def calculate_fit_scores(
        self,
        user_id: uuid.UUID,
        startup_ids: List[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Calculate fit scores for startups based on user profile.
        
        Args:
            user_id: User ID
            startup_ids: Optional list of specific startups to score
            
        Returns:
            Dict with scoring results
        """
        # Get user profile and preferences
        prefs = self.db.query(UserPreference).filter(
            UserPreference.user_id == user_id
        ).first()
        
        # Get user's resume profile
        profile = self.db.query(ResumeProfile).filter(
            ResumeProfile.owner_id == user_id,
            ResumeProfile.is_active == True
        ).first()
        
        if not profile:
            return {"error": "No resume profile found", "scored": 0}
        
        user_profile = profile.content or {}
        user_preferences = {
            "interested_tags": prefs.interested_tags if prefs else {},
            "interested_focus_areas": prefs.interested_focus_areas if prefs else [],
            "interested_industries": prefs.interested_industries if prefs else [],
            "expertise_tags": prefs.expertise_tags if prefs else [],
            "target_roles": prefs.target_roles if prefs else [],
        }
        
        # Get startups to score
        query = self.db.query(Startup)
        if startup_ids:
            query = query.filter(Startup.startup_id.in_(startup_ids))
        
        startups = query.all()
        scored_count = 0
        
        for startup in startups:
            # Get founders
            founders = self.db.query(Founder).filter(
                Founder.startup_id == startup.startup_id
            ).all()
            
            # Get open jobs
            jobs = self.db.query(Job).filter(
                Job.startup_id == startup.startup_id
            ).all()
            
            # Calculate fit score
            result = self.fit_scorer.calculate_fit_score(
                user_profile=user_profile,
                user_preferences=user_preferences,
                startup=self._startup_to_dict(startup),
                founders=[self._founder_to_dict(f) for f in founders],
                open_jobs=[{"title": j.title} for j in jobs]
            )
            
            # Update startup
            startup.fit_score = result["total_score"]
            startup.fit_breakdown = result["breakdown"]
            startup.fit_reasoning = result["reasoning"]
            
            # Record history
            history = FitScoreHistory(
                startup_id=startup.startup_id,
                score=result["total_score"],
                breakdown=result["breakdown"],
                reasoning=result["reasoning"],
                profile_id=profile.profile_id,
                profile_snapshot={"skills": user_profile.get("skills", [])}
            )
            self.db.add(history)
            
            scored_count += 1
        
        self.db.commit()
        
        return {
            "scored": scored_count,
            "user_id": str(user_id)
        }
    
    def calculate_traction_scores(
        self,
        startup_ids: List[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Calculate traction scores for startups.
        
        Args:
            startup_ids: Optional list of specific startups to score
            
        Returns:
            Dict with scoring results
        """
        query = self.db.query(Startup)
        if startup_ids:
            query = query.filter(Startup.startup_id.in_(startup_ids))
        
        startups = query.all()
        scored_count = 0
        
        for startup in startups:
            # Build signals dict
            signals = {
                "has_follow_on_funding": startup.funding_total and startup.funding_total > 0,
                "total_funding": startup.funding_total or 0,
                "hiring_roles_count": startup.hiring_roles_count or 0,
                "twitter_followers": 0,  # Would need enrichment
                "github_stars": 0,  # Would need enrichment
                "team_growth_percent": 0,  # Would need enrichment
            }
            
            # Add traction signals if available
            if startup.traction_signals:
                signals.update(startup.traction_signals)
            
            result = self.traction_scorer.calculate_traction_score(signals)
            
            startup.traction_score = result["score"]
            startup.traction_signals = {
                "breakdown": result["breakdown"],
                "signals_found": result["signals_found"]
            }
            startup.meets_traction_criteria = result["passes_threshold"]
            
            scored_count += 1
        
        self.db.commit()
        
        return {"scored": scored_count}
    
    # =========================================================================
    # DISCOVERY PIPELINE
    # =========================================================================
    
    def run_discovery(
        self,
        source_name: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Run discovery from a specific source.
        
        Args:
            source_name: Name of the source (e.g., "yc_directory")
            **kwargs: Source-specific parameters
            
        Returns:
            Dict with discovery results
        """
        # Get or create source
        source = self.db.query(DiscoverySource).filter(
            DiscoverySource.name == source_name
        ).first()
        
        if not source:
            source = DiscoverySource(
                name=source_name,
                source_type="directory",
                is_active=True
            )
            self.db.add(source)
            self.db.flush()
        
        # Create run record
        run = DiscoveryRun(
            source_id=source.source_id,
            status="running"
        )
        self.db.add(run)
        self.db.commit()
        
        try:
            # Import and run scraper based on source
            if source_name == "yc_directory":
                from .yc_scraper import fetch_yc_companies_sync
                
                companies = fetch_yc_companies_sync(
                    batches=kwargs.get("batches"),
                    is_hiring=kwargs.get("is_hiring")
                )
                
                new_count = 0
                updated_count = 0
                
                for company_data in companies:
                    existing = self.get_startup_by_external_id(
                        "yc_directory",
                        company_data["external_id"]
                    )
                    
                    if existing:
                        self.upsert_startup(company_data)
                        updated_count += 1
                    else:
                        self.create_startup(company_data)
                        new_count += 1
                
                run.startups_found = len(companies)
                run.startups_new = new_count
                run.startups_updated = updated_count
                run.founders_found = sum(
                    len(c.get("founders", [])) for c in companies
                )
                run.status = "completed"
                run.completed_at = datetime.utcnow()
            
            else:
                run.status = "failed"
                run.error_message = f"Unknown source: {source_name}"
            
        except Exception as e:
            logger.error(f"Discovery failed: {e}")
            run.status = "failed"
            run.error_message = str(e)
        
        source.last_sync_at = datetime.utcnow()
        self.db.commit()
        
        return {
            "run_id": str(run.run_id),
            "status": run.status,
            "startups_found": run.startups_found,
            "startups_new": run.startups_new,
            "startups_updated": run.startups_updated,
            "founders_found": run.founders_found,
            "error": run.error_message
        }
    
    def seed_tag_taxonomy(self) -> Dict[str, int]:
        """Seed the tag taxonomy into the database"""
        return seed_tags(self.db)
    
    # =========================================================================
    # HELPER METHODS
    # =========================================================================
    
    def _format_startup_result(
        self,
        startup: Startup,
        founders: List[Founder] = None
    ) -> Dict[str, Any]:
        """Format startup for API response"""
        return {
            "startup_id": str(startup.startup_id),
            "name": startup.name,
            "one_liner": startup.one_liner,
            "description": startup.description,
            "website": startup.website,
            "stage": startup.stage,
            "founded_year": startup.founded_year,
            "funding_total": startup.funding_total,
            "yc_batch": startup.yc_batch,
            "team_size": startup.team_size,
            "team_size_range": startup.team_size_range,
            "is_actively_hiring": startup.is_actively_hiring,
            "remote_policy": startup.remote_policy,
            "hq_location": startup.hq_location,
            "tags": startup.tags_array or [],
            "focus_areas": startup.focus_areas or [],
            "industries": startup.industries or [],
            "tech_stack": startup.tech_stack or [],
            "fit_score": startup.fit_score,
            "fit_breakdown": startup.fit_breakdown,
            "fit_reasoning": startup.fit_reasoning,
            "traction_score": startup.traction_score,
            "founders": [
                {
                    "name": f.name,
                    "role": f.role,
                    "linkedin_url": f.linkedin_url,
                    "background_overlap_score": f.background_overlap_score
                }
                for f in (founders or [])
            ],
            "links": {
                "linkedin": startup.linkedin_url,
                "twitter": startup.twitter_url,
                "careers": startup.careers_page,
            },
            "source": startup.source,
            "last_updated": startup.updated_at.isoformat() if startup.updated_at else None
        }
    
    def _startup_to_dict(self, startup: Startup) -> Dict[str, Any]:
        """Convert Startup model to dict for scoring"""
        return {
            "name": startup.name,
            "stage": startup.stage,
            "team_size": startup.team_size,
            "tags_array": startup.tags_array or [],
            "focus_areas": startup.focus_areas or [],
            "industries": startup.industries or [],
            "tech_stack": startup.tech_stack or [],
        }
    
    def _founder_to_dict(self, founder: Founder) -> Dict[str, Any]:
        """Convert Founder model to dict for scoring"""
        return {
            "name": founder.name,
            "role": founder.role,
            "previous_companies": founder.previous_companies or [],
            "education": founder.education or [],
            "skills": founder.skills or [],
        }
    
    def _summarize_filters(self, filters: StartupSearchFilters) -> Dict[str, Any]:
        """Summarize applied filters for response"""
        return {
            "tags": filters.tags,
            "focus_areas": filters.focus_areas,
            "industries": filters.industries,
            "stages": filters.stages,
            "funding_range": f"${filters.min_funding or 0:,} - ${filters.max_funding or 'unlimited'}",
            "team_size_range": f"{filters.min_team_size or 0} - {filters.max_team_size or 'unlimited'}",
            "min_traction_score": filters.min_traction_score,
            "is_hiring": filters.is_hiring,
            "sort_by": filters.sort_by,
        }
