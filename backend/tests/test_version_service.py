"""
Tests for Resume Version Management Service
"""

import pytest
from unittest.mock import Mock, MagicMock
from uuid import uuid4
from datetime import datetime

from app.services.version_service import VersionService
from app.models import ResumeVersion, ResumeProfile


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    return Mock()


@pytest.fixture
def version_service(mock_db):
    """Create a VersionService with mock database."""
    return VersionService(mock_db)


@pytest.fixture
def sample_profile():
    """Create a sample resume profile."""
    profile = Mock(spec=ResumeProfile)
    profile.profile_id = uuid4()
    profile.profile_name = "Test Profile"
    profile.content = {
        "basics": {"name": "John Doe", "email": "john@example.com"},
        "work_experience": [
            {"company": "TechCorp", "role": "Engineer"}
        ],
        "skills": {"languages": ["Python", "Go"]}
    }
    return profile


@pytest.fixture
def sample_version(sample_profile):
    """Create a sample resume version."""
    version = Mock(spec=ResumeVersion)
    version.version_id = uuid4()
    version.profile_id = sample_profile.profile_id
    version.version_name = "Master Profile"
    version.version_number = 1
    version.description = "Base version"
    version.targeted_role_type = None
    version.targeted_company = None
    version.content = sample_profile.content
    version.key_skills_emphasized = ["Python", "Go"]
    version.sections_modified = []
    version.performance_metrics = {"views": 0, "applications": 0, "interviews": 0, "offers": 0}
    version.is_active = True
    version.is_master = True
    version.created_at = datetime.now()
    version.updated_at = datetime.now()
    return version


class TestVersionCreation:
    """Tests for creating resume versions."""

    def test_create_version_from_profile(self, version_service, mock_db, sample_profile):
        """Test creating a new version from a profile."""
        # Setup
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            sample_profile,  # Profile query
            None  # No existing versions
        ]
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
        
        # Execute
        version = version_service.create_version(
            profile_id=sample_profile.profile_id,
            version_name="Backend Engineer v1",
            description="Tailored for backend roles",
            targeted_role_type="Backend Engineer"
        )
        
        # Verify
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()

    def test_create_version_increments_version_number(self, version_service, mock_db, sample_profile, sample_version):
        """Test that version numbers increment correctly."""
        # Setup
        sample_version.version_number = 3
        mock_db.query.return_value.filter.return_value.first.return_value = sample_profile
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = sample_version
        
        # Execute
        version_service.create_version(
            profile_id=sample_profile.profile_id,
            version_name="New Version"
        )
        
        # Verify the added version has incremented number
        added_version = mock_db.add.call_args[0][0]
        assert added_version.version_number == 4

    def test_create_version_with_content_overrides(self, version_service, mock_db, sample_profile):
        """Test creating a version with custom content overrides."""
        # Setup
        mock_db.query.return_value.filter.return_value.first.return_value = sample_profile
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
        
        overrides = {
            "skills": {"languages": ["Python", "Go", "Rust"]},
            "meta": {"targeted_role": "Backend Engineer"}
        }
        
        # Execute
        version_service.create_version(
            profile_id=sample_profile.profile_id,
            version_name="Enhanced Skills",
            content_overrides=overrides
        )
        
        # Verify content was merged
        added_version = mock_db.add.call_args[0][0]
        assert "Rust" in added_version.content["skills"]["languages"]

    def test_create_version_profile_not_found(self, version_service, mock_db):
        """Test error when profile doesn't exist."""
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        with pytest.raises(ValueError, match="Profile not found"):
            version_service.create_version(
                profile_id=uuid4(),
                version_name="Test"
            )


class TestVersionRetrieval:
    """Tests for retrieving resume versions."""

    def test_get_version(self, version_service, mock_db, sample_version):
        """Test retrieving a specific version."""
        mock_db.query.return_value.filter.return_value.first.return_value = sample_version
        
        result = version_service.get_version(sample_version.version_id)
        
        assert result == sample_version

    def test_list_versions(self, version_service, mock_db, sample_profile, sample_version):
        """Test listing versions for a profile."""
        versions = [sample_version]
        mock_db.query.return_value.filter.return_value.filter.return_value.order_by.return_value.all.return_value = versions
        
        result = version_service.list_versions(sample_profile.profile_id)
        
        assert len(result) == 1

    def test_list_versions_include_inactive(self, version_service, mock_db, sample_profile):
        """Test listing versions including inactive ones."""
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []
        
        version_service.list_versions(sample_profile.profile_id, include_inactive=True)
        
        # Should not filter by is_active when include_inactive=True
        mock_db.query.return_value.filter.return_value.order_by.assert_called()


class TestVersionUpdate:
    """Tests for updating resume versions."""

    def test_update_version_metadata(self, version_service, mock_db, sample_version):
        """Test updating version metadata."""
        mock_db.query.return_value.filter.return_value.first.return_value = sample_version
        
        updates = {
            "version_name": "Updated Name",
            "targeted_role_type": "Senior Engineer"
        }
        
        result = version_service.update_version(sample_version.version_id, updates)
        
        mock_db.commit.assert_called_once()

    def test_update_version_not_found(self, version_service, mock_db):
        """Test error when version doesn't exist."""
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        with pytest.raises(ValueError, match="Version not found"):
            version_service.update_version(uuid4(), {"version_name": "New"})

    def test_update_content_tracks_modifications(self, version_service, mock_db, sample_version):
        """Test that content updates track modified sections."""
        sample_version.sections_modified = []
        mock_db.query.return_value.filter.return_value.first.return_value = sample_version
        
        version_service.update_content(
            sample_version.version_id,
            {"skills": {"languages": ["Python", "Go", "Rust"]}}
        )
        
        assert "skills" in sample_version.sections_modified


