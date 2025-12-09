"""
Fit Scorer - Calculate alignment between user profile and startups

Scoring weights:
- Skills alignment (25%): Your skills vs their tech stack/requirements
- Founder overlap (20%): Shared backgrounds with founders  
- Tag alignment (20%): Your interests vs their tags
- Mission match (15%): Your interests vs company mission
- Stage fit (10%): Your experience level vs company stage
- Role availability (10%): Do they have roles you want?
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass
import json


@dataclass
class FitBreakdown:
    """Breakdown of fit score components"""
    skills_alignment: Dict[str, Any]
    founder_overlap: Dict[str, Any]
    tag_alignment: Dict[str, Any]
    mission_match: Dict[str, Any]
    stage_fit: Dict[str, Any]
    role_availability: Dict[str, Any]
    total_score: int
    reasoning: str


class FitScorer:
    """
    Calculate fit scores between user profiles and startups.
    
    Higher score = better match for the user.
    """
    
    # Scoring weights (must sum to 1.0)
    WEIGHTS = {
        "skills_alignment": 0.25,
        "founder_overlap": 0.20,
        "tag_alignment": 0.20,
        "mission_match": 0.15,
        "stage_fit": 0.10,
        "role_availability": 0.10,
    }
    
    def __init__(self):
        pass
    
    def calculate_fit_score(
        self,
        user_profile: Dict[str, Any],
        user_preferences: Dict[str, Any],
        startup: Dict[str, Any],
        founders: List[Dict[str, Any]] = None,
        open_jobs: List[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Calculate overall fit score for a startup.
        
        Args:
            user_profile: User's resume/skills data
            user_preferences: User's tag and stage preferences
            startup: Startup data
            founders: List of founder data (optional)
            open_jobs: List of open jobs at startup (optional)
            
        Returns:
            Dict with total score, breakdown, and reasoning
        """
        founders = founders or []
        open_jobs = open_jobs or []
        
        # Calculate each component
        skills_result = self._calculate_skills_alignment(
            user_profile.get("skills", []),
            startup.get("tech_stack", [])
        )
        
        founder_result = self._calculate_founder_overlap(
            user_profile,
            founders
        )
        
        tag_result = self._calculate_tag_alignment(
            user_preferences.get("interested_tags", {}),
            startup.get("tags_array", []),
            user_preferences.get("expertise_tags", [])
        )
        
        mission_result = self._calculate_mission_match(
            user_preferences.get("interested_focus_areas", []),
            user_preferences.get("interested_industries", []),
            startup
        )
        
        stage_result = self._calculate_stage_fit(
            user_profile.get("years_experience", 5),
            startup.get("stage"),
            startup.get("team_size")
        )
        
        role_result = self._calculate_role_availability(
            user_preferences.get("target_roles", []),
            open_jobs
        )
        
        # Calculate weighted total
        total_score = int(
            skills_result["score"] * self.WEIGHTS["skills_alignment"] +
            founder_result["score"] * self.WEIGHTS["founder_overlap"] +
            tag_result["score"] * self.WEIGHTS["tag_alignment"] +
            mission_result["score"] * self.WEIGHTS["mission_match"] +
            stage_result["score"] * self.WEIGHTS["stage_fit"] +
            role_result["score"] * self.WEIGHTS["role_availability"]
        )
        
        # Generate reasoning
        reasoning = self._generate_reasoning(
            startup.get("name", "Unknown"),
            total_score,
            {
                "skills": skills_result,
                "founder": founder_result,
                "tags": tag_result,
                "mission": mission_result,
                "stage": stage_result,
                "roles": role_result
            }
        )
        
        return {
            "total_score": total_score,
            "breakdown": {
                "skills_alignment": skills_result,
                "founder_overlap": founder_result,
                "tag_alignment": tag_result,
                "mission_match": mission_result,
                "stage_fit": stage_result,
                "role_availability": role_result
            },
            "reasoning": reasoning,
            "weights_used": self.WEIGHTS
        }
    
    def _calculate_skills_alignment(
        self,
        user_skills: List[str],
        startup_tech_stack: List[str]
    ) -> Dict[str, Any]:
        """Calculate skills match between user and startup"""
        if not user_skills or not startup_tech_stack:
            return {
                "score": 50,  # Neutral if no data
                "matched": [],
                "missing": [],
                "reasoning": "Insufficient skill data"
            }
        
        # Normalize for comparison
        user_skills_lower = {s.lower() for s in user_skills}
        startup_skills_lower = {s.lower() for s in startup_tech_stack}
        
        matched = user_skills_lower.intersection(startup_skills_lower)
        missing = startup_skills_lower - user_skills_lower
        extra = user_skills_lower - startup_skills_lower
        
        # Calculate score
        if len(startup_skills_lower) == 0:
            match_ratio = 0.5
        else:
            match_ratio = len(matched) / len(startup_skills_lower)
        
        # Score: base 40 + up to 60 based on match ratio
        score = int(40 + (match_ratio * 60))
        
        # Bonus for having extra relevant skills
        if len(extra) > 0 and len(matched) > 0:
            score = min(100, score + 5)
        
        return {
            "score": score,
            "matched": list(matched),
            "missing": list(missing)[:5],  # Top 5 missing
            "match_ratio": round(match_ratio, 2),
            "reasoning": f"Matched {len(matched)}/{len(startup_skills_lower)} required skills"
        }
    
    def _calculate_founder_overlap(
        self,
        user_profile: Dict[str, Any],
        founders: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Calculate background overlap with founders"""
        if not founders:
            return {
                "score": 50,
                "overlaps": [],
                "reasoning": "No founder data available"
            }
        
        overlaps = []
        max_overlap_score = 0
        best_founder = None
        
        user_companies = set()
        user_schools = set()
        user_skills = set()
        
        # Extract user background
        for exp in user_profile.get("work_experience", []):
            if isinstance(exp, dict):
                company = exp.get("company", "").lower()
                if company:
                    user_companies.add(company)
        
        for edu in user_profile.get("education", []):
            if isinstance(edu, dict):
                school = edu.get("school", "").lower()
                if school:
                    user_schools.add(school)
        
        for skill in user_profile.get("skills", []):
            if isinstance(skill, str):
                user_skills.add(skill.lower())
        
        # Compare with each founder
        for founder in founders:
            founder_overlaps = []
            founder_score = 0
            
            # Check previous companies
            for prev in founder.get("previous_companies", []):
                if isinstance(prev, dict):
                    company = prev.get("company", "").lower()
                    if company in user_companies:
                        founder_overlaps.append(f"Both worked at {company}")
                        founder_score += 25
            
            # Check education
            for edu in founder.get("education", []):
                if isinstance(edu, dict):
                    school = edu.get("school", "").lower()
                    if school in user_schools:
                        founder_overlaps.append(f"Both attended {school}")
                        founder_score += 15
            
            # Check skills overlap
            founder_skills = set(s.lower() for s in founder.get("skills", []) if isinstance(s, str))
            skill_overlap = user_skills.intersection(founder_skills)
            if len(skill_overlap) >= 3:
                founder_overlaps.append(f"Shared skills: {', '.join(list(skill_overlap)[:3])}")
                founder_score += 20
            elif len(skill_overlap) >= 1:
                founder_score += 10
            
            if founder_score > max_overlap_score:
                max_overlap_score = founder_score
                best_founder = founder.get("name", "Unknown")
                overlaps = founder_overlaps
        
        # Convert to 0-100 scale
        score = min(100, 40 + max_overlap_score)
        
        return {
            "score": score,
            "overlaps": overlaps,
            "best_match_founder": best_founder,
            "reasoning": f"Found {len(overlaps)} background overlaps" if overlaps else "No direct overlaps found"
        }
    
    def _calculate_tag_alignment(
        self,
        interested_tags: Dict[str, List[str]],
        startup_tags: List[str],
        expertise_tags: List[str]
    ) -> Dict[str, Any]:
        """Calculate tag alignment with user preferences"""
        if not startup_tags:
            return {
                "score": 50,
                "matched_must_have": [],
                "matched_nice_to_have": [],
                "reasoning": "No startup tags available"
            }
        
        must_have = interested_tags.get("must_have", [])
        nice_to_have = interested_tags.get("nice_to_have", [])
        excluded = interested_tags.get("excluded", [])
        
        startup_tags_lower = {t.lower() for t in startup_tags}
        
        # Check for excluded tags (deal breaker)
        for tag in excluded:
            if tag.lower() in startup_tags_lower:
                return {
                    "score": 0,
                    "excluded_tag_found": tag,
                    "reasoning": f"Excluded tag found: {tag}"
                }
        
        score = 50  # Base score
        matched_must_have = []
        matched_nice_to_have = []
        matched_expertise = []
        
        # Check must-have tags
        for tag in must_have:
            if tag.lower() in startup_tags_lower:
                score += 15
                matched_must_have.append(tag)
            else:
                score -= 5  # Penalty for missing must-have
        
        # Check nice-to-have tags
        for tag in nice_to_have:
            if tag.lower() in startup_tags_lower:
                score += 8
                matched_nice_to_have.append(tag)
        
        # Check expertise alignment
        for tag in expertise_tags:
            if tag.lower() in startup_tags_lower:
                score += 5
                matched_expertise.append(tag)
        
        score = max(0, min(100, score))
        
        return {
            "score": score,
            "matched_must_have": matched_must_have,
            "matched_nice_to_have": matched_nice_to_have,
            "matched_expertise": matched_expertise,
            "reasoning": f"Matched {len(matched_must_have)} must-have, {len(matched_nice_to_have)} nice-to-have tags"
        }
    
    def _calculate_mission_match(
        self,
        interested_focus_areas: List[str],
        interested_industries: List[str],
        startup: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Calculate mission/focus alignment"""
        startup_focus = startup.get("focus_areas", []) or []
        startup_industries = startup.get("industries", []) or []
        
        focus_lower = {f.lower() for f in startup_focus}
        industries_lower = {i.lower() for i in startup_industries}
        
        matched_focus = []
        matched_industries = []
        
        for focus in interested_focus_areas:
            if focus.lower() in focus_lower:
                matched_focus.append(focus)
        
        for industry in interested_industries:
            if industry.lower() in industries_lower:
                matched_industries.append(industry)
        
        # Calculate score
        score = 40  # Base
        
        if matched_focus:
            score += min(30, len(matched_focus) * 15)
        
        if matched_industries:
            score += min(30, len(matched_industries) * 15)
        
        score = min(100, score)
        
        return {
            "score": score,
            "matched_focus_areas": matched_focus,
            "matched_industries": matched_industries,
            "reasoning": f"Aligned with {len(matched_focus)} focus areas, {len(matched_industries)} industries"
        }
    
    def _calculate_stage_fit(
        self,
        years_experience: int,
        company_stage: str,
        team_size: int
    ) -> Dict[str, Any]:
        """Calculate if user's experience level fits company stage"""
        
        # Experience level mapping
        if years_experience <= 2:
            user_level = "junior"
        elif years_experience <= 5:
            user_level = "mid"
        elif years_experience <= 10:
            user_level = "senior"
        else:
            user_level = "staff"
        
        # Stage -> ideal experience mapping
        stage_experience_fit = {
            "pre_seed": ["junior", "mid"],
            "seed": ["mid", "senior"],
            "series_a": ["mid", "senior", "staff"],
            "series_b": ["senior", "staff"],
            "series_c": ["senior", "staff"],
            "growth": ["staff"],
        }
        
        ideal_levels = stage_experience_fit.get(company_stage, ["mid", "senior"])
        
        if user_level in ideal_levels:
            score = 90
            fit_type = "ideal"
        elif user_level in ["mid", "senior"]:  # Flexible levels
            score = 70
            fit_type = "good"
        else:
            score = 50
            fit_type = "possible"
        
        return {
            "score": score,
            "user_level": user_level,
            "company_stage": company_stage,
            "team_size": team_size,
            "fit_type": fit_type,
            "reasoning": f"{fit_type.capitalize()} fit: {user_level} level for {company_stage} stage"
        }
    
    def _calculate_role_availability(
        self,
        target_roles: List[str],
        open_jobs: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Calculate if startup has relevant open roles"""
        if not open_jobs:
            return {
                "score": 50,
                "matching_roles": [],
                "reasoning": "No job data available"
            }
        
        if not target_roles:
            return {
                "score": 60,
                "matching_roles": [],
                "reasoning": "No target roles specified"
            }
        
        target_roles_lower = {r.lower() for r in target_roles}
        matching_roles = []
        
        for job in open_jobs:
            title = job.get("title", "").lower()
            for target in target_roles_lower:
                # Fuzzy match - check if target is in title or vice versa
                if target in title or any(word in title for word in target.split()):
                    matching_roles.append(job.get("title", "Unknown"))
                    break
        
        if len(matching_roles) >= 3:
            score = 100
        elif len(matching_roles) >= 2:
            score = 85
        elif len(matching_roles) >= 1:
            score = 70
        else:
            score = 40
        
        return {
            "score": score,
            "matching_roles": matching_roles[:5],
            "total_open_roles": len(open_jobs),
            "reasoning": f"Found {len(matching_roles)} matching roles out of {len(open_jobs)} open"
        }
    
    def _generate_reasoning(
        self,
        startup_name: str,
        total_score: int,
        breakdown: Dict[str, Dict]
    ) -> str:
        """Generate human-readable reasoning for the fit score"""
        
        # Determine overall fit level
        if total_score >= 85:
            fit_level = "Excellent fit"
        elif total_score >= 70:
            fit_level = "Strong fit"
        elif total_score >= 55:
            fit_level = "Good fit"
        elif total_score >= 40:
            fit_level = "Moderate fit"
        else:
            fit_level = "Weak fit"
        
        # Find top strengths
        strengths = []
        for category, data in breakdown.items():
            if data.get("score", 0) >= 80:
                strengths.append(category.replace("_", " "))
        
        # Find areas for improvement
        improvements = []
        for category, data in breakdown.items():
            if data.get("score", 0) < 50:
                improvements.append(category.replace("_", " "))
        
        parts = [f"{fit_level} for {startup_name} (score: {total_score})."]
        
        if strengths:
            parts.append(f"Strengths: {', '.join(strengths)}.")
        
        if improvements:
            parts.append(f"Gaps: {', '.join(improvements)}.")
        
        return " ".join(parts)


# Convenience function for quick scoring
def quick_fit_score(
    user_skills: List[str],
    startup_tech_stack: List[str],
    user_tags: List[str],
    startup_tags: List[str]
) -> int:
    """Quick fit score based on skills and tags only"""
    scorer = FitScorer()
    
    skills_result = scorer._calculate_skills_alignment(user_skills, startup_tech_stack)
    tag_result = scorer._calculate_tag_alignment(
        {"must_have": [], "nice_to_have": user_tags, "excluded": []},
        startup_tags,
        user_skills
    )
    
    return int(skills_result["score"] * 0.6 + tag_result["score"] * 0.4)
