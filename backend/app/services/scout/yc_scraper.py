"""
YC Directory Scraper - Fetch startup data from Y Combinator

Data sources:
- YC Company Directory API (https://www.ycombinator.com/companies)
- YC Top Companies list

Extracts:
- Company info (name, description, batch, stage)
- Founders (names, LinkedIn)
- Tags and industries
"""

import httpx
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from dataclasses import dataclass
import re
import logging

from .tag_taxonomy import get_suggested_tags_for_description

logger = logging.getLogger(__name__)


@dataclass
class YCCompany:
    """Parsed YC company data"""
    name: str
    slug: str
    one_liner: str
    description: str
    batch: str
    status: str
    industries: List[str]
    tags: List[str]
    team_size: int
    website: str
    linkedin_url: str
    twitter_url: str
    founders: List[Dict[str, str]]
    is_hiring: bool
    location: str
    regions: List[str]


class YCScraper:
    """
    Scraper for Y Combinator company directory.
    
    Uses the public YC API to fetch company data.
    """
    
    # YC API endpoints
    BASE_URL = "https://www.ycombinator.com"
    COMPANIES_API = "https://45bwzj1sgc-dsn.algolia.net/1/indexes/*/queries"
    
    # Algolia credentials (public, used by YC website)
    ALGOLIA_APP_ID = "45BWZJ1SGC"
    ALGOLIA_API_KEY = "MjBjYjRiMzY0NzdhZWY0NjExY2NhZjYxMGIxYjc2MTAwNWFkNTkwNTc4NjgxYjU0YzFhYTY2ZGQ5OGY5NDMxZnJlc3RyaWN0SW5kaWNlcz0lNUIlMjJZQ0NvbXBhbnlfcHJvZHVjdGlvbiUyMiUyQyUyMllDQ29tcGFueV9CeV9MYXVuY2hfRGF0ZV9wcm9kdWN0aW9uJTIyJTVEJnRhZ0ZpbHRlcnM9JTVCJTIyeWNkY19wdWJsaWMlMjIlNUQmYW5hbHl0aWNzVGFncz0lNUIlMjJ5Y2RjJTIyJTVE"
    
    # YC batches (W = Winter, S = Summer)
    RECENT_BATCHES = ["W24", "S24", "W23", "S23", "W22", "S22", "W21", "S21"]
    
    # Stage mapping from YC status
    STATUS_TO_STAGE = {
        "Active": "seed",  # Default to seed for active YC companies
        "Public": "growth",
        "Acquired": "acquired",
        "Inactive": "inactive",
    }
    
    def __init__(self, batches: List[str] = None):
        """
        Initialize scraper.
        
        Args:
            batches: List of YC batches to scrape (e.g., ["W24", "S23"])
                    Defaults to recent batches if not specified
        """
        self.batches = batches or self.RECENT_BATCHES
        self.client = None
    
    async def __aenter__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            await self.client.aclose()
    
    async def fetch_companies(
        self,
        batch: str = None,
        industry: str = None,
        is_hiring: bool = None,
        page: int = 0,
        hits_per_page: int = 100
    ) -> Dict[str, Any]:
        """
        Fetch companies from YC directory.
        
        Args:
            batch: Filter by YC batch (e.g., "W24")
            industry: Filter by industry
            is_hiring: Filter by hiring status
            page: Page number (0-indexed)
            hits_per_page: Results per page
            
        Returns:
            Dict with companies and metadata
        """
        # Build filters
        filters = []
        
        if batch:
            filters.append(f"batch:{batch}")
        
        if is_hiring is not None:
            filters.append(f"isHiring:{str(is_hiring).lower()}")
        
        if industry:
            filters.append(f'industries:"{industry}"')
        
        # Build Algolia query
        query_params = {
            "requests": [
                {
                    "indexName": "YCCompany_production",
                    "params": f"hitsPerPage={hits_per_page}&page={page}&facetFilters={filters}&query="
                }
            ]
        }
        
        headers = {
            "x-algolia-api-key": self.ALGOLIA_API_KEY,
            "x-algolia-application-id": self.ALGOLIA_APP_ID,
            "Content-Type": "application/json"
        }
        
        try:
            response = await self.client.post(
                self.COMPANIES_API,
                json=query_params,
                headers=headers
            )
            response.raise_for_status()
            
            data = response.json()
            results = data.get("results", [{}])[0]
            
            return {
                "companies": results.get("hits", []),
                "total": results.get("nbHits", 0),
                "page": results.get("page", 0),
                "total_pages": results.get("nbPages", 0)
            }
            
        except Exception as e:
            logger.error(f"Error fetching YC companies: {e}")
            return {"companies": [], "total": 0, "error": str(e)}
    
    async def fetch_all_companies_for_batches(
        self,
        batches: List[str] = None,
        is_hiring: bool = None
    ) -> List[Dict[str, Any]]:
        """
        Fetch all companies for specified batches.
        
        Args:
            batches: List of batches to fetch
            is_hiring: Filter by hiring status
            
        Returns:
            List of company data dicts
        """
        batches = batches or self.batches
        all_companies = []
        
        for batch in batches:
            page = 0
            while True:
                result = await self.fetch_companies(
                    batch=batch,
                    is_hiring=is_hiring,
                    page=page,
                    hits_per_page=100
                )
                
                companies = result.get("companies", [])
                if not companies:
                    break
                
                all_companies.extend(companies)
                
                if page >= result.get("total_pages", 0) - 1:
                    break
                
                page += 1
                
                # Rate limiting
                await asyncio.sleep(0.5)
            
            logger.info(f"Fetched {len(all_companies)} companies from batch {batch}")
        
        return all_companies
    
    def parse_company(self, raw: Dict[str, Any]) -> YCCompany:
        """
        Parse raw API response into YCCompany.
        
        Args:
            raw: Raw company data from API
            
        Returns:
            Parsed YCCompany object
        """
        # Extract founders
        founders = []
        for founder in raw.get("founders", []):
            founders.append({
                "name": founder.get("full_name", ""),
                "role": founder.get("title", "Founder"),
                "linkedin_url": founder.get("linkedin_url", ""),
                "twitter_url": founder.get("twitter_url", ""),
            })
        
        # Parse team size
        team_size_str = raw.get("team_size", "")
        team_size = self._parse_team_size(team_size_str)
        
        # Extract industries and tags
        industries = raw.get("industries", [])
        tags = raw.get("tags", [])
        
        # Infer additional tags from description
        description = raw.get("long_description", "") or raw.get("one_liner", "")
        inferred_tags = get_suggested_tags_for_description(description)
        
        # Combine tags (without duplicates)
        all_tags = list(set(tags + inferred_tags))
        
        return YCCompany(
            name=raw.get("name", ""),
            slug=raw.get("slug", ""),
            one_liner=raw.get("one_liner", ""),
            description=raw.get("long_description", ""),
            batch=raw.get("batch", ""),
            status=raw.get("status", "Active"),
            industries=industries,
            tags=all_tags,
            team_size=team_size,
            website=raw.get("website", ""),
            linkedin_url=raw.get("linkedin_url", ""),
            twitter_url=raw.get("twitter_url", ""),
            founders=founders,
            is_hiring=raw.get("isHiring", False),
            location=raw.get("location", ""),
            regions=raw.get("regions", [])
        )
    
    def _parse_team_size(self, size_str: str) -> int:
        """Parse team size string into integer"""
        if not size_str:
            return 0
        
        # Handle ranges like "11-50", "1-10"
        match = re.search(r'(\d+)-(\d+)', size_str)
        if match:
            low, high = int(match.group(1)), int(match.group(2))
            return (low + high) // 2  # Return midpoint
        
        # Handle single numbers
        match = re.search(r'(\d+)', size_str)
        if match:
            return int(match.group(1))
        
        return 0
    
    def to_startup_dict(self, company: YCCompany) -> Dict[str, Any]:
        """
        Convert YCCompany to dict matching Startup model.
        
        Args:
            company: Parsed YCCompany
            
        Returns:
            Dict ready for Startup model
        """
        # Determine stage from batch and status
        stage = self._infer_stage(company)
        
        # Parse founded year from batch
        founded_year = self._batch_to_year(company.batch)
        
        return {
            "name": company.name,
            "website": company.website,
            "description": company.description,
            "one_liner": company.one_liner,
            "stage": stage,
            "founded_year": founded_year,
            "yc_batch": company.batch,
            "yc_status": company.status,
            "team_size": company.team_size,
            "team_size_range": self._team_size_to_range(company.team_size),
            "tags_array": company.tags,
            "industries": company.industries,
            "focus_areas": self._extract_focus_areas(company.tags),
            "tech_tags": self._extract_tech_tags(company.tags),
            "business_models": self._extract_business_models(company.tags),
            "hq_location": company.location,
            "locations": company.regions,
            "remote_policy": self._infer_remote_policy(company.location, company.regions),
            "linkedin_url": company.linkedin_url,
            "twitter_url": company.twitter_url,
            "is_actively_hiring": company.is_hiring,
            "source": "yc_directory",
            "external_id": company.slug,
            "last_enriched_at": datetime.utcnow(),
            "founders": company.founders,
        }
    
    def _infer_stage(self, company: YCCompany) -> str:
        """Infer funding stage from YC batch and status"""
        if company.status != "Active":
            return self.STATUS_TO_STAGE.get(company.status, "unknown")
        
        # Recent batches are typically seed stage
        # Older batches with larger teams likely raised more
        batch_year = self._batch_to_year(company.batch)
        current_year = datetime.now().year
        years_since_yc = current_year - batch_year if batch_year else 0
        
        if years_since_yc <= 1:
            return "seed"
        elif years_since_yc <= 2:
            if company.team_size >= 50:
                return "series_a"
            return "seed"
        elif years_since_yc <= 3:
            if company.team_size >= 100:
                return "series_b"
            elif company.team_size >= 30:
                return "series_a"
            return "seed"
        else:
            if company.team_size >= 200:
                return "series_c"
            elif company.team_size >= 100:
                return "series_b"
            elif company.team_size >= 50:
                return "series_a"
            return "seed"
    
    def _batch_to_year(self, batch: str) -> Optional[int]:
        """Convert YC batch to year (e.g., 'W24' -> 2024)"""
        if not batch or len(batch) < 2:
            return None
        
        try:
            year_suffix = int(batch[1:])
            if year_suffix >= 0 and year_suffix <= 30:
                return 2000 + year_suffix
            elif year_suffix >= 90:
                return 1900 + year_suffix
        except ValueError:
            pass
        
        return None
    
    def _team_size_to_range(self, size: int) -> str:
        """Convert team size to range string"""
        if size == 0:
            return "Unknown"
        elif size <= 10:
            return "1-10"
        elif size <= 50:
            return "11-50"
        elif size <= 100:
            return "51-100"
        elif size <= 250:
            return "101-250"
        elif size <= 500:
            return "251-500"
        else:
            return "500+"
    
    def _extract_focus_areas(self, tags: List[str]) -> List[str]:
        """Extract focus area tags"""
        focus_keywords = {
            "developer tools", "infrastructure", "devops", "security",
            "data", "analytics", "api", "observability", "productivity",
            "automation", "testing", "documentation", "payments"
        }
        
        return [
            tag for tag in tags
            if any(kw in tag.lower() for kw in focus_keywords)
        ]
    
    def _extract_tech_tags(self, tags: List[str]) -> List[str]:
        """Extract technology tags"""
        tech_keywords = {
            "ai", "ml", "machine learning", "llm", "blockchain",
            "crypto", "web3", "iot", "ar", "vr", "robotics"
        }
        
        return [
            tag for tag in tags
            if any(kw in tag.lower() for kw in tech_keywords)
        ]
    
    def _extract_business_models(self, tags: List[str]) -> List[str]:
        """Extract business model tags"""
        model_keywords = {
            "b2b", "b2c", "saas", "marketplace", "platform",
            "api", "open source", "enterprise"
        }
        
        return [
            tag for tag in tags
            if any(kw in tag.lower() for kw in model_keywords)
        ]
    
    def _infer_remote_policy(self, location: str, regions: List[str]) -> str:
        """Infer remote policy from location data"""
        location_lower = location.lower() if location else ""
        
        if "remote" in location_lower:
            return "remote_first"
        elif regions and len(regions) > 3:
            return "hybrid"
        else:
            return "onsite"


# Synchronous wrapper for non-async contexts
def fetch_yc_companies_sync(
    batches: List[str] = None,
    is_hiring: bool = None
) -> List[Dict[str, Any]]:
    """
    Synchronous wrapper to fetch YC companies.
    
    Args:
        batches: List of YC batches to fetch
        is_hiring: Filter by hiring status
        
    Returns:
        List of company dicts ready for Startup model
    """
    async def _fetch():
        async with YCScraper(batches) as scraper:
            raw_companies = await scraper.fetch_all_companies_for_batches(
                batches=batches,
                is_hiring=is_hiring
            )
            
            results = []
            for raw in raw_companies:
                company = scraper.parse_company(raw)
                startup_dict = scraper.to_startup_dict(company)
                results.append(startup_dict)
            
            return results
    
    return asyncio.run(_fetch())
