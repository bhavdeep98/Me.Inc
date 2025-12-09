"""
Resume Version Management Service

Handles creation, retrieval, and management of resume versions.
Supports:
- Creating snapshots from master profile
- Creating job-tailored versions
- Version comparison
- Performance tracking
"""

from sqlalchemy.orm import Session
from sqlalchemy import desc
from app.models import ResumeVersion, ResumeProfile
from typing import Optional, List
import uuid
from datetime import datetime


class VersionService:
    def __init__(self, db: Session):
        self.db = db

    def create_version(
        self,
        profile_id: uuid.UUID,
        version_name: str,
        description: Optional[str] = None,
        targeted_role_type: Optional[str] = None,
        targeted_company: Optional[str] = None,
        targeted_job_id: Optional[uuid.UUID] = None,
        content_overrides: Optional[dict] = None,
        key_skills_emphasized: Optional[List[str]] = None,
        is_master: bool = False
    ) -> ResumeVersion:
        """
        Create a new resume version from a profile.
        
        Args:
            profile_id: The master profile to base this version on
            version_name: Human-readable name for this version
            description: Optional description of what this version is for
            targeted_role_type: e.g., "Backend Engineer", "Tech Lead"
            targeted_company: Company this version is tailored for
            targeted_job_id: Specific job this version targets
            content_overrides: Custom content modifications (merged with profile content)
            key_skills_emphasized: List of skills to highlight
            is_master: Whether this is the master/base version
        """
        # Get the source profile
        profile = self.db.query(ResumeProfile).filter(
            ResumeProfile.profile_id == profile_id
        ).first()
        
        if not profile:
            raise ValueError("Profile not found")
        
        # Calculate next version number
        latest_version = self.db.query(ResumeVersion).filter(
            ResumeVersion.profile_id == profile_id
        ).order_by(desc(ResumeVersion.version_number)).first()
        
        next_version_number = (latest_version.version_number + 1) if latest_version else 1
        
        # Merge content: start with profile content, apply overrides
        base_content = dict(profile.content) if profile.content else {}
        if content_overrides:
            for key, value in content_overrides.items():
                if isinstance(value, dict) and key in base_content and isinstance(base_content[key], dict):
                    # Deep merge for nested dicts
                    base_content[key] = {**base_content[key], **value}
                else:
                    base_content[key] = value
        
        # Create the version
        version = ResumeVersion(
            profile_id=profile_id,
            version_name=version_name,
            version_number=next_version_number,
            description=description,
            targeted_role_type=targeted_role_type,
            targeted_company=targeted_company,
            targeted_job_id=targeted_job_id,
            content=base_content,
            key_skills_emphasized=key_skills_emphasized or [],
            sections_modified=[],
            performance_metrics={"views": 0, "applications": 0, "interviews": 0, "offers": 0},
            is_master=is_master,
            is_active=True
        )
        
        self.db.add(version)
        self.db.commit()
        self.db.refresh(version)
        
        return version

    def get_version(self, version_id: uuid.UUID) -> Optional[ResumeVersion]:
        """Get a specific version by ID."""
        return self.db.query(ResumeVersion).filter(
            ResumeVersion.version_id == version_id
        ).first()

    def list_versions(
        self,
        profile_id: uuid.UUID,
        include_inactive: bool = False
    ) -> List[ResumeVersion]:
        """List all versions for a profile."""
        query = self.db.query(ResumeVersion).filter(
            ResumeVersion.profile_id == profile_id
        )
        
        if not include_inactive:
            query = query.filter(ResumeVersion.is_active == True)
        
        return query.order_by(desc(ResumeVersion.created_at)).all()

    def update_version(
        self,
        version_id: uuid.UUID,
        updates: dict
    ) -> ResumeVersion:
        """
        Update a version's metadata or content.
        
        Allowed updates: version_name, description, targeted_role_type, 
        targeted_company, content, key_skills_emphasized, sections_modified
        """
        version = self.get_version(version_id)
        if not version:
            raise ValueError("Version not found")
        
        allowed_fields = [
            'version_name', 'description', 'targeted_role_type',
            'targeted_company', 'content', 'key_skills_emphasized',
            'sections_modified', 'rendered_formats'
        ]
        
        for field, value in updates.items():
            if field in allowed_fields:
                setattr(version, field, value)
        
        self.db.commit()
        self.db.refresh(version)
        return version

    def update_content(
        self,
        version_id: uuid.UUID,
        content_updates: dict,
        track_modifications: bool = True
    ) -> ResumeVersion:
        """
        Update the content of a version with tracking of modified sections.
        """
        version = self.get_version(version_id)
        if not version:
            raise ValueError("Version not found")
        
        current_content = dict(version.content) if version.content else {}
        modified_sections = list(version.sections_modified or [])
        
        for key, value in content_updates.items():
            current_content[key] = value
            if track_modifications and key not in modified_sections:
                modified_sections.append(key)
        
        version.content = current_content
        version.sections_modified = modified_sections
        
        self.db.commit()
        self.db.refresh(version)
        return version

    def delete_version(self, version_id: uuid.UUID, hard_delete: bool = False) -> bool:
        """
        Delete a version (soft delete by default).
        """
        version = self.get_version(version_id)
        if not version:
            raise ValueError("Version not found")
        
        if version.is_master:
            raise ValueError("Cannot delete master version")
        
        if hard_delete:
            self.db.delete(version)
        else:
            version.is_active = False
        
        self.db.commit()
        return True

    def duplicate_version(
        self,
        version_id: uuid.UUID,
        new_name: str,
        new_description: Optional[str] = None
    ) -> ResumeVersion:
        """
        Create a copy of an existing version.
        """
        source = self.get_version(version_id)
        if not source:
            raise ValueError("Source version not found")
        
        return self.create_version(
            profile_id=source.profile_id,
            version_name=new_name,
            description=new_description or f"Copy of {source.version_name}",
            targeted_role_type=source.targeted_role_type,
            content_overrides=source.content,
            key_skills_emphasized=source.key_skills_emphasized
        )

    def create_master_version(self, profile_id: uuid.UUID) -> ResumeVersion:
        """
        Create or update the master version for a profile.
        The master version is a snapshot of the current profile state.
        """
        # Check if master already exists
        existing_master = self.db.query(ResumeVersion).filter(
            ResumeVersion.profile_id == profile_id,
            ResumeVersion.is_master == True
        ).first()
        
        if existing_master:
            # Update existing master
            profile = self.db.query(ResumeProfile).filter(
                ResumeProfile.profile_id == profile_id
            ).first()
            if profile:
                existing_master.content = profile.content
                self.db.commit()
                self.db.refresh(existing_master)
            return existing_master
        
        # Create new master
        return self.create_version(
            profile_id=profile_id,
            version_name="Master Profile",
            description="Base version containing all experience and accomplishments",
            is_master=True
        )

    def track_performance(
        self,
        version_id: uuid.UUID,
        metric: str,
        increment: int = 1
    ) -> ResumeVersion:
        """
        Update performance metrics for a version.
        
        Metrics: views, applications, interviews, offers
        """
        version = self.get_version(version_id)
        if not version:
            raise ValueError("Version not found")
        
        metrics = dict(version.performance_metrics) if version.performance_metrics else {
            "views": 0, "applications": 0, "interviews": 0, "offers": 0
        }
        
        if metric in metrics:
            metrics[metric] = metrics.get(metric, 0) + increment
        
        version.performance_metrics = metrics
        self.db.commit()
        self.db.refresh(version)
        return version

    def compare_versions(
        self,
        version_id_1: uuid.UUID,
        version_id_2: uuid.UUID
    ) -> dict:
        """
        Compare two versions and return differences.
        """
        v1 = self.get_version(version_id_1)
        v2 = self.get_version(version_id_2)
        
        if not v1 or not v2:
            raise ValueError("One or both versions not found")
        
        differences = {
            "metadata": {},
            "content": {},
            "skills_emphasized": {
                "only_in_v1": [],
                "only_in_v2": [],
                "common": []
            }
        }
        
        # Compare metadata
        for field in ['version_name', 'targeted_role_type', 'targeted_company']:
            val1 = getattr(v1, field)
            val2 = getattr(v2, field)
            if val1 != val2:
                differences["metadata"][field] = {"v1": val1, "v2": val2}
        
        # Compare skills emphasized
        skills1 = set(v1.key_skills_emphasized or [])
        skills2 = set(v2.key_skills_emphasized or [])
        differences["skills_emphasized"]["only_in_v1"] = list(skills1 - skills2)
        differences["skills_emphasized"]["only_in_v2"] = list(skills2 - skills1)
        differences["skills_emphasized"]["common"] = list(skills1 & skills2)
        
        # Compare content sections
        c1 = v1.content or {}
        c2 = v2.content or {}
        all_keys = set(c1.keys()) | set(c2.keys())
        
        for key in all_keys:
            if key not in c1:
                differences["content"][key] = {"status": "added_in_v2"}
            elif key not in c2:
                differences["content"][key] = {"status": "removed_in_v2"}
            elif c1[key] != c2[key]:
                differences["content"][key] = {"status": "modified"}
        
        return differences

    def restore_from_version(
        self,
        version_id: uuid.UUID
    ) -> ResumeProfile:
        """
        Restore a profile's content from a specific version.
        """
        version = self.get_version(version_id)
        if not version:
            raise ValueError("Version not found")
        
        profile = self.db.query(ResumeProfile).filter(
            ResumeProfile.profile_id == version.profile_id
        ).first()
        
        if not profile:
            raise ValueError("Profile not found")
        
        profile.content = version.content
        self.db.commit()
        self.db.refresh(profile)
        
        return profile