class TestVersionDeletion:
    """Tests for deleting resume versions."""

    def test_soft_delete_version(self, version_service, mock_db, sample_version):
        """Test soft deleting a version."""
        sample_version.is_master = False
        mock_db.query.return_value.filter.return_value.first.return_value = sample_version
        
        result = version_service.delete_version(sample_version.version_id)
        
        assert result is True
        assert sample_version.is_active is False
        mock_db.commit.assert_called_once()

    def test_hard_delete_version(self, version_service, mock_db, sample_version):
        """Test hard deleting a version."""
        sample_version.is_master = False
        mock_db.query.return_value.filter.return_value.first.return_value = sample_version
        
        version_service.delete_version(sample_version.version_id, hard_delete=True)
        
        mock_db.delete.assert_called_once_with(sample_version)

    def test_cannot_delete_master_version(self, version_service, mock_db, sample_version):
        """Test that master versions cannot be deleted."""
        sample_version.is_master = True
        mock_db.query.return_value.filter.return_value.first.return_value = sample_version
        
        with pytest.raises(ValueError, match="Cannot delete master version"):
            version_service.delete_version(sample_version.version_id)


class TestVersionDuplication:
    """Tests for duplicating resume versions."""

    def test_duplicate_version(self, version_service, mock_db, sample_version, sample_profile):
        """Test duplicating a version."""
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            sample_version,  # Source version
            sample_profile,  # Profile for new version
        ]
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = sample_version
        
        version_service.duplicate_version(
            sample_version.version_id,
            "Duplicated Version"
        )
        
        mock_db.add.assert_called_once()


class TestPerformanceTracking:
    """Tests for tracking version performance."""

    def test_track_views(self, version_service, mock_db, sample_version):
        """Test incrementing view count."""
        sample_version.performance_metrics = {"views": 5, "applications": 0, "interviews": 0, "offers": 0}
        mock_db.query.return_value.filter.return_value.first.return_value = sample_version
        
        result = version_service.track_performance(sample_version.version_id, "views")
        
        assert sample_version.performance_metrics["views"] == 6

    def test_track_applications(self, version_service, mock_db, sample_version):
        """Test incrementing application count."""
        sample_version.performance_metrics = {"views": 0, "applications": 2, "interviews": 0, "offers": 0}
        mock_db.query.return_value.filter.return_value.first.return_value = sample_version
        
        version_service.track_performance(sample_version.version_id, "applications", increment=1)
        
        assert sample_version.performance_metrics["applications"] == 3


class TestVersionComparison:
    """Tests for comparing resume versions."""

    def test_compare_versions(self, version_service, mock_db, sample_version):
        """Test comparing two versions."""
        version1 = Mock()
        version1.version_name = "Version 1"
        version1.targeted_role_type = "Backend"
        version1.targeted_company = None
        version1.key_skills_emphasized = ["Python", "Go"]
        version1.content = {"basics": {"name": "John"}}
        
        version2 = Mock()
        version2.version_name = "Version 2"
        version2.targeted_role_type = "Frontend"
        version2.targeted_company = "Google"
        version2.key_skills_emphasized = ["Python", "React"]
        version2.content = {"basics": {"name": "John"}, "skills": ["React"]}
        
        mock_db.query.return_value.filter.return_value.first.side_effect = [version1, version2]
        
        diff = version_service.compare_versions(uuid4(), uuid4())
        
        assert "targeted_role_type" in diff["metadata"]
        assert "Go" in diff["skills_emphasized"]["only_in_v1"]
        assert "React" in diff["skills_emphasized"]["only_in_v2"]


class TestMasterVersion:
    """Tests for master version management."""

    def test_create_master_version_new(self, version_service, mock_db, sample_profile):
        """Test creating a new master version."""
        mock_db.query.return_value.filter.return_value.filter.return_value.first.return_value = None
        mock_db.query.return_value.filter.return_value.first.return_value = sample_profile
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
        
        version_service.create_master_version(sample_profile.profile_id)
        
        added_version = mock_db.add.call_args[0][0]
        assert added_version.is_master is True

    def test_update_existing_master_version(self, version_service, mock_db, sample_profile, sample_version):
        """Test updating existing master version."""
        sample_version.is_master = True
        mock_db.query.return_value.filter.return_value.filter.return_value.first.return_value = sample_version
        mock_db.query.return_value.filter.return_value.first.return_value = sample_profile
        
        result = version_service.create_master_version(sample_profile.profile_id)
        
        # Should update existing, not create new
        mock_db.add.assert_not_called()
        assert result == sample_version


class TestVersionRestore:
    """Tests for restoring from versions."""

    def test_restore_from_version(self, version_service, mock_db, sample_version, sample_profile):
        """Test restoring profile from a version."""
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            sample_version,
            sample_profile
        ]
        
        result = version_service.restore_from_version(sample_version.version_id)
        
        assert sample_profile.content == sample_version.content
        mock_db.commit.assert_called_once()
