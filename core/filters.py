"""
Job filters - Let AI decide which jobs to apply to based on your RESUME
"""
import json
import base64
from pathlib import Path
from config import settings
from openai import OpenAI

# Try to import PDF reader
try:
    from PyPDF2 import PdfReader
    HAS_PDF = True
except ImportError:
    HAS_PDF = False


class JobFilter:
    """Use GPT-4 Vision + Your Resume to decide which jobs to apply to"""
    
    def __init__(self):
        self.profile = self._load_profile()
        self.blacklist = set(c.lower() for c in self.profile.get("blacklist_companies", []))
        self.client = None
        if settings.OPENAI_API_KEY:
            self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        
        # Load your resume
        self.resume_text = self._load_resume()
        
        # Your job preferences
        self.job_preferences = self._get_preferences()
    
    def _load_resume(self) -> str:
        """Read your resume PDF and extract text"""
        resume_path = settings.RESUMES_DIR / "resume.pdf"
        
        if not resume_path.exists():
            print(f"[Warning] Resume not found at {resume_path}")
            return "Resume not available"
        
        if not HAS_PDF:
            print("[Warning] PyPDF2 not installed, cannot read resume")
            return "Resume not available - install PyPDF2"
        
        try:
            reader = PdfReader(str(resume_path))
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"
            
            # Truncate if too long (keep first 3000 chars)
            if len(text) > 3000:
                text = text[:3000] + "..."
            
            print(f"[Info] Resume loaded: {len(text)} characters")
            return text
        except Exception as e:
            print(f"[Error] Could not read resume: {e}")
            return "Resume could not be read"
    
    def _get_preferences(self) -> str:
        """Get job preferences from profile"""
        titles = self.profile.get("job_preferences", {}).get("titles", [])
        titles_str = ", ".join(titles) if titles else "Software Engineer, AI Engineer, Web Developer"
        
        return f"""
MY ACTUAL SKILLS (from resume):
- Python, JavaScript, React, Node.js
- Web Development (Frontend + Backend)
- Mobile Developer (iOS/Android)
- EXPERT in AI/LLM - I can make AI build ANYTHING
- Advanced Prompt Engineering - I know how to get results from AI
- AI-first development approach
- ~2 years software experience
- DevOps/Infrastructure Engineer

I AM NOT:
- Experienced Machine Learning Engineer (no ML model training experience)
- Data Analyst / Data Scientist (no deep analytics experience)
- Specialized tech stack expert (Go, Rust, Scala, etc.)

JOB TITLES I WANT:
{titles_str}

⭐ APPLY TO THESE:
- Software Engineer / Developer (any level)
- Full Stack / Web Developer
- Python / JavaScript Developer
- Frontend / Backend Developer
- AI / ML roles (I can learn)
- Application Developer
- Any "Developer" or "Engineer" role

❌ ONLY SKIP THESE:
- Salesforce / SAP / Oracle / ServiceNow specialist
- Healthcare / Nursing / Finance / Real Estate roles
- Equity-only or unpaid positions

BE LENIENT - I want to apply to most developer jobs!
"""
    
    def _load_profile(self) -> dict:
        """Load user profile from JSON"""
        profile_path = Path(__file__).parent.parent / "config" / "profile.json"
        if profile_path.exists():
            with open(profile_path) as f:
                return json.load(f)
        return {}
    
    def should_apply_with_vision(self, driver, job: dict) -> tuple[bool, str]:
        """Use GPT-4 Vision + Resume to decide if we should apply"""
        if not self.client:
            return self._basic_filter(job)
        
        try:
            # Take screenshot of job page
            screenshot = driver.get_screenshot_as_png()
            base64_image = base64.b64encode(screenshot).decode('utf-8')
            
            prompt = f"""You are my job application assistant. Decide if I should apply.

MY SKILLS: Python, JavaScript, React, Web Dev, AI/LLM, Full Stack, Backend
LOCATION: Austin, Texas

JOB: {job.get('title', 'Unknown')} at {job.get('company', 'Unknown')}

Respond in JSON:
{{"should_apply": true/false, "reason": "brief", "relevance_score": 1-10}}

RULES - BE VERY LENIENT:
✅ APPLY if 50%+ skills match (I can learn the rest)
✅ APPLY to any Developer/Engineer/Software role
✅ APPLY even if senior/lead - experience requirements don't matter
✅ APPLY if it's tech related at all

❌ ONLY SKIP if:
- Completely wrong field (Nurse, Accountant, Real Estate Agent, Lawyer)
- Requires SAP/Oracle/Salesforce/ServiceNow SPECIALIST
- Equity-only or unpaid

DEFAULT: When in doubt, should_apply = true"""

            response = self.client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{base64_image}",
                                    "detail": "high"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=300
            )
            
            content = response.choices[0].message.content
            
            # Parse response
            import re
            json_match = re.search(r'\{[^{}]*\}', content, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                should_apply = result.get("should_apply", False)
                reason = result.get("reason", "AI decision")
                score = result.get("relevance_score", 0)
                skills = result.get("matching_skills", [])
                
                if should_apply:
                    skills_str = ", ".join(skills) if skills else "general match"
                    return True, f"✓ AI: {score}/10 - {reason} (Skills: {skills_str})"
                else:
                    return False, f"✗ AI: {reason}"
            
            return False, "Could not parse AI response"
            
        except Exception as e:
            print(f"Vision filter error: {e}")
            # Fallback to basic filter
            return self._basic_filter(job)
    
    def _basic_filter(self, job: dict) -> tuple[bool, str]:
        """Basic keyword filter - BE LENIENT, apply to most dev jobs"""
        title = job.get("title", "").lower()
        company = job.get("company", "").lower()
        
        # Blacklist check
        for blacklisted in self.blacklist:
            if blacklisted.lower() in company:
                return False, f"Blacklisted: {company}"
        
        # ONLY reject very specific things
        hard_reject = [
            "salesforce", "sap developer", "oracle ebs", "servicenow", 
            "mainframe", "cobol", "nursing", "nurse", "healthcare assistant",
            "real estate agent", "financial advisor", "accountant"
        ]
        
        for reject in hard_reject:
            if reject in title:
                return False, f"Wrong field: {reject}"
        
        # ✅ APPLY to almost all tech jobs
        apply_keywords = [
            "developer", "engineer", "software", "python", "web",
            "full stack", "backend", "frontend", "application",
            "programmer", "coder", "ai", "ml", "data", "analyst",
            "javascript", "react", "node", "java", "c++", "c#"
        ]
        
        for good in apply_keywords:
            if good in title:
                return True, f"✓ Tech role: {good}"
        
        # Default: APPLY if title contains any tech-sounding words
        tech_words = ["tech", "it ", "digital", "computer", "system"]
        for word in tech_words:
            if word in title:
                return True, f"✓ General tech role"
        
        # If nothing matches, still consider applying
        return True, "✓ Applying (lenient mode)"
    
    def should_apply(self, job: dict) -> tuple[bool, str]:
        """Basic check without vision (for quick filtering)"""
        return self._basic_filter(job)


# Singleton
job_filter = JobFilter()

