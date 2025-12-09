"""
Tag Taxonomy for Startup Classification

Provides canonical tags for:
- Technology (what they build with)
- Focus Area (what problem domain)
- Industry (who they serve)
- Business Model (how they sell)
"""

from sqlalchemy.orm import Session
from app.models import StartupTag
from typing import Dict, List, Optional
import uuid


# =============================================================================
# TAG DEFINITIONS
# =============================================================================

TAG_TAXONOMY: Dict[str, List[Dict]] = {
    "technology": [
        {"name": "AI/ML", "description": "Artificial Intelligence and Machine Learning"},
        {"name": "LLMs", "description": "Large Language Models", "parent": "AI/ML"},
        {"name": "Computer Vision", "description": "Image and video analysis", "parent": "AI/ML"},
        {"name": "NLP", "description": "Natural Language Processing", "parent": "AI/ML"},
        {"name": "Generative AI", "description": "AI that creates content", "parent": "AI/ML"},
        {"name": "MLOps", "description": "ML Operations and infrastructure", "parent": "AI/ML"},
        {"name": "Blockchain", "description": "Distributed ledger technology"},
        {"name": "Web3", "description": "Decentralized web technologies", "parent": "Blockchain"},
        {"name": "Crypto", "description": "Cryptocurrency", "parent": "Blockchain"},
        {"name": "IoT", "description": "Internet of Things"},
        {"name": "AR/VR", "description": "Augmented and Virtual Reality"},
        {"name": "Robotics", "description": "Robotics and automation"},
        {"name": "Hardware", "description": "Physical hardware products"},
        {"name": "Cloud Native", "description": "Cloud-native architecture"},
        {"name": "Edge Computing", "description": "Computing at the edge"},
    ],
    
    "focus_area": [
        {"name": "Developer Tools", "description": "Tools for software developers"},
        {"name": "Infrastructure", "description": "Cloud and computing infrastructure"},
        {"name": "DevOps", "description": "Development operations and CI/CD"},
        {"name": "Platform Engineering", "description": "Internal developer platforms", "parent": "DevOps"},
        {"name": "Security", "description": "Cybersecurity and data protection"},
        {"name": "Identity", "description": "Identity and access management", "parent": "Security"},
        {"name": "Compliance", "description": "Regulatory compliance", "parent": "Security"},
        {"name": "Data/Analytics", "description": "Data processing and business intelligence"},
        {"name": "Data Engineering", "description": "Data pipelines and ETL", "parent": "Data/Analytics"},
        {"name": "Business Intelligence", "description": "BI and dashboards", "parent": "Data/Analytics"},
        {"name": "Observability", "description": "Monitoring, logging, and tracing"},
        {"name": "API/Integration", "description": "API management and system integration"},
        {"name": "Productivity", "description": "Workflow and productivity tools"},
        {"name": "Collaboration", "description": "Team collaboration tools"},
        {"name": "Communication", "description": "Communication platforms"},
        {"name": "Automation", "description": "Process automation"},
        {"name": "No-Code/Low-Code", "description": "Visual development platforms"},
        {"name": "Testing/QA", "description": "Testing and quality assurance"},
        {"name": "Documentation", "description": "Documentation tools"},
        {"name": "Search", "description": "Search technology"},
        {"name": "Databases", "description": "Database technology"},
        {"name": "Payments", "description": "Payment processing"},
        {"name": "Billing", "description": "Billing and subscription management", "parent": "Payments"},
    ],
    
    "industry": [
        {"name": "Fintech", "description": "Financial technology"},
        {"name": "Banking", "description": "Banking services", "parent": "Fintech"},
        {"name": "Insurance", "description": "Insurance technology", "parent": "Fintech"},
        {"name": "Wealth Management", "description": "Investment and wealth", "parent": "Fintech"},
        {"name": "Healthtech", "description": "Healthcare technology"},
        {"name": "Digital Health", "description": "Digital health solutions", "parent": "Healthtech"},
        {"name": "Biotech", "description": "Biotechnology", "parent": "Healthtech"},
        {"name": "Edtech", "description": "Education technology"},
        {"name": "Climate", "description": "Climate and sustainability"},
        {"name": "Clean Energy", "description": "Renewable energy", "parent": "Climate"},
        {"name": "E-commerce", "description": "Online retail and commerce"},
        {"name": "Retail Tech", "description": "Retail technology", "parent": "E-commerce"},
        {"name": "Logistics", "description": "Logistics and supply chain"},
        {"name": "Proptech", "description": "Property technology"},
        {"name": "Legaltech", "description": "Legal technology"},
        {"name": "HR Tech", "description": "Human resources technology"},
        {"name": "Recruiting", "description": "Recruitment technology", "parent": "HR Tech"},
        {"name": "Gaming", "description": "Gaming industry"},
        {"name": "Media/Entertainment", "description": "Media and entertainment"},
        {"name": "Travel", "description": "Travel and hospitality"},
        {"name": "Food Tech", "description": "Food and agriculture technology"},
        {"name": "Construction", "description": "Construction technology"},
        {"name": "Manufacturing", "description": "Manufacturing technology"},
        {"name": "Government", "description": "Government and public sector"},
        {"name": "Defense", "description": "Defense technology"},
        {"name": "Space", "description": "Space technology"},
    ],
    
    "business_model": [
        {"name": "B2B SaaS", "description": "Business-to-business software"},
        {"name": "Enterprise", "description": "Enterprise sales motion"},
        {"name": "SMB", "description": "Small and medium business focus"},
        {"name": "B2C", "description": "Business-to-consumer"},
        {"name": "B2B2C", "description": "Business-to-business-to-consumer"},
        {"name": "Marketplace", "description": "Two-sided marketplace"},
        {"name": "Platform", "description": "Platform business model"},
        {"name": "API-first", "description": "API as primary product"},
        {"name": "PLG", "description": "Product-led growth"},
        {"name": "Open Source", "description": "Open source business model"},
        {"name": "Open Core", "description": "Open core model", "parent": "Open Source"},
        {"name": "Freemium", "description": "Free tier with paid upgrades"},
        {"name": "Usage-based", "description": "Usage-based pricing"},
        {"name": "Subscription", "description": "Subscription model"},
        {"name": "Transactional", "description": "Per-transaction pricing"},
    ],
}


