import dspy
from typing import List, Optional
import os
import ast

# 1. Define Signatures (The "Contract")

class CritiqueBulletPoint(dspy.Signature):
    """
    Analyze a resume bullet point using the STAR (Situation, Task, Action, Result) methodology.
    Identify missing components and vague language.
    """
    raw_text = dspy.InputField(desc="The user's original resume bullet point")
    domain = dspy.InputField(desc="The professional domain (e.g. 'Backend Engineering', 'Sales')")
    years_experience = dspy.InputField(desc="Years of experience of the candidate")
    
    missing_star_components = dspy.OutputField(desc="List of STAR components missing (e.g. ['Result', 'Action'])")
    weakness_explanation = dspy.OutputField(desc="Brief explanation of why the bullet point is weak")
    follow_up_question = dspy.OutputField(desc="A specific, probing question to get the missing details")


class RewriteBulletPoint(dspy.Signature):
    """
    Rewrite a resume bullet point to be high-impact, using strong action verbs and metrics.
    """
    original_text = dspy.InputField()
    context_answer = dspy.InputField(desc="User's answer to the follow-up question")
    domain = dspy.InputField()
    
    refined_bullet = dspy.OutputField(desc="The polished, high-impact bullet point")
    improvement_reason = dspy.OutputField(desc="Why this version is better")


class TailorResume(dspy.Signature):
    """
    Critically analyze the fit between a candidate's resume and a target company profile.
    Be honest about gaps and misalignments. Provide specific, actionable suggestions.
    """
    resume_summary = dspy.InputField(desc="Summary of the candidate's experience and skills")
    company_description = dspy.InputField(desc="Detailed company info: role, tech stack, culture, requirements, notes")
    founder_profile = dspy.InputField(desc="Bio and interests of the founder or hiring manager")
    
    fit_analysis = dspy.OutputField(desc="Critical analysis: strengths, weaknesses, gaps, and overall fit percentage")
    key_skills_to_highlight = dspy.OutputField(desc="List of candidate's skills that match company needs")
    missing_skills = dspy.OutputField(desc="Skills/experience the candidate lacks that the company wants")
    tailoring_suggestions = dspy.OutputField(desc="5 specific, actionable suggestions to improve resume fit")
    red_flags = dspy.OutputField(desc="Potential concerns or weaknesses that might hurt the application")


class DraftTailoredContent(dspy.Signature):
    """
    Draft a tailored professional summary and revise key bullet points to align with the target company/founder.
    """
    current_summary = dspy.InputField(desc="The candidate's current professional summary")
    experience_highlights = dspy.InputField(desc="Key bullet points from experience")
    target_company = dspy.InputField(desc="Target company name and description")
    founder_values = dspy.InputField(desc="Founder/Hiring Manager values and interests")
    key_skills = dspy.InputField(desc="Key skills identified for this role")
    
    revised_summary = dspy.OutputField(desc="A completely rewritten summary (3-4 sentences) that pitches the candidate specifically for this opportunity")
    revised_bullets = dspy.OutputField(desc="List of 2-3 key bullet points rewritten to emphasize the target values/skills. Format: [{'original': '...', 'revised': '...', 'reason': '...'}]")


# 2. Define the Module (The "Logic")

class GuideAgent(dspy.Module):
    def __init__(self):
        super().__init__()
        # In a real app, we'd add 'dspy.Retrieve(k=3)' here for RAG
        self.critique_prog = dspy.ChainOfThought(CritiqueBulletPoint)
        self.rewrite_prog = dspy.ChainOfThought(RewriteBulletPoint)
        self.tailor_prog = dspy.ChainOfThought(TailorResume)
        self.draft_prog = dspy.ChainOfThought(DraftTailoredContent)
    
    def forward(self, task_type: str, **kwargs):
        if task_type == "critique":
            return self.critique_prog(
                raw_text=kwargs["raw_text"],
                domain=kwargs["domain"],
                years_experience=str(kwargs["years_experience"])
            )
        elif task_type == "rewrite":
            return self.rewrite_prog(
                original_text=kwargs["original_text"],
                context_answer=kwargs["context_answer"],
                domain=kwargs["domain"]
            )
        elif task_type == "tailor":
            return self.tailor_prog(
                resume_summary=kwargs["resume_summary"],
                company_description=kwargs["company_description"],
                founder_profile=kwargs["founder_profile"]
            )
        elif task_type == "draft":
            return self.draft_prog(
                current_summary=kwargs["current_summary"],
                experience_highlights=kwargs["experience_highlights"],
                target_company=kwargs["target_company"],
                founder_values=kwargs["founder_values"],
                key_skills=kwargs["key_skills"]
            )

