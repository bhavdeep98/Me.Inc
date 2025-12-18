from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List, Dict
import uuid

from app.database import engine, Base, get_db
from app.models import ResumeProfile, ResumeVersion
from dotenv import load_dotenv
import os

# Load environment variables from .env file
load_dotenv()

# Create tables if they don't exist (basic auto-migration for now)
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Me Inc. Job Agent", version="1.0.0")

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",  # New Port
        "http://127.0.0.1:3001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Response Models
class ResumeResponse(BaseModel):
    profile_id: str
    profile_name: Optional[str]
    content: dict
    
    class Config:
        from_attributes = True


class ResumeListItem(BaseModel):
    profile_id: str
    profile_name: Optional[str]
    created_at: Optional[str]


# Health & Root Endpoints
@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "me-inc-job-agent"}


@app.get("/")
def read_root():
    return {"message": "Welcome to Me Inc. Job Agent System"}


# Resume Endpoints
@app.post("/api/resume/upload", response_model=ResumeResponse)
async def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Upload a PDF resume, parse it with LLM, and store in database.
    Returns the structured resume data with performance metrics.
    """
    from app.services.metrics_service import MetricsService
    import time
    
    start_time = time.time()
    metrics_service = MetricsService(db)
    
    # Validate file type
    if not file.filename or not file.filename.lower().endswith('.pdf'):
        raise HTTPException(
            status_code=400, 
            detail="Only PDF files are supported"
        )
    
    # Read file contents
    try:
        pdf_bytes = await file.read()
        file_size = len(pdf_bytes)
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Could not read file: {str(e)}"
        )
    
    # Import parser here to avoid issues if dependencies aren't installed
    try:
        from app.services.pdf_parser import get_pdf_parser
        pdf_parser = get_pdf_parser()
    except ImportError as e:
        raise HTTPException(
            status_code=500,
            detail=f"PDF parser dependencies not installed: {str(e)}"
        )
    except ValueError as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)  # API key not set
        )
    
    # Parse PDF with LLM (with metrics)
    try:
        with metrics_service.time_operation(
            "pdf_parse", 
            file_size_bytes=file_size,
            context_data={"filename": file.filename}
        ):
            parsed_content = pdf_parser.parse_pdf(pdf_bytes)
    except ValueError as e:
        raise HTTPException(
            status_code=422,
            detail=f"Could not parse PDF: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error parsing resume: {str(e)}"
        )
    
    # Extract name for profile naming
    profile_name = parsed_content.get("basics", {}).get("name", "Unnamed Profile")
    
    # Save to database (with metrics)
    try:
        with metrics_service.time_operation(
            "resume_save",
            context_data={"profile_name": profile_name, "sections_count": len(parsed_content)}
        ):
            profile = ResumeProfile(
                profile_name=profile_name,
                content=parsed_content
            )
            db.add(profile)
            db.commit()
            db.refresh(profile)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error saving resume: {str(e)}"
        )
    
    # Record overall upload metrics
    total_duration = time.time() - start_time
    metrics_service.record_metric(
        operation="resume_upload",
        duration_seconds=total_duration,
        file_size_bytes=file_size,
        success=True,
        context_data={
            "filename": file.filename,
            "profile_name": profile_name,
            "sections_parsed": len(parsed_content),
            "work_experience_count": len(parsed_content.get("work_experience", [])),
            "total_bullets": sum(len(exp.get("accomplishments", [])) for exp in parsed_content.get("work_experience", []))
        }
    )
    
    return ResumeResponse(
        profile_id=str(profile.profile_id),
        profile_name=profile.profile_name,
        content=profile.content
    )


class ResumeUpdateRequest(BaseModel):
    content: dict

@app.patch("/api/resume/{profile_id}", response_model=ResumeResponse)
def update_resume(
    profile_id: str, 
    update: ResumeUpdateRequest, 
    db: Session = Depends(get_db)
):
    """
    Update specific sections of the resume content.
    Expects a dictionary of top-level keys to update (e.g. {"basics": {...}}).
    """
    try:
        profile_uuid = uuid.UUID(profile_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid profile ID format")
        
    from app.services.resume_service import ResumeService
    service = ResumeService(db)
    
    try:
        updated_profile = service.update_profile_content(
            profile_id=profile_uuid,
            updates=update.content
        )
        return ResumeResponse(
            profile_id=str(updated_profile.profile_id),
            profile_name=updated_profile.profile_name,
            content=updated_profile.content
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/resume/{profile_id}", response_model=ResumeResponse)
def get_resume(profile_id: str, db: Session = Depends(get_db)):
    """Retrieve a resume profile by ID."""
    try:
        profile_uuid = uuid.UUID(profile_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid profile ID format")
    
    profile = db.query(ResumeProfile).filter(
        ResumeProfile.profile_id == profile_uuid
    ).first()
    
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    
    return ResumeResponse(
        profile_id=str(profile.profile_id),
        profile_name=profile.profile_name,
        content=profile.content
    )


@app.get("/api/resumes", response_model=list[ResumeListItem])
def list_resumes(db: Session = Depends(get_db)):
    """List all resume profiles."""
    profiles = db.query(ResumeProfile).filter(
        ResumeProfile.is_active == True
    ).all()
    
    return [
        ResumeListItem(
            profile_id=str(p.profile_id),
            profile_name=p.profile_name,
            created_at=p.created_at.isoformat() if p.created_at else None
        )
        for p in profiles
    ]


@app.delete("/api/resume/{profile_id}")
def delete_resume(profile_id: str, db: Session = Depends(get_db)):
    """Soft delete a resume profile."""
    try:
        profile_uuid = uuid.UUID(profile_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid profile ID format")
    
    profile = db.query(ResumeProfile).filter(
        ResumeProfile.profile_id == profile_uuid
    ).first()
    
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    
    profile.is_active = False
    db.commit()
    
    return {"message": "Profile deleted", "profile_id": profile_id}


# Guide Agent Endpoints

class CritiqueRequest(BaseModel):
    bullet_text: str
    domain: str = "General"
    years_experience: int = 5

class CritiqueResponse(BaseModel):
    missing_components: list[str]
    critique: str
    question: str

class RefineRequest(BaseModel):
    original_text: str
    context_answer: str
    domain: str = "General"

class RefineResponse(BaseModel):
    refined_text: str
    reasoning: str

class TailorRequest(BaseModel):
    profile_id: str
    target_company: str
    founder_profile: Optional[str] = None

class TailorResponse(BaseModel):
    analysis: str
    skills_to_highlight: List[str]
    suggestions: List[str]
    draft_summary: Optional[str] = None
    draft_bullets: Optional[List[Dict]] = None

@app.post("/api/guide/critique", response_model=CritiqueResponse)
def critique_bullet(req: CritiqueRequest):
    """
    Agent B (DSPy): Analyze a single bullet point using STAR methodology.
    """
    try:
        from app.services.guide_service import get_guide_service
        guide_service = get_guide_service()
        
        result = guide_service.analyze_bullet(
            text=req.bullet_text,
            domain=req.domain,
            experience=req.years_experience
        )
        return result
    except ImportError:
        raise HTTPException(status_code=500, detail="dspy-ai not installed")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/guide/refine", response_model=RefineResponse)
def refine_bullet(req: RefineRequest):
    """
    Agent B (DSPy): Rewrite a bullet point based on user answers.
    """
    try:
        from app.services.guide_service import get_guide_service
        guide_service = get_guide_service()
        
        result = guide_service.refine_bullet(
            original=req.original_text,
            answer=req.context_answer,
            domain=req.domain
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/guide/tailor", response_model=TailorResponse)
def tailor_resume(req: TailorRequest, db: Session = Depends(get_db)):
    """
    Agent B (DSPy): Analyze fit between resume and company/founder.
    """
    try:
        # Fetch resume summary from DB
        try:
            profile_uuid = uuid.UUID(req.profile_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid profile ID")
            
        profile = db.query(ResumeProfile).filter(ResumeProfile.profile_id == profile_uuid).first()
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")
            
        # Construct summary from profile content
        basics = profile.content.get('basics', {})
        summary = f"{basics.get('name', '')} is a {basics.get('summary', '')}. "
        
        # Add quick skill summary
        skills = profile.content.get('skills', {})
        summary += f"Skills: {', '.join(skills.get('languages', []) + skills.get('frameworks', []))}."

        # Extract experience highlights (first 3 bullets from latest role)
        experience_text = ""
        work_exp = profile.content.get('work_experience', [])
        if work_exp:
            latest = work_exp[0]
            bullets = latest.get('accomplishments', [])[:3]
            experience_text = "\n".join([b.get('raw_text', '') for b in bullets])

        from app.services.guide_service import get_guide_service
        guide_service = get_guide_service()
        
        result = guide_service.analyze_fit(
            resume_summary=summary,
            experience_text=experience_text,
            company=req.target_company,
            founder=req.founder_profile or "Not specified"
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =============================================================================
# Resume Version Management Endpoints
# =============================================================================

class VersionCreateRequest(BaseModel):
    profile_id: str
    version_name: str
    description: Optional[str] = None
    targeted_role_type: Optional[str] = None
    targeted_company: Optional[str] = None
    targeted_job_id: Optional[str] = None
    content_overrides: Optional[dict] = None
    key_skills_emphasized: Optional[List[str]] = None


class VersionUpdateRequest(BaseModel):
    version_name: Optional[str] = None
    description: Optional[str] = None
    targeted_role_type: Optional[str] = None
    targeted_company: Optional[str] = None
    content: Optional[dict] = None
    key_skills_emphasized: Optional[List[str]] = None


class VersionResponse(BaseModel):
    version_id: str
    profile_id: str
    version_name: str
    version_number: int
    description: Optional[str]
    targeted_role_type: Optional[str]
    targeted_company: Optional[str]
    content: dict
    key_skills_emphasized: Optional[List[str]]
    sections_modified: Optional[List[str]]
    performance_metrics: Optional[dict]
    is_active: bool
    is_master: bool
    created_at: Optional[str]
    updated_at: Optional[str]

    class Config:
        from_attributes = True


class VersionListItem(BaseModel):
    version_id: str
    version_name: str
    version_number: int
    targeted_role_type: Optional[str]
    targeted_company: Optional[str]
    is_master: bool
    performance_metrics: Optional[dict]
    created_at: Optional[str]


class VersionCompareResponse(BaseModel):
    metadata: dict
    content: dict
    skills_emphasized: dict


@app.post("/api/versions", response_model=VersionResponse)
def create_version(req: VersionCreateRequest, db: Session = Depends(get_db)):
    """
    Create a new resume version from a profile.
    
    Use this to create:
    - Job-tailored versions (set targeted_company, targeted_job_id)
    - Role-specific versions (set targeted_role_type)
    - Experimental versions with content_overrides
    """
    from app.services.version_service import VersionService
    service = VersionService(db)
    
    try:
        profile_uuid = uuid.UUID(req.profile_id)
        job_uuid = uuid.UUID(req.targeted_job_id) if req.targeted_job_id else None
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")
    
    try:
        version = service.create_version(
            profile_id=profile_uuid,
            version_name=req.version_name,
            description=req.description,
            targeted_role_type=req.targeted_role_type,
            targeted_company=req.targeted_company,
            targeted_job_id=job_uuid,
            content_overrides=req.content_overrides,
            key_skills_emphasized=req.key_skills_emphasized
        )
        
        return VersionResponse(
            version_id=str(version.version_id),
            profile_id=str(version.profile_id),
            version_name=version.version_name,
            version_number=version.version_number,
            description=version.description,
            targeted_role_type=version.targeted_role_type,
            targeted_company=version.targeted_company,
            content=version.content,
            key_skills_emphasized=version.key_skills_emphasized,
            sections_modified=version.sections_modified,
            performance_metrics=version.performance_metrics,
            is_active=version.is_active,
            is_master=version.is_master,
            created_at=version.created_at.isoformat() if version.created_at else None,
            updated_at=version.updated_at.isoformat() if version.updated_at else None
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/versions/{version_id}", response_model=VersionResponse)
def get_version(version_id: str, db: Session = Depends(get_db)):
    """Get a specific resume version by ID."""
    from app.services.version_service import VersionService
    service = VersionService(db)
    
    try:
        version_uuid = uuid.UUID(version_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid version ID format")
    
    version = service.get_version(version_uuid)
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")
    
    return VersionResponse(
        version_id=str(version.version_id),
        profile_id=str(version.profile_id),
        version_name=version.version_name,
        version_number=version.version_number,
        description=version.description,
        targeted_role_type=version.targeted_role_type,
        targeted_company=version.targeted_company,
        content=version.content,
        key_skills_emphasized=version.key_skills_emphasized,
        sections_modified=version.sections_modified,
        performance_metrics=version.performance_metrics,
        is_active=version.is_active,
        is_master=version.is_master,
        created_at=version.created_at.isoformat() if version.created_at else None,
        updated_at=version.updated_at.isoformat() if version.updated_at else None
    )


@app.get("/api/resume/{profile_id}/versions", response_model=List[VersionListItem])
def list_versions(
    profile_id: str,
    include_inactive: bool = False,
    db: Session = Depends(get_db)
):
    """List all versions for a resume profile."""
    from app.services.version_service import VersionService
    service = VersionService(db)
    
    try:
        profile_uuid = uuid.UUID(profile_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid profile ID format")
    
    versions = service.list_versions(profile_uuid, include_inactive)
    
    return [
        VersionListItem(
            version_id=str(v.version_id),
            version_name=v.version_name,
            version_number=v.version_number,
            targeted_role_type=v.targeted_role_type,
            targeted_company=v.targeted_company,
            is_master=v.is_master,
            performance_metrics=v.performance_metrics,
            created_at=v.created_at.isoformat() if v.created_at else None
        )
        for v in versions
    ]


@app.patch("/api/versions/{version_id}", response_model=VersionResponse)
def update_version(
    version_id: str,
    req: VersionUpdateRequest,
    db: Session = Depends(get_db)
):
    """Update a resume version's metadata or content."""
    from app.services.version_service import VersionService
    service = VersionService(db)
    
    try:
        version_uuid = uuid.UUID(version_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid version ID format")
    
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    
    try:
        version = service.update_version(version_uuid, updates)
        
        return VersionResponse(
            version_id=str(version.version_id),
            profile_id=str(version.profile_id),
            version_name=version.version_name,
            version_number=version.version_number,
            description=version.description,
            targeted_role_type=version.targeted_role_type,
            targeted_company=version.targeted_company,
            content=version.content,
            key_skills_emphasized=version.key_skills_emphasized,
            sections_modified=version.sections_modified,
            performance_metrics=version.performance_metrics,
            is_active=version.is_active,
            is_master=version.is_master,
            created_at=version.created_at.isoformat() if version.created_at else None,
            updated_at=version.updated_at.isoformat() if version.updated_at else None
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.delete("/api/versions/{version_id}")
def delete_version(
    version_id: str,
    hard_delete: bool = False,
    db: Session = Depends(get_db)
):
    """Delete a resume version (soft delete by default)."""
    from app.services.version_service import VersionService
    service = VersionService(db)
    
    try:
        version_uuid = uuid.UUID(version_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid version ID format")
    
    try:
        service.delete_version(version_uuid, hard_delete)
        return {"message": "Version deleted", "version_id": version_id}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/versions/{version_id}/duplicate", response_model=VersionResponse)
def duplicate_version(
    version_id: str,
    new_name: str,
    new_description: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Create a copy of an existing version."""
    from app.services.version_service import VersionService
    service = VersionService(db)
    
    try:
        version_uuid = uuid.UUID(version_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid version ID format")
    
    try:
        version = service.duplicate_version(version_uuid, new_name, new_description)
        
        return VersionResponse(
            version_id=str(version.version_id),
            profile_id=str(version.profile_id),
            version_name=version.version_name,
            version_number=version.version_number,
            description=version.description,
            targeted_role_type=version.targeted_role_type,
            targeted_company=version.targeted_company,
            content=version.content,
            key_skills_emphasized=version.key_skills_emphasized,
            sections_modified=version.sections_modified,
            performance_metrics=version.performance_metrics,
            is_active=version.is_active,
            is_master=version.is_master,
            created_at=version.created_at.isoformat() if version.created_at else None,
            updated_at=version.updated_at.isoformat() if version.updated_at else None
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/api/resume/{profile_id}/master-version", response_model=VersionResponse)
def create_master_version(profile_id: str, db: Session = Depends(get_db)):
    """
    Create or update the master version for a profile.
    The master version is a snapshot of the current profile state.
    """
    from app.services.version_service import VersionService
    service = VersionService(db)
    
    try:
        profile_uuid = uuid.UUID(profile_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid profile ID format")
    
    try:
        version = service.create_master_version(profile_uuid)
        
        return VersionResponse(
            version_id=str(version.version_id),
            profile_id=str(version.profile_id),
            version_name=version.version_name,
            version_number=version.version_number,
            description=version.description,
            targeted_role_type=version.targeted_role_type,
            targeted_company=version.targeted_company,
            content=version.content,
            key_skills_emphasized=version.key_skills_emphasized,
            sections_modified=version.sections_modified,
            performance_metrics=version.performance_metrics,
            is_active=version.is_active,
            is_master=version.is_master,
            created_at=version.created_at.isoformat() if version.created_at else None,
            updated_at=version.updated_at.isoformat() if version.updated_at else None
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/api/versions/{version_id}/track/{metric}")
def track_version_metric(
    version_id: str,
    metric: str,
    increment: int = 1,
    db: Session = Depends(get_db)
):
    """
    Track performance metrics for a version.
    
    Metrics: views, applications, interviews, offers
    """
    from app.services.version_service import VersionService
    service = VersionService(db)
    
    if metric not in ["views", "applications", "interviews", "offers"]:
        raise HTTPException(status_code=400, detail="Invalid metric. Use: views, applications, interviews, offers")
    
    try:
        version_uuid = uuid.UUID(version_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid version ID format")
    
    try:
        version = service.track_performance(version_uuid, metric, increment)
        return {
            "version_id": version_id,
            "metric": metric,
            "new_value": version.performance_metrics.get(metric, 0)
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/api/versions/compare/{version_id_1}/{version_id_2}", response_model=VersionCompareResponse)
def compare_versions(
    version_id_1: str,
    version_id_2: str,
    db: Session = Depends(get_db)
):
    """Compare two resume versions and return differences."""
    from app.services.version_service import VersionService
    service = VersionService(db)
    
    try:
        uuid_1 = uuid.UUID(version_id_1)
        uuid_2 = uuid.UUID(version_id_2)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid version ID format")
    
    try:
        diff = service.compare_versions(uuid_1, uuid_2)
        return VersionCompareResponse(**diff)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/api/versions/{version_id}/restore", response_model=ResumeResponse)
def restore_from_version(version_id: str, db: Session = Depends(get_db)):
    """
    Restore a profile's content from a specific version.
    This overwrites the current profile content with the version's content.
    """
    from app.services.version_service import VersionService
    service = VersionService(db)
    
    try:
        version_uuid = uuid.UUID(version_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid version ID format")
    
    try:
        profile = service.restore_from_version(version_uuid)
        
        return ResumeResponse(
            profile_id=str(profile.profile_id),
            profile_name=profile.profile_name,
            content=profile.content
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# =============================================================================
# Startup Discovery Endpoints
# =============================================================================

class StartupSearchRequest(BaseModel):
    """Search filters for startup discovery"""
    tags: Optional[List[str]] = None
    focus_areas: Optional[List[str]] = None
    industries: Optional[List[str]] = None
    business_models: Optional[List[str]] = None
    exclude_tags: Optional[List[str]] = None
    exclude_industries: Optional[List[str]] = None
    
    stages: Optional[List[str]] = ["seed", "series_a", "series_b"]
    min_funding: Optional[int] = None
    max_funding: Optional[int] = None
    founded_after: Optional[int] = None
    founded_before: Optional[int] = None
    min_team_size: Optional[int] = None
    max_team_size: Optional[int] = None
    
    min_traction_score: Optional[int] = None
    min_fit_score: Optional[int] = None
    
    yc_batches: Optional[List[str]] = None
    is_hiring: Optional[bool] = None
    remote_policy: Optional[str] = None
    
    sort_by: str = "fit_score"
    sort_desc: bool = True
    limit: int = 20
    offset: int = 0


class StartupResponse(BaseModel):
    startup_id: str
    name: str
    one_liner: Optional[str]
    description: Optional[str]
    website: Optional[str]
    stage: Optional[str]
    founded_year: Optional[int]
    funding_total: Optional[int]
    yc_batch: Optional[str]
    team_size: Optional[int]
    team_size_range: Optional[str]
    is_actively_hiring: Optional[bool]
    remote_policy: Optional[str]
    hq_location: Optional[str]
    tags: List[str]
    focus_areas: List[str]
    industries: List[str]
    fit_score: Optional[int]
    fit_breakdown: Optional[dict]
    fit_reasoning: Optional[str]
    traction_score: Optional[int]
    founders: List[dict]
    links: dict
    source: Optional[str]
    last_updated: Optional[str]


class StartupSearchResponse(BaseModel):
    results: List[StartupResponse]
    total: int
    page: int
    total_pages: int
    filters_applied: dict


class TagResponse(BaseModel):
    tag_id: str
    tag_name: str
    tag_category: str
    description: Optional[str]


class DiscoveryRunRequest(BaseModel):
    source: str = "yc_directory"
    batches: Optional[List[str]] = None
    is_hiring: Optional[bool] = None


class DiscoveryRunResponse(BaseModel):
    run_id: str
    status: str
    startups_found: int
    startups_new: int
    startups_updated: int
    founders_found: int
    error: Optional[str]


class FitScoreRequest(BaseModel):
    user_id: str
    startup_ids: Optional[List[str]] = None


@app.post("/api/startups/search", response_model=StartupSearchResponse)
def search_startups(req: StartupSearchRequest, db: Session = Depends(get_db)):
    """
    Search startups with comprehensive filters.
    
    Filters by:
    - Tags, focus areas, industries, business models
    - Stage (seed, series_a, etc.)
    - Funding range
    - Team size
    - Traction score
    - YC batch
    - Remote policy
    """
    from app.services.scout.startup_service import StartupService, StartupSearchFilters
    service = StartupService(db)
    
    filters = StartupSearchFilters(
        tags=req.tags,
        focus_areas=req.focus_areas,
        industries=req.industries,
        business_models=req.business_models,
        exclude_tags=req.exclude_tags,
        exclude_industries=req.exclude_industries,
        stages=req.stages,
        min_funding=req.min_funding,
        max_funding=req.max_funding,
        founded_after=req.founded_after,
        founded_before=req.founded_before,
        min_team_size=req.min_team_size,
        max_team_size=req.max_team_size,
        min_traction_score=req.min_traction_score,
        min_fit_score=req.min_fit_score,
        yc_batches=req.yc_batches,
        is_hiring=req.is_hiring,
        remote_policy=req.remote_policy,
        sort_by=req.sort_by,
        sort_desc=req.sort_desc,
        limit=req.limit,
        offset=req.offset
    )
    
    result = service.search_startups(filters)
    return StartupSearchResponse(**result)


@app.get("/api/startups/{startup_id}", response_model=StartupResponse)
def get_startup(startup_id: str, db: Session = Depends(get_db)):
    """Get a specific startup by ID"""
    from app.services.scout.startup_service import StartupService
    service = StartupService(db)
    
    try:
        startup_uuid = uuid.UUID(startup_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid startup ID format")
    
    startup = service.get_startup(startup_uuid)
    if not startup:
        raise HTTPException(status_code=404, detail="Startup not found")
    
    # Get founders
    from app.models import Founder
    founders = db.query(Founder).filter(Founder.startup_id == startup_uuid).all()
    
    return service._format_startup_result(startup, founders)


@app.get("/api/startups/recommended/{user_id}")
def get_recommended_startups(
    user_id: str,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """Get personalized startup recommendations for a user"""
    from app.services.scout.startup_service import StartupService
    service = StartupService(db)
    
    try:
        user_uuid = uuid.UUID(user_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid user ID format")
    
    results = service.get_recommended_startups(user_uuid, limit)
    return {"results": results, "user_id": user_id}


@app.get("/api/startups/by-tag/{tag}")
def get_startups_by_tag(
    tag: str,
    limit: int = 20,
    db: Session = Depends(get_db)
):
    """Quick search startups by a single tag"""
    from app.services.scout.startup_service import StartupService
    service = StartupService(db)
    
    results = service.search_by_tags([tag], match_all=False, limit=limit)
    return {"results": results, "tag": tag, "count": len(results)}


@app.get("/api/startups/by-focus/{focus_area}")
def get_startups_by_focus(
    focus_area: str,
    limit: int = 20,
    db: Session = Depends(get_db)
):
    """Quick search startups by focus area"""
    from app.services.scout.startup_service import StartupService, StartupSearchFilters
    service = StartupService(db)
    
    filters = StartupSearchFilters(
        focus_areas=[focus_area],
        limit=limit
    )
    result = service.search_startups(filters)
    return {"results": result["results"], "focus_area": focus_area, "total": result["total"]}


# Tag Management Endpoints

@app.get("/api/tags", response_model=List[TagResponse])
def list_tags(
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List all available tags, optionally filtered by category"""
    from app.services.scout.tag_taxonomy import TagTaxonomy
    taxonomy = TagTaxonomy(db)
    
    if category:
        tags = taxonomy.get_tags_by_category(category)
    else:
        tags = taxonomy.get_all_tags()
    
    return [
        TagResponse(
            tag_id=str(t.tag_id),
            tag_name=t.tag_name,
            tag_category=t.tag_category,
            description=t.description
        )
        for t in tags
    ]


@app.get("/api/tags/taxonomy")
def get_tag_taxonomy(db: Session = Depends(get_db)):
    """Get the full tag taxonomy as a tree structure"""
    from app.services.scout.tag_taxonomy import TagTaxonomy
    taxonomy = TagTaxonomy(db)
    return taxonomy.get_taxonomy_tree()


@app.post("/api/tags/seed")
def seed_tag_taxonomy(db: Session = Depends(get_db)):
    """Seed the tag taxonomy into the database"""
    from app.services.scout.startup_service import StartupService
    service = StartupService(db)
    
    counts = service.seed_tag_taxonomy()
    return {"message": "Tags seeded successfully", "counts": counts}


@app.get("/api/tags/search")
def search_tags(q: str, db: Session = Depends(get_db)):
    """Search tags by name"""
    from app.services.scout.tag_taxonomy import TagTaxonomy
    taxonomy = TagTaxonomy(db)
    
    tags = taxonomy.search_tags(q)
    return [
        {
            "tag_id": str(t.tag_id),
            "tag_name": t.tag_name,
            "tag_category": t.tag_category
        }
        for t in tags
    ]


# Discovery Pipeline Endpoints

@app.post("/api/scout/discover", response_model=DiscoveryRunResponse)
def run_discovery(
    req: DiscoveryRunRequest,
    db: Session = Depends(get_db)
):
    """
    Run startup discovery from a source.
    
    Currently supported sources:
    - yc_directory: Y Combinator company directory
    """
    from app.services.scout.startup_service import StartupService
    service = StartupService(db)
    
    result = service.run_discovery(
        source_name=req.source,
        batches=req.batches,
        is_hiring=req.is_hiring
    )
    
    return DiscoveryRunResponse(**result)


@app.get("/api/scout/sources")
def list_discovery_sources(db: Session = Depends(get_db)):
    """List all configured discovery sources"""
    from app.models import DiscoverySource
    
    sources = db.query(DiscoverySource).all()
    return [
        {
            "source_id": str(s.source_id),
            "name": s.name,
            "source_type": s.source_type,
            "is_active": s.is_active,
            "last_sync_at": s.last_sync_at.isoformat() if s.last_sync_at else None
        }
        for s in sources
    ]


@app.get("/api/scout/runs")
def list_discovery_runs(
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """List recent discovery runs"""
    from app.models import DiscoveryRun
    
    runs = db.query(DiscoveryRun).order_by(
        DiscoveryRun.started_at.desc()
    ).limit(limit).all()
    
    return [
        {
            "run_id": str(r.run_id),
            "source_id": str(r.source_id),
            "status": r.status,
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "startups_found": r.startups_found,
            "startups_new": r.startups_new,
            "error_message": r.error_message
        }
        for r in runs
    ]


@app.get("/api/scout/stats")
def get_discovery_stats(db: Session = Depends(get_db)):
    """Get overall discovery statistics"""
    from app.models import Startup, Founder, DiscoveryRun
    from sqlalchemy import func
    
    total_startups = db.query(func.count(Startup.startup_id)).scalar()
    total_founders = db.query(func.count(Founder.founder_id)).scalar()
    hiring_startups = db.query(func.count(Startup.startup_id)).filter(
        Startup.is_actively_hiring == True
    ).scalar()
    
    # Stage distribution
    stage_dist = db.query(
        Startup.stage,
        func.count(Startup.startup_id)
    ).group_by(Startup.stage).all()
    
    # Recent discoveries
    recent_runs = db.query(DiscoveryRun).order_by(
        DiscoveryRun.started_at.desc()
    ).limit(5).all()
    
    return {
        "total_startups": total_startups,
        "total_founders": total_founders,
        "hiring_startups": hiring_startups,
        "stage_distribution": {s: c for s, c in stage_dist if s},
        "recent_discovery_runs": [
            {
                "run_id": str(r.run_id),
                "status": r.status,
                "startups_found": r.startups_found,
                "started_at": r.started_at.isoformat() if r.started_at else None
            }
            for r in recent_runs
        ]
    }


# Fit Scoring Endpoints

@app.post("/api/startups/score")
def calculate_fit_scores(req: FitScoreRequest, db: Session = Depends(get_db)):
    """
    Calculate fit scores for startups based on user profile.
    
    If startup_ids not provided, scores all startups.
    """
    from app.services.scout.startup_service import StartupService
    service = StartupService(db)
    
    try:
        user_uuid = uuid.UUID(req.user_id)
        startup_uuids = [uuid.UUID(s) for s in req.startup_ids] if req.startup_ids else None
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")
    
    result = service.calculate_fit_scores(user_uuid, startup_uuids)
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@app.post("/api/startups/traction-score")
def calculate_traction_scores(
    startup_ids: Optional[List[str]] = None,
    db: Session = Depends(get_db)
):
    """Calculate traction scores for startups"""
    from app.services.scout.startup_service import StartupService
    service = StartupService(db)
    
    try:
        startup_uuids = [uuid.UUID(s) for s in startup_ids] if startup_ids else None
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")
    
    result = service.calculate_traction_scores(startup_uuids)
    return result


# User Preferences Endpoints

class UserTagPreferencesRequest(BaseModel):
    interested_tags: Optional[dict] = None  # {"must_have": [], "nice_to_have": [], "excluded": []}
    interested_focus_areas: Optional[List[str]] = None
    interested_industries: Optional[List[str]] = None
    excluded_tags: Optional[List[str]] = None
    excluded_industries: Optional[List[str]] = None
    expertise_tags: Optional[List[str]] = None
    preferred_stages: Optional[List[str]] = None
    preferred_min_funding: Optional[int] = None
    preferred_max_funding: Optional[int] = None
    preferred_min_team_size: Optional[int] = None
    preferred_max_team_size: Optional[int] = None
    preferred_min_traction_score: Optional[int] = None
    preferred_founded_after: Optional[int] = None


@app.get("/api/preferences/{user_id}/startup")
def get_startup_preferences(user_id: str, db: Session = Depends(get_db)):
    """Get user's startup discovery preferences"""
    from app.models import UserPreference
    
    try:
        user_uuid = uuid.UUID(user_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid user ID format")
    
    prefs = db.query(UserPreference).filter(
        UserPreference.user_id == user_uuid
    ).first()
    
    if not prefs:
        raise HTTPException(status_code=404, detail="Preferences not found")
    
    return {
        "user_id": str(prefs.user_id),
        "interested_tags": prefs.interested_tags,
        "interested_focus_areas": prefs.interested_focus_areas,
        "interested_industries": prefs.interested_industries,
        "excluded_tags": prefs.excluded_tags,
        "excluded_industries": prefs.excluded_industries,
        "expertise_tags": prefs.expertise_tags,
        "preferred_stages": prefs.preferred_stages,
        "preferred_min_funding": prefs.preferred_min_funding,
        "preferred_max_funding": prefs.preferred_max_funding,
        "preferred_min_team_size": prefs.preferred_min_team_size,
        "preferred_max_team_size": prefs.preferred_max_team_size,
        "preferred_min_traction_score": prefs.preferred_min_traction_score,
        "preferred_founded_after": prefs.preferred_founded_after
    }


@app.put("/api/preferences/{user_id}/startup")
def update_startup_preferences(
    user_id: str,
    req: UserTagPreferencesRequest,
    db: Session = Depends(get_db)
):
    """Update user's startup discovery preferences"""
    from app.models import UserPreference
    
    try:
        user_uuid = uuid.UUID(user_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid user ID format")
    
    prefs = db.query(UserPreference).filter(
        UserPreference.user_id == user_uuid
    ).first()
    
    if not prefs:
        # Create new preferences
        prefs = UserPreference(user_id=user_uuid)
        db.add(prefs)
    
    # Update fields
    for field, value in req.model_dump().items():
        if value is not None and hasattr(prefs, field):
            setattr(prefs, field, value)
    
    db.commit()
    db.refresh(prefs)
    
    return {"message": "Preferences updated", "user_id": user_id}


@app.post("/api/preferences/{user_id}/infer-tags")
def infer_expertise_tags(user_id: str, db: Session = Depends(get_db)):
    """
    Infer expertise tags from user's resume profile.
    Updates the user's expertise_tags based on resume analysis.
    """
    from app.models import UserPreference, ResumeProfile
    from app.services.scout.tag_taxonomy import get_suggested_tags_for_description
    
    try:
        user_uuid = uuid.UUID(user_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid user ID format")
    
    # Get user's resume
    profile = db.query(ResumeProfile).filter(
        ResumeProfile.owner_id == user_uuid,
        ResumeProfile.is_active == True
    ).first()
    
    if not profile or not profile.content:
        raise HTTPException(status_code=404, detail="No resume profile found")
    
    # Extract text for inference
    content = profile.content
    text_parts = []
    
    # Get summary
    if "basics" in content and "summary" in content["basics"]:
        text_parts.append(content["basics"]["summary"])
    
    # Get skills
    if "skills" in content:
        text_parts.extend(content["skills"])
    
    # Get work experience descriptions
    for exp in content.get("work_experience", []):
        if isinstance(exp, dict):
            text_parts.append(exp.get("company", ""))
            for bullet in exp.get("bullets", []):
                if isinstance(bullet, dict):
                    text_parts.append(bullet.get("text", ""))
                elif isinstance(bullet, str):
                    text_parts.append(bullet)
    
    combined_text = " ".join(text_parts)
    
    # Get suggested tags
    suggested_tags = get_suggested_tags_for_description(combined_text)
    
    # Also include skills directly
    if "skills" in content:
        for skill in content["skills"]:
            if skill not in suggested_tags:
                suggested_tags.append(skill)
    
    # Update preferences
    prefs = db.query(UserPreference).filter(
        UserPreference.user_id == user_uuid
    ).first()
    
    if not prefs:
        prefs = UserPreference(user_id=user_uuid)
        db.add(prefs)
    
    prefs.expertise_tags = suggested_tags[:20]  # Limit to top 20
    db.commit()
    
    return {
        "user_id": user_id,
        "inferred_tags": suggested_tags,
        "message": "Expertise tags updated from resume"
    }


# =============================================================================
# Job Application Tracker Endpoints
# =============================================================================

class ApplicationCreateRequest(BaseModel):
    company_name: str
    job_title: str
    job_url: Optional[str] = None
    deadline: Optional[str] = None  # ISO date string
    priority: str = "medium"
    tags: Optional[List[str]] = None


class ApplicationUpdateRequest(BaseModel):
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    job_url: Optional[str] = None
    status: Optional[str] = None
    deadline: Optional[str] = None
    priority: Optional[str] = None
    tags: Optional[List[str]] = None
    status_note: Optional[str] = None


class CompanyResearchRequest(BaseModel):
    research_data: Dict
    notes: Optional[str] = None


class OutreachContactRequest(BaseModel):
    name: str
    role: Optional[str] = None
    email: Optional[str] = None
    linkedin_url: Optional[str] = None
    outreach_method: str = "linkedin"
    message_subject: Optional[str] = None
    message_content: Optional[str] = None
    relationship_context: Optional[str] = None


class OutreachUpdateRequest(BaseModel):
    role: Optional[str] = None
    email: Optional[str] = None
    outreach_status: Optional[str] = None
    response_content: Optional[str] = None
    notes: Optional[str] = None
    follow_up_date: Optional[str] = None


class ApplicationResponse(BaseModel):
    application_id: str
    company_name: str
    job_title: str
    job_url: Optional[str]
    status: str
    applied_date: Optional[str]
    deadline: Optional[str]
    priority: str
    tags: List[str]
    company_research: Dict
    company_notes: Optional[str]
    suggested_resume_edits: Optional[Dict]
    outreach_count: int
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


@app.post("/api/applications", response_model=ApplicationResponse)
def create_application(req: ApplicationCreateRequest, db: Session = Depends(get_db)):
    """Create a new job application"""
    from app.services.application_service import ApplicationService
    from datetime import datetime
    
    service = ApplicationService(db)
    
    deadline = None
    if req.deadline:
        try:
            deadline = datetime.fromisoformat(req.deadline).date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid deadline format. Use ISO date string.")
    
    application = service.create_application(
        company_name=req.company_name,
        job_title=req.job_title,
        job_url=req.job_url,
        deadline=deadline,
        priority=req.priority,
        tags=req.tags
    )
    
    return ApplicationResponse(
        application_id=str(application.application_id),
        company_name=application.company_name,
        job_title=application.job_title,
        job_url=application.job_url,
        status=application.status,
        applied_date=application.applied_date.isoformat() if application.applied_date else None,
        deadline=application.deadline.isoformat() if application.deadline else None,
        priority=application.priority,
        tags=application.tags or [],
        company_research=application.company_research or {},
        company_notes=application.company_notes,
        suggested_resume_edits=application.suggested_resume_edits,
        outreach_count=len(application.outreach_contacts),
        created_at=application.created_at.isoformat(),
        updated_at=application.updated_at.isoformat()
    )


@app.get("/api/applications", response_model=List[ApplicationResponse])
def list_applications(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db)
):
    """List all job applications with optional filters"""
    from app.services.application_service import ApplicationService
    
    service = ApplicationService(db)
    result = service.list_applications(
        status=status,
        priority=priority,
        limit=limit,
        offset=offset
    )
    
    return [
        ApplicationResponse(
            application_id=str(app.application_id),
            company_name=app.company_name,
            job_title=app.job_title,
            job_url=app.job_url,
            status=app.status,
            applied_date=app.applied_date.isoformat() if app.applied_date else None,
            deadline=app.deadline.isoformat() if app.deadline else None,
            priority=app.priority,
            tags=app.tags or [],
            company_research=app.company_research or {},
            company_notes=app.company_notes,
            suggested_resume_edits=app.suggested_resume_edits,
            outreach_count=len(app.outreach_contacts),
            created_at=app.created_at.isoformat(),
            updated_at=app.updated_at.isoformat()
        )
        for app in result["applications"]
    ]


@app.get("/api/applications/{application_id}", response_model=ApplicationResponse)
def get_application(application_id: str, db: Session = Depends(get_db)):
    """Get a specific application by ID"""
    from app.services.application_service import ApplicationService
    
    try:
        app_uuid = uuid.UUID(application_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid application ID format")
    
    service = ApplicationService(db)
    application = service.get_application(app_uuid)
    
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    
    return ApplicationResponse(
        application_id=str(application.application_id),
        company_name=application.company_name,
        job_title=application.job_title,
        job_url=application.job_url,
        status=application.status,
        applied_date=application.applied_date.isoformat() if application.applied_date else None,
        deadline=application.deadline.isoformat() if application.deadline else None,
        priority=application.priority,
        tags=application.tags or [],
        company_research=application.company_research or {},
        company_notes=application.company_notes,
        suggested_resume_edits=application.suggested_resume_edits,
        outreach_count=len(application.outreach_contacts),
        created_at=application.created_at.isoformat(),
        updated_at=application.updated_at.isoformat()
    )


@app.patch("/api/applications/{application_id}", response_model=ApplicationResponse)
def update_application(
    application_id: str,
    req: ApplicationUpdateRequest,
    db: Session = Depends(get_db)
):
    """Update an application"""
    from app.services.application_service import ApplicationService
    from datetime import datetime
    
    try:
        app_uuid = uuid.UUID(application_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid application ID format")
    
    service = ApplicationService(db)
    
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    
    # Convert deadline string to date
    if "deadline" in updates and updates["deadline"]:
        try:
            updates["deadline"] = datetime.fromisoformat(updates["deadline"]).date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid deadline format")
    
    try:
        application = service.update_application(app_uuid, updates)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    
    return ApplicationResponse(
        application_id=str(application.application_id),
        company_name=application.company_name,
        job_title=application.job_title,
        job_url=application.job_url,
        status=application.status,
        applied_date=application.applied_date.isoformat() if application.applied_date else None,
        deadline=application.deadline.isoformat() if application.deadline else None,
        priority=application.priority,
        tags=application.tags or [],
        company_research=application.company_research or {},
        company_notes=application.company_notes,
        suggested_resume_edits=application.suggested_resume_edits,
        outreach_count=len(application.outreach_contacts),
        created_at=application.created_at.isoformat(),
        updated_at=application.updated_at.isoformat()
    )


@app.delete("/api/applications/{application_id}")
def delete_application(application_id: str, db: Session = Depends(get_db)):
    """Delete an application"""
    from app.services.application_service import ApplicationService
    
    try:
        app_uuid = uuid.UUID(application_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid application ID format")
    
    service = ApplicationService(db)
    success = service.delete_application(app_uuid)
    
    if not success:
        raise HTTPException(status_code=404, detail="Application not found")
    
    return {"message": "Application deleted", "application_id": application_id}


@app.post("/api/applications/{application_id}/research")
def update_company_research(
    application_id: str,
    req: CompanyResearchRequest,
    db: Session = Depends(get_db)
):
    """Update company research for an application"""
    from app.services.application_service import ApplicationService
    
    try:
        app_uuid = uuid.UUID(application_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid application ID format")
    
    service = ApplicationService(db)
    
    try:
        application = service.update_company_research(
            app_uuid,
            req.research_data,
            req.notes
        )
        return {
            "message": "Research updated",
            "application_id": application_id,
            "research": application.company_research
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/api/applications/{application_id}/notes")
def add_company_note(
    application_id: str,
    note: str,
    db: Session = Depends(get_db)
):
    """Add a note to company research"""
    from app.services.application_service import ApplicationService
    
    try:
        app_uuid = uuid.UUID(application_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid application ID format")
    
    service = ApplicationService(db)
    
    try:
        application = service.add_company_note(app_uuid, note)
        return {
            "message": "Note added",
            "application_id": application_id,
            "notes": application.company_notes
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/api/applications/{application_id}/outreach")
def add_outreach_contact(
    application_id: str,
    req: OutreachContactRequest,
    db: Session = Depends(get_db)
):
    """Add an outreach contact for an application"""
    from app.services.application_service import ApplicationService
    
    try:
        app_uuid = uuid.UUID(application_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid application ID format")
    
    service = ApplicationService(db)
    
    contact = service.add_outreach_contact(
        application_id=app_uuid,
        name=req.name,
        role=req.role,
        email=req.email,
        linkedin_url=req.linkedin_url,
        outreach_method=req.outreach_method,
        message_subject=req.message_subject,
        message_content=req.message_content,
        relationship_context=req.relationship_context
    )
    
    return {
        "contact_id": str(contact.contact_id),
        "name": contact.name,
        "role": contact.role,
        "outreach_date": contact.outreach_date.isoformat(),
        "outreach_method": contact.outreach_method,
        "outreach_status": contact.outreach_status
    }


@app.get("/api/applications/{application_id}/outreach")
def list_outreach_contacts(application_id: str, db: Session = Depends(get_db)):
    """List all outreach contacts for an application"""
    from app.services.application_service import ApplicationService
    
    try:
        app_uuid = uuid.UUID(application_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid application ID format")
    
    service = ApplicationService(db)
    contacts = service.list_outreach_contacts(app_uuid)
    
    return [
        {
            "contact_id": str(c.contact_id),
            "name": c.name,
            "role": c.role,
            "email": c.email,
            "linkedin_url": c.linkedin_url,
            "outreach_date": c.outreach_date.isoformat() if c.outreach_date else None,
            "outreach_method": c.outreach_method,
            "outreach_status": c.outreach_status,
            "message_subject": c.message_subject,
            "message_content": c.message_content,
            "response_content": c.response_content,
            "relationship_context": c.relationship_context,
            "notes": c.notes,
            "follow_up_date": c.follow_up_date.isoformat() if c.follow_up_date else None,
            "follow_up_count": c.follow_up_count
        }
        for c in contacts
    ]


@app.patch("/api/outreach/{contact_id}")
def update_outreach_contact(
    contact_id: str,
    req: OutreachUpdateRequest,
    db: Session = Depends(get_db)
):
    """Update an outreach contact"""
    from app.services.application_service import ApplicationService
    from datetime import datetime
    
    try:
        contact_uuid = uuid.UUID(contact_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid contact ID format")
    
    service = ApplicationService(db)
    
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    
    # Convert follow_up_date string to date
    if "follow_up_date" in updates and updates["follow_up_date"]:
        try:
            updates["follow_up_date"] = datetime.fromisoformat(updates["follow_up_date"]).date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid follow_up_date format")
    
    try:
        contact = service.update_outreach_contact(contact_uuid, updates)
        return {
            "message": "Contact updated",
            "contact_id": str(contact.contact_id),
            "outreach_status": contact.outreach_status
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/api/applications/{application_id}/resume-suggestions")
def generate_resume_suggestions(
    application_id: str,
    profile_id: str,
    db: Session = Depends(get_db)
):
    """Generate AI-powered resume suggestions based on company research"""
    from app.services.application_service import ApplicationService
    from app.services.metrics_service import MetricsService
    
    try:
        app_uuid = uuid.UUID(application_id)
        prof_uuid = uuid.UUID(profile_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")
    
    service = ApplicationService(db)
    metrics_service = MetricsService(db)
    
    try:
        with metrics_service.time_operation(
            "resume_suggestions",
            context_data={"application_id": application_id, "profile_id": profile_id}
        ):
            suggestions = service.generate_resume_suggestions(app_uuid, prof_uuid)
            return suggestions
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/applications/{application_id}/create-resume-version")
def create_tailored_resume_version(
    application_id: str,
    profile_id: str,
    apply_suggestions: bool = True,
    db: Session = Depends(get_db)
):
    """Create a tailored resume version for this application"""
    from app.services.application_service import ApplicationService
    from app.services.metrics_service import MetricsService
    
    try:
        app_uuid = uuid.UUID(application_id)
        prof_uuid = uuid.UUID(profile_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")
    
    service = ApplicationService(db)
    metrics_service = MetricsService(db)
    
    try:
        with metrics_service.time_operation(
            "create_tailored_resume",
            context_data={"application_id": application_id, "profile_id": profile_id}
        ):
            result = service.create_tailored_resume_version(app_uuid, prof_uuid, apply_suggestions)
            return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/applications/stats")
def get_application_stats(db: Session = Depends(get_db)):
    """Get application statistics"""
    from app.services.application_service import ApplicationService
    
    service = ApplicationService(db)
    return service.get_application_stats()


@app.get("/api/applications/{application_id}/timeline")
def get_application_timeline(application_id: str, db: Session = Depends(get_db)):
    """Get complete timeline of an application"""
    from app.services.application_service import ApplicationService
    
    try:
        app_uuid = uuid.UUID(application_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid application ID format")
    
    service = ApplicationService(db)
    timeline = service.get_application_timeline(app_uuid)
    
    return {
        "application_id": application_id,
        "timeline": timeline
    }


class JobScrapeRequest(BaseModel):
    url: str

@app.post("/api/jobs/scrape")
async def scrape_job_details(request: JobScrapeRequest, db: Session = Depends(get_db)):
    """Scrape job details from a URL"""
    from app.services.metrics_service import MetricsService
    
    metrics_service = MetricsService(db)
    
    try:
        with metrics_service.time_operation(
            "job_scrape",
            context_data={"url": request.url, "domain": request.url.split("//")[1].split("/")[0] if "//" in request.url else "unknown"}
        ):
            from app.services.job_scraper import scrape_job_from_url
            details = await scrape_job_from_url(request.url)
            return details
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to scrape job: {str(e)}")


@app.get("/api/metrics/operations")
def get_operations_metrics(days: int = 30, db: Session = Depends(get_db)):
    """Get performance metrics for all operations"""
    from app.services.metrics_service import MetricsService
    
    metrics_service = MetricsService(db)
    return metrics_service.get_all_operations_stats(days)


@app.get("/api/metrics/{operation}")
def get_operation_metrics(operation: str, days: int = 30, db: Session = Depends(get_db)):
    """Get performance metrics for a specific operation"""
    from app.services.metrics_service import MetricsService
    
    metrics_service = MetricsService(db)
    return metrics_service.get_operation_stats(operation, days)
