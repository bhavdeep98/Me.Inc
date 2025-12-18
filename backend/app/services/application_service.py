"""
Job Application Tracker Service

Manages job applications, company research, outreach tracking,
and AI-powered resume customization suggestions.
"""

from sqlalchemy.orm import Session
from sqlalchemy import desc
from typing import List, Dict, Optional
from datetime import datetime, date
import uuid

from app.models import (
    JobApplication,
    OutreachContact,
    ApplicationStatusHistory,
    CompanyIntelligence,
    ResumeProfile
)


class ApplicationService:
    """Service for managing job applications and tracking"""
    
    def __init__(self, db: Session):
        self.db = db
    
    # =============================================================================
    # Application CRUD
    # =============================================================================
    
    def create_application(
        self,
        company_name: str,
        job_title: str,
        job_url: Optional[str] = None,
        deadline: Optional[date] = None,
        priority: str = "medium",
        tags: Optional[List[str]] = None
    ) -> JobApplication:
        """Create a new job application"""
        application = JobApplication(
            company_name=company_name,
            job_title=job_title,
            job_url=job_url,
            deadline=deadline,
            priority=priority,
            tags=tags or [],
            status="researching"
        )
        
        self.db.add(application)
        self.db.commit()
        self.db.refresh(application)
        
        # Create initial status history
        self._add_status_history(
            application.application_id,
            None,
            "researching",
            "Application created"
        )
        
        return application
    
    def get_application(self, application_id: uuid.UUID) -> Optional[JobApplication]:
        """Get a single application by ID"""
        return self.db.query(JobApplication).filter(
            JobApplication.application_id == application_id
        ).first()
    
    def list_applications(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        tags: Optional[List[str]] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Dict:
        """List applications with optional filters"""
        query = self.db.query(JobApplication)
        
        if status:
            query = query.filter(JobApplication.status == status)
        
        if priority:
            query = query.filter(JobApplication.priority == priority)
        
        if tags:
            # Filter by tags (any match)
            for tag in tags:
                query = query.filter(JobApplication.tags.contains([tag]))
        
        total = query.count()
        
        applications = query.order_by(
            desc(JobApplication.updated_at)
        ).limit(limit).offset(offset).all()
        
        return {
            "applications": applications,
            "total": total,
            "limit": limit,
            "offset": offset
        }
    
    def update_application(
        self,
        application_id: uuid.UUID,
        updates: Dict
    ) -> JobApplication:
        """Update application fields"""
        application = self.get_application(application_id)
        if not application:
            raise ValueError(f"Application {application_id} not found")
        
        # Track status changes
        old_status = application.status
        
        for key, value in updates.items():
            if hasattr(application, key):
                setattr(application, key, value)
        
        # If status changed, record it
        if "status" in updates and updates["status"] != old_status:
            self._add_status_history(
                application_id,
                old_status,
                updates["status"],
                updates.get("status_note", "Status updated")
            )
            
            # If status is "applied", set applied_date
            if updates["status"] == "applied" and not application.applied_date:
                application.applied_date = date.today()
        
        self.db.commit()
        self.db.refresh(application)
        
        return application
    
    def delete_application(self, application_id: uuid.UUID) -> bool:
        """Delete an application"""
        application = self.get_application(application_id)
        if not application:
            return False
        
        self.db.delete(application)
        self.db.commit()
        return True
    
    # =============================================================================
    # Company Research
    # =============================================================================
    
    def update_company_research(
        self,
        application_id: uuid.UUID,
        research_data: Dict,
        notes: Optional[str] = None
    ) -> JobApplication:
        """Update company research for an application"""
        application = self.get_application(application_id)
        if not application:
            raise ValueError(f"Application {application_id} not found")
        
        # Merge with existing research
        current_research = application.company_research or {}
        current_research.update(research_data)
        application.company_research = current_research
        
        if notes:
            application.company_notes = notes
        
        self.db.commit()
        self.db.refresh(application)
        
        return application
    
    def add_company_note(
        self,
        application_id: uuid.UUID,
        note: str
    ) -> JobApplication:
        """Add a note to company research"""
        application = self.get_application(application_id)
        if not application:
            raise ValueError(f"Application {application_id} not found")
        
        current_notes = application.company_notes or ""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        new_note = f"\n\n[{timestamp}]\n{note}"
        
        application.company_notes = current_notes + new_note
        
        self.db.commit()
        self.db.refresh(application)
        
        return application
    
    # =============================================================================
    # Outreach Tracking
    # =============================================================================
    
    def add_outreach_contact(
        self,
        application_id: uuid.UUID,
        name: str,
        role: Optional[str] = None,
        email: Optional[str] = None,
        linkedin_url: Optional[str] = None,
        outreach_method: str = "linkedin",
        message_subject: Optional[str] = None,
        message_content: Optional[str] = None,
        relationship_context: Optional[str] = None
    ) -> OutreachContact:
        """Add a contact you've reached out to"""
        contact = OutreachContact(
            application_id=application_id,
            name=name,
            role=role,
            email=email,
            linkedin_url=linkedin_url,
            outreach_date=date.today(),
            outreach_method=outreach_method,
            message_subject=message_subject,
            message_content=message_content,
            relationship_context=relationship_context,
            outreach_status="sent"
        )
        
        self.db.add(contact)
        self.db.commit()
        self.db.refresh(contact)
        
        return contact
    
    def update_outreach_contact(
        self,
        contact_id: uuid.UUID,
        updates: Dict
    ) -> OutreachContact:
        """Update outreach contact information"""
        contact = self.db.query(OutreachContact).filter(
            OutreachContact.contact_id == contact_id
        ).first()
        
        if not contact:
            raise ValueError(f"Contact {contact_id} not found")
        
        for key, value in updates.items():
            if hasattr(contact, key):
                setattr(contact, key, value)
        
        self.db.commit()
        self.db.refresh(contact)
        
        return contact
    
    def list_outreach_contacts(
        self,
        application_id: uuid.UUID
    ) -> List[OutreachContact]:
        """List all outreach contacts for an application"""
        return self.db.query(OutreachContact).filter(
            OutreachContact.application_id == application_id
        ).order_by(desc(OutreachContact.outreach_date)).all()
    
    def record_contact_response(
        self,
        contact_id: uuid.UUID,
        response_content: str,
        status: str = "responded"
    ) -> OutreachContact:
        """Record a response from a contact"""
        contact = self.db.query(OutreachContact).filter(
            OutreachContact.contact_id == contact_id
        ).first()
        
        if not contact:
            raise ValueError(f"Contact {contact_id} not found")
        
        contact.response_content = response_content
        contact.outreach_status = status
        
        self.db.commit()
        self.db.refresh(contact)
        
        return contact
    
    # =============================================================================
    # Resume Suggestions
    # =============================================================================
    
    def generate_resume_suggestions(
        self,
        application_id: uuid.UUID,
        profile_id: uuid.UUID
    ) -> Dict:
        """
        Generate AI-powered resume customization suggestions
        based on company research and job requirements
        """
        application = self.get_application(application_id)
        if not application:
            raise ValueError(f"Application {application_id} not found")
        
        profile = self.db.query(ResumeProfile).filter(
            ResumeProfile.profile_id == profile_id
        ).first()
        
        if not profile:
            raise ValueError(f"Profile {profile_id} not found")
        
        # Import guide service for AI analysis
        try:
            from app.services.guide_service import get_guide_service
            guide_service = get_guide_service()
        except ImportError:
            raise ValueError("Guide service not available")
        
        # Prepare context from company research
        research = application.company_research or {}
        company_context = f"""
Company: {application.company_name}
Role: {application.job_title}
Tech Stack: {', '.join(research.get('tech_stack', []))}
Company Size: {research.get('size', 'Unknown')}
Stage: {research.get('stage', 'Unknown')}
Culture: {research.get('culture', 'Unknown')}
Key Requirements: {', '.join(research.get('requirements', []))}
Notes: {application.company_notes or 'None'}
"""
        
        # Get resume summary
        basics = profile.content.get('basics', {})
        skills = profile.content.get('skills', {})
        
        resume_summary = f"""
Name: {basics.get('name', '')}
Current Role: {basics.get('label', '')}
Summary: {basics.get('summary', '')}
Skills: {', '.join(skills.get('languages', []) + skills.get('frameworks', []))}
"""
        
        # Extract experience highlights (first 3 bullets from latest role)
        experience_text = ""
        work_exp = profile.content.get('work_experience', [])
        if work_exp:
            latest = work_exp[0]
            bullets = latest.get('accomplishments', [])[:3]
            experience_text = "\n".join([b.get('raw_text', '') for b in bullets])

        # Use AI to analyze fit and suggest changes
        result = guide_service.analyze_fit(
            resume_summary=resume_summary,
            experience_text=experience_text,
            company=company_context,
            founder=""
        )
        
        # Store suggestions
        suggestions = {
            "analysis": result.get("analysis", ""),
            "skills_to_highlight": result.get("skills_to_highlight", []),
            "missing_skills": result.get("missing_skills", []),
            "suggestions": result.get("suggestions", []),
            "red_flags": result.get("red_flags", []),
            "draft_summary": result.get("draft_summary", ""),
            "draft_bullets": result.get("draft_bullets", []),
            "generated_at": datetime.now().isoformat(),
            "company_context": {
                "company_name": application.company_name,
                "job_title": application.job_title,
                "tech_stack": research.get('tech_stack', []),
                "requirements": research.get('requirements', [])
            }
        }
        
        application.suggested_resume_edits = suggestions
        self.db.commit()
        
        return suggestions
    
    def create_tailored_resume_version(
        self,
        application_id: uuid.UUID,
        profile_id: uuid.UUID,
        apply_suggestions: bool = True
    ) -> Dict:
        """
        Create a tailored resume version for this specific application
        """
        from app.models import ResumeVersion
        
        application = self.get_application(application_id)
        if not application:
            raise ValueError(f"Application {application_id} not found")
        
        profile = self.db.query(ResumeProfile).filter(
            ResumeProfile.profile_id == profile_id
        ).first()
        
        if not profile:
            raise ValueError(f"Profile {profile_id} not found")
        
        # Generate suggestions if not already done
        if not application.suggested_resume_edits:
            self.generate_resume_suggestions(application_id, profile_id)
            # Refresh application to get the suggestions
            self.db.refresh(application)
        
        suggestions = application.suggested_resume_edits or {}
        
        # Create version name
        version_name = f"{application.company_name} - {application.job_title}"
        
        # Get the next version number for this profile
        existing_versions = self.db.query(ResumeVersion).filter(
            ResumeVersion.profile_id == profile_id
        ).count()
        version_number = existing_versions + 1
        
        # Create the resume version
        resume_version = ResumeVersion(
            profile_id=profile_id,
            version_name=version_name,
            version_number=version_number,
            description=f"Tailored for {application.company_name} {application.job_title} application",
            targeted_role_type=application.job_title,
            targeted_company=application.company_name,
            targeted_job_id=None,  # We don't have a job model yet
            content=profile.content.copy(),  # Start with base profile content
            key_skills_emphasized=suggestions.get('skills_to_highlight', []),
            sections_modified=[],
            performance_metrics={"views": 0, "applications": 0, "interviews": 0, "offers": 0}
        )
        
        self.db.add(resume_version)
        self.db.commit()
        self.db.refresh(resume_version)
        
        # Link the resume version to the application
        application.resume_version_id = resume_version.version_id
        self.db.commit()
        
        return {
            "version_id": str(resume_version.version_id),
            "version_name": resume_version.version_name,
            "version_number": resume_version.version_number,
            "suggestions_applied": apply_suggestions,
            "skills_emphasized": resume_version.key_skills_emphasized,
            "application_linked": True
        }
    
    def apply_resume_suggestion(
        self,
        application_id: uuid.UUID,
        suggestion_index: int
    ) -> JobApplication:
        """Mark a resume suggestion as applied"""
        application = self.get_application(application_id)
        if not application:
            raise ValueError(f"Application {application_id} not found")
        
        applied = application.applied_suggestions or []
        if suggestion_index not in applied:
            applied.append(suggestion_index)
            application.applied_suggestions = applied
            self.db.commit()
        
        return application
    
    # =============================================================================
    # Analytics & Insights
    # =============================================================================
    
    def get_application_stats(self) -> Dict:
        """Get overall application statistics"""
        from sqlalchemy import func
        
        total = self.db.query(func.count(JobApplication.application_id)).scalar()
        
        # Status breakdown
        status_counts = self.db.query(
            JobApplication.status,
            func.count(JobApplication.application_id)
        ).group_by(JobApplication.status).all()
        
        # Priority breakdown
        priority_counts = self.db.query(
            JobApplication.priority,
            func.count(JobApplication.application_id)
        ).group_by(JobApplication.priority).all()
        
        # Applications with outreach
        with_outreach = self.db.query(
            func.count(func.distinct(OutreachContact.application_id))
        ).scalar()
        
        return {
            "total_applications": total,
            "status_breakdown": {status: count for status, count in status_counts},
            "priority_breakdown": {priority: count for priority, count in priority_counts},
            "applications_with_outreach": with_outreach,
            "outreach_rate": (with_outreach / total * 100) if total > 0 else 0
        }
    
    def get_application_timeline(
        self,
        application_id: uuid.UUID
    ) -> List[Dict]:
        """Get complete timeline of an application"""
        history = self.db.query(ApplicationStatusHistory).filter(
            ApplicationStatusHistory.application_id == application_id
        ).order_by(ApplicationStatusHistory.changed_at).all()
        
        outreach = self.db.query(OutreachContact).filter(
            OutreachContact.application_id == application_id
        ).order_by(OutreachContact.outreach_date).all()
        
        # Combine into timeline
        timeline = []
        
        for h in history:
            timeline.append({
                "type": "status_change",
                "date": h.changed_at,
                "old_status": h.old_status,
                "new_status": h.new_status,
                "notes": h.notes
            })
        
        for o in outreach:
            timeline.append({
                "type": "outreach",
                "date": o.outreach_date,
                "contact_name": o.name,
                "method": o.outreach_method,
                "status": o.outreach_status
            })
        
        # Sort by date
        timeline.sort(key=lambda x: x["date"])
        
        return timeline
    
    # =============================================================================
    # Helper Methods
    # =============================================================================
    
    def _add_status_history(
        self,
        application_id: uuid.UUID,
        old_status: Optional[str],
        new_status: str,
        notes: Optional[str] = None
    ):
        """Add a status change to history"""
        history = ApplicationStatusHistory(
            application_id=application_id,
            old_status=old_status,
            new_status=new_status,
            notes=notes
        )
        self.db.add(history)
        self.db.commit()