# 3. Service Wrapper

class GuideService:
    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found")
        
        # Configure DSPy to use GPT-4o
        lm = dspy.LM('openai/gpt-4o', api_key=api_key)
        dspy.settings.configure(lm=lm)
        
        self.agent = GuideAgent()
    
    def analyze_bullet(self, text: str, domain: str = "General", experience: int = 5) -> dict:
        """Analyze a bullet point and return critique."""
        pred = self.agent(
            task_type="critique", 
            raw_text=text, 
            domain=domain, 
            years_experience=experience
        )
        
        # DSPy may return missing_star_components as a string representation of a list
        # We need to convert it to an actual list
        missing = pred.missing_star_components
        if isinstance(missing, str):
            try:
                missing = ast.literal_eval(missing)
            except (ValueError, SyntaxError):
                # If parsing fails, wrap the string in a list
                missing = [missing] if missing else []
        
        # Ensure it's always a list
        if not isinstance(missing, list):
            missing = [missing] if missing else []
        
        return {
            "missing_components": missing,
            "critique": pred.weakness_explanation,
            "question": pred.follow_up_question
        }

    def refine_bullet(self, original: str, answer: str, domain: str = "General") -> dict:
        """Rewrite a bullet point based on user answers."""
        pred = self.agent(
            task_type="rewrite",
            original_text=original,
            context_answer=answer,
            domain=domain
        )
        
        return {
            "refined_text": pred.refined_bullet,
            "reasoning": pred.improvement_reason
        }

    def analyze_fit(self, resume_summary: str, experience_text: str, company: str, founder: str) -> dict:
        """Analyze fit and return tailoring suggestions + DRAFT content."""
        # 1. Analyze Fit
        fit_pred = self.agent(
            task_type="tailor",
            resume_summary=resume_summary,
            company_description=company,
            founder_profile=founder
        )
        
        # Parse list fields
        skills = fit_pred.key_skills_to_highlight
        if isinstance(skills, str):
            try: skills = ast.literal_eval(skills)
            except: skills = [skills]
        if not isinstance(skills, list): skills = [str(skills)]

        suggestions = fit_pred.tailoring_suggestions
        if isinstance(suggestions, str):
            if "\n" in suggestions: suggestions = [s.strip(" -*") for s in suggestions.split("\n") if s.strip()]
            else:
                 try: suggestions = ast.literal_eval(suggestions)
                 except: suggestions = [suggestions]
        if not isinstance(suggestions, list): suggestions = [str(suggestions)]

        # 2. Draft Content
        draft_pred = self.agent(
             task_type="draft",
             current_summary=resume_summary,
             experience_highlights=experience_text, # We'll need to pass this in
             target_company=company,
             founder_values=founder,
             key_skills=str(skills)
        )

        # Parse revised bullets
        bullets = draft_pred.revised_bullets
        if isinstance(bullets, str):
            try: bullets = ast.literal_eval(bullets)
            except: bullets = [] # Fallback
        
        if not isinstance(bullets, list): bullets = []

        # Parse missing skills and red flags
        missing_skills = fit_pred.missing_skills
        if isinstance(missing_skills, str):
            try: missing_skills = ast.literal_eval(missing_skills)
            except: missing_skills = [missing_skills]
        if not isinstance(missing_skills, list): missing_skills = [str(missing_skills)]

        red_flags = fit_pred.red_flags
        if isinstance(red_flags, str):
            if "\n" in red_flags: red_flags = [s.strip(" -*") for s in red_flags.split("\n") if s.strip()]
            else:
                try: red_flags = ast.literal_eval(red_flags)
                except: red_flags = [red_flags]
        if not isinstance(red_flags, list): red_flags = [str(red_flags)]

        return {
            "analysis": fit_pred.fit_analysis,
            "skills_to_highlight": skills,
            "missing_skills": missing_skills,
            "suggestions": suggestions,
            "red_flags": red_flags,
            "draft_summary": draft_pred.revised_summary,
            "draft_bullets": bullets
        }

# Singleton
_guide_instance = None

def get_guide_service():
    global _guide_instance
    if _guide_instance is None:
        _guide_instance = GuideService()
    return _guide_instance