class TagTaxonomy:
    """Manage the tag taxonomy for startup classification"""
    
    def __init__(self, db: Session):
        self.db = db
        self._tag_cache: Dict[str, StartupTag] = {}
    
    def get_all_tags(self) -> List[StartupTag]:
        """Get all tags from database"""
        return self.db.query(StartupTag).all()
    
    def get_tags_by_category(self, category: str) -> List[StartupTag]:
        """Get tags filtered by category"""
        return self.db.query(StartupTag).filter(
            StartupTag.tag_category == category
        ).all()
    
    def get_tag_by_name(self, name: str) -> Optional[StartupTag]:
        """Get a tag by its name"""
        if name in self._tag_cache:
            return self._tag_cache[name]
        
        tag = self.db.query(StartupTag).filter(
            StartupTag.tag_name == name
        ).first()
        
        if tag:
            self._tag_cache[name] = tag
        
        return tag
    
    def search_tags(self, query: str) -> List[StartupTag]:
        """Search tags by name (case-insensitive partial match)"""
        return self.db.query(StartupTag).filter(
            StartupTag.tag_name.ilike(f"%{query}%")
        ).all()
    
    def get_taxonomy_tree(self) -> Dict[str, List[Dict]]:
        """Get the full taxonomy as a tree structure"""
        tags = self.get_all_tags()
        
        tree = {}
        for tag in tags:
            category = tag.tag_category
            if category not in tree:
                tree[category] = []
            
            tree[category].append({
                "tag_id": str(tag.tag_id),
                "name": tag.tag_name,
                "description": tag.description,
                "parent_tag_id": str(tag.parent_tag_id) if tag.parent_tag_id else None
            })
        
        return tree
    
    def validate_tags(self, tag_names: List[str]) -> Dict[str, bool]:
        """Validate a list of tag names, return which are valid"""
        result = {}
        for name in tag_names:
            tag = self.get_tag_by_name(name)
            result[name] = tag is not None
        return result


def seed_tags(db: Session) -> Dict[str, int]:
    """
    Seed the database with the tag taxonomy.
    Returns count of tags created per category.
    """
    counts = {}
    tag_id_map: Dict[str, uuid.UUID] = {}
    
    # First pass: create all tags without parents
    for category, tags in TAG_TAXONOMY.items():
        count = 0
        for tag_def in tags:
            # Check if tag already exists
            existing = db.query(StartupTag).filter(
                StartupTag.tag_name == tag_def["name"]
            ).first()
            
            if not existing:
                tag = StartupTag(
                    tag_name=tag_def["name"],
                    tag_category=category,
                    description=tag_def.get("description"),
                    parent_tag_id=None  # Set later
                )
                db.add(tag)
                db.flush()  # Get the ID
                tag_id_map[tag_def["name"]] = tag.tag_id
                count += 1
            else:
                tag_id_map[tag_def["name"]] = existing.tag_id
        
        counts[category] = count
    
    # Second pass: set parent relationships
    for category, tags in TAG_TAXONOMY.items():
        for tag_def in tags:
            if "parent" in tag_def:
                parent_name = tag_def["parent"]
                if parent_name in tag_id_map:
                    tag = db.query(StartupTag).filter(
                        StartupTag.tag_name == tag_def["name"]
                    ).first()
                    if tag:
                        tag.parent_tag_id = tag_id_map[parent_name]
    
    db.commit()
    return counts


def get_suggested_tags_for_description(description: str) -> List[str]:
    """
    Simple keyword-based tag suggestion from description.
    For production, use LLM-based inference.
    """
    description_lower = description.lower()
    suggested = []
    
    # Keyword mappings
    keyword_tags = {
        "ai": ["AI/ML"],
        "machine learning": ["AI/ML"],
        "ml": ["AI/ML"],
        "llm": ["LLMs", "AI/ML"],
        "gpt": ["LLMs", "AI/ML", "Generative AI"],
        "chatgpt": ["LLMs", "AI/ML"],
        "language model": ["LLMs", "AI/ML"],
        "developer": ["Developer Tools"],
        "api": ["API/Integration"],
        "devops": ["DevOps"],
        "infrastructure": ["Infrastructure"],
        "cloud": ["Infrastructure", "Cloud Native"],
        "security": ["Security"],
        "data": ["Data/Analytics"],
        "analytics": ["Data/Analytics"],
        "fintech": ["Fintech"],
        "finance": ["Fintech"],
        "health": ["Healthtech"],
        "medical": ["Healthtech"],
        "education": ["Edtech"],
        "learning": ["Edtech"],
        "climate": ["Climate"],
        "sustainability": ["Climate"],
        "saas": ["B2B SaaS"],
        "enterprise": ["Enterprise"],
        "open source": ["Open Source"],
        "b2b": ["B2B SaaS"],
        "marketplace": ["Marketplace"],
        "platform": ["Platform"],
    }
    
    for keyword, tags in keyword_tags.items():
        if keyword in description_lower:
            suggested.extend(tags)
    
    # Remove duplicates while preserving order
    seen = set()
    unique_tags = []
    for tag in suggested:
        if tag not in seen:
            seen.add(tag)
            unique_tags.append(tag)
    
    return unique_tags
