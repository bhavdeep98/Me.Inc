"""
Traction Scorer - Evaluate startup traction signals

Assigns a score (0-100) based on signals that indicate product-market fit
and real customer traction.
"""

from typing import Dict, Any, Optional, List
from dataclasses import dataclass


@dataclass
class TractionSignal:
    """A single traction signal with its value and source"""
    name: str
    value: Any
    score_contribution: int
    source: str
    confidence: float = 1.0


class TractionScorer:
    """
    Calculate traction scores for startups based on various signals.
    
    Scoring weights:
    - Follow-on funding: +20 (strong VC validation)
    - Customer logos: +15 (proven sales)
    - Active hiring: +15 (growth mode)
    - G2/Capterra presence: +10 (real users)
    - Recent press: +10 (visibility)
    - Team growth: +10 (scaling)
    - GitHub activity: +10 (for dev tools)
    - Social following: +10 (community)
    """
    
    # Signal weights
    SIGNAL_WEIGHTS = {
        "follow_on_funding": 20,
        "customer_logos": 15,
        "active_hiring": 15,
        "review_presence": 10,
        "recent_press": 10,
        "team_growth": 10,
        "github_activity": 10,
        "social_following": 10,
    }
    
    # Minimum score to pass traction filter (configurable)
    MIN_TRACTION_SCORE = 40
    
    def __init__(self, min_score: int = 40):
        self.min_score = min_score
    
    def calculate_traction_score(
        self,
        signals: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Calculate overall traction score from signals.
        
        Args:
            signals: Dict with various traction signals
            
        Returns:
            Dict with score, breakdown, and reasoning
        """
        total_score = 0
        breakdown = []
        
        # 1. Follow-on funding (raised more after initial round)
        if signals.get("has_follow_on_funding"):
            score = self._score_follow_on_funding(signals)
            total_score += score
            breakdown.append({
                "signal": "follow_on_funding",
                "score": score,
                "max": self.SIGNAL_WEIGHTS["follow_on_funding"],
                "detail": f"Raised follow-on: ${signals.get('total_funding', 0):,}"
            })
        
        # 2. Customer logos
        customer_logos = signals.get("customer_logos", [])
        if customer_logos:
            score = self._score_customer_logos(customer_logos)
            total_score += score
            breakdown.append({
                "signal": "customer_logos",
                "score": score,
                "max": self.SIGNAL_WEIGHTS["customer_logos"],
                "detail": f"{len(customer_logos)} notable customers"
            })
        
        # 3. Active hiring
        hiring_count = signals.get("hiring_roles_count", 0)
        if hiring_count > 0:
            score = self._score_active_hiring(hiring_count)
            total_score += score
            breakdown.append({
                "signal": "active_hiring",
                "score": score,
                "max": self.SIGNAL_WEIGHTS["active_hiring"],
                "detail": f"{hiring_count} open roles"
            })
        
        # 4. Review presence (G2, Capterra, etc.)
        review_data = signals.get("review_presence", {})
        if review_data:
            score = self._score_review_presence(review_data)
            total_score += score
            breakdown.append({
                "signal": "review_presence",
                "score": score,
                "max": self.SIGNAL_WEIGHTS["review_presence"],
                "detail": f"Rating: {review_data.get('rating', 'N/A')}"
            })
        
        # 5. Recent press
        press_mentions = signals.get("press_mentions", [])
        if press_mentions:
            score = self._score_recent_press(press_mentions)
            total_score += score
            breakdown.append({
                "signal": "recent_press",
                "score": score,
                "max": self.SIGNAL_WEIGHTS["recent_press"],
                "detail": f"{len(press_mentions)} press mentions"
            })
        
        # 6. Team growth
        team_growth = signals.get("team_growth_percent", 0)
        if team_growth > 0:
            score = self._score_team_growth(team_growth)
            total_score += score
            breakdown.append({
                "signal": "team_growth",
                "score": score,
                "max": self.SIGNAL_WEIGHTS["team_growth"],
                "detail": f"{team_growth}% team growth"
            })
        
        # 7. GitHub activity (for dev tools)
        github_stars = signals.get("github_stars", 0)
        if github_stars > 0:
            score = self._score_github_activity(github_stars)
            total_score += score
            breakdown.append({
                "signal": "github_activity",
                "score": score,
                "max": self.SIGNAL_WEIGHTS["github_activity"],
                "detail": f"{github_stars:,} GitHub stars"
            })
        
        # 8. Social following
        social_following = signals.get("twitter_followers", 0)
        if social_following > 0:
            score = self._score_social_following(social_following)
            total_score += score
            breakdown.append({
                "signal": "social_following",
                "score": score,
                "max": self.SIGNAL_WEIGHTS["social_following"],
                "detail": f"{social_following:,} Twitter followers"
            })
        
        # Cap at 100
        total_score = min(100, total_score)
        
        # Generate reasoning
        reasoning = self._generate_reasoning(total_score, breakdown)
        
        return {
            "score": total_score,
            "passes_threshold": total_score >= self.min_score,
            "breakdown": breakdown,
            "reasoning": reasoning,
            "signals_found": len(breakdown),
            "signals_missing": self._get_missing_signals(signals)
        }
    
    def _score_follow_on_funding(self, signals: Dict) -> int:
        """Score based on follow-on funding signals"""
        max_score = self.SIGNAL_WEIGHTS["follow_on_funding"]
        
        total_funding = signals.get("total_funding", 0)
        rounds_count = signals.get("funding_rounds_count", 1)
        
        if rounds_count >= 3:
            return max_score
        elif rounds_count == 2:
            return int(max_score * 0.8)
        elif total_funding > 5_000_000:
            return int(max_score * 0.6)
        elif total_funding > 1_000_000:
            return int(max_score * 0.4)
        else:
            return int(max_score * 0.2)
    
    def _score_customer_logos(self, logos: List[str]) -> int:
        """Score based on customer logos"""
        max_score = self.SIGNAL_WEIGHTS["customer_logos"]
        
        # More logos = more traction
        count = len(logos)
        if count >= 10:
            return max_score
        elif count >= 5:
            return int(max_score * 0.8)
        elif count >= 3:
            return int(max_score * 0.6)
        elif count >= 1:
            return int(max_score * 0.4)
        return 0
    
    def _score_active_hiring(self, count: int) -> int:
        """Score based on number of open roles"""
        max_score = self.SIGNAL_WEIGHTS["active_hiring"]
        
        if count >= 20:
            return max_score
        elif count >= 10:
            return int(max_score * 0.8)
        elif count >= 5:
            return int(max_score * 0.6)
        elif count >= 2:
            return int(max_score * 0.4)
        elif count >= 1:
            return int(max_score * 0.2)
        return 0
    
    def _score_review_presence(self, review_data: Dict) -> int:
        """Score based on G2/Capterra presence"""
        max_score = self.SIGNAL_WEIGHTS["review_presence"]
        
        rating = review_data.get("rating", 0)
        reviews_count = review_data.get("reviews_count", 0)
        
        # Rating component (0-5 scale)
        rating_score = (rating / 5) * (max_score * 0.5)
        
        # Review count component
        if reviews_count >= 100:
            count_score = max_score * 0.5
        elif reviews_count >= 50:
            count_score = max_score * 0.4
        elif reviews_count >= 20:
            count_score = max_score * 0.3
        elif reviews_count >= 5:
            count_score = max_score * 0.2
        else:
            count_score = max_score * 0.1
        
        return int(rating_score + count_score)
    
    def _score_recent_press(self, mentions: List[str]) -> int:
        """Score based on press coverage"""
        max_score = self.SIGNAL_WEIGHTS["recent_press"]
        
        count = len(mentions)
        if count >= 5:
            return max_score
        elif count >= 3:
            return int(max_score * 0.7)
        elif count >= 1:
            return int(max_score * 0.4)
        return 0
    
    def _score_team_growth(self, growth_percent: int) -> int:
        """Score based on team growth percentage"""
        max_score = self.SIGNAL_WEIGHTS["team_growth"]
        
        if growth_percent >= 100:
            return max_score
        elif growth_percent >= 50:
            return int(max_score * 0.8)
        elif growth_percent >= 25:
            return int(max_score * 0.6)
        elif growth_percent >= 10:
            return int(max_score * 0.4)
        return int(max_score * 0.2)
    
    def _score_github_activity(self, stars: int) -> int:
        """Score based on GitHub stars"""
        max_score = self.SIGNAL_WEIGHTS["github_activity"]
        
        if stars >= 10000:
            return max_score
        elif stars >= 5000:
            return int(max_score * 0.8)
        elif stars >= 1000:
            return int(max_score * 0.6)
        elif stars >= 500:
            return int(max_score * 0.4)
        elif stars >= 100:
            return int(max_score * 0.2)
        return 0
    
    def _score_social_following(self, followers: int) -> int:
        """Score based on Twitter followers"""
        max_score = self.SIGNAL_WEIGHTS["social_following"]
        
        if followers >= 50000:
            return max_score
        elif followers >= 20000:
            return int(max_score * 0.8)
        elif followers >= 10000:
            return int(max_score * 0.6)
        elif followers >= 5000:
            return int(max_score * 0.4)
        elif followers >= 1000:
            return int(max_score * 0.2)
        return 0
    
    def _generate_reasoning(self, score: int, breakdown: List[Dict]) -> str:
        """Generate human-readable reasoning for the score"""
        if score >= 80:
            strength = "Strong traction"
        elif score >= 60:
            strength = "Good traction"
        elif score >= 40:
            strength = "Moderate traction"
        elif score >= 20:
            strength = "Early traction"
        else:
            strength = "Limited traction signals"
        
        top_signals = sorted(breakdown, key=lambda x: x["score"], reverse=True)[:3]
        signal_details = [s["detail"] for s in top_signals]
        
        return f"{strength} (score: {score}). Key signals: {'; '.join(signal_details)}"
    
    def _get_missing_signals(self, signals: Dict) -> List[str]:
        """Identify which signals are missing"""
        missing = []
        
        signal_checks = {
            "follow_on_funding": "has_follow_on_funding",
            "customer_logos": "customer_logos",
            "active_hiring": "hiring_roles_count",
            "review_presence": "review_presence",
            "recent_press": "press_mentions",
            "team_growth": "team_growth_percent",
            "github_activity": "github_stars",
            "social_following": "twitter_followers",
        }
        
        for signal_name, key in signal_checks.items():
            value = signals.get(key)
            if not value or (isinstance(value, (list, dict)) and len(value) == 0):
                missing.append(signal_name)
        
        return missing
