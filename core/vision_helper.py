"""
Vision AI helper - Uses GPT-4 Vision to analyze pages, decide actions, and fill forms from resume
"""
import base64
import io
from openai import OpenAI
from config import settings
from rich.console import Console

# Try to import PDF reader
try:
    from PyPDF2 import PdfReader
    HAS_PDF = True
except ImportError:
    HAS_PDF = False

console = Console()


class VisionHelper:
    """Use GPT-4 Vision to analyze screenshots, fill forms from resume"""
    
    def __init__(self):
        self.client = None
        if settings.OPENAI_API_KEY:
            self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        
        # Load resume once
        self.resume_text = self._load_resume()
    
    def _load_resume(self) -> str:
        """Read resume PDF and extract text"""
        resume_path = settings.RESUMES_DIR / "resume.pdf"
        
        if not resume_path.exists() or not HAS_PDF:
            return ""
        
        try:
            reader = PdfReader(str(resume_path))
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"
            return text[:4000]  # Limit size
        except:
            return ""
    
    def analyze_page(self, driver, task: str = "apply to job") -> dict:
        """
        Take screenshot and ask GPT-4V what to do next
        Returns: {"action": "click/type/wait/done/skip", "target": "button text or selector", "reason": "why"}
        """
        if not self.client:
            console.print("[yellow]No OpenAI API key - skipping vision analysis[/yellow]")
            return {"action": "skip", "reason": "No API key"}
        
        try:
            # Take screenshot
            screenshot = driver.get_screenshot_as_png()
            base64_image = base64.b64encode(screenshot).decode('utf-8')
            
            prompt = f"""You are helping a job application bot. Analyze this screenshot and tell me what to do next.

Current task: {task}

Look at the page and tell me:
1. What type of page is this? (job listing, application form, login page, success page, error page, external site)
2. What should I do next?
3. What button/element should I click or what field should I fill?

Respond in this exact JSON format:
{{
    "page_type": "job_listing|application_form|login|success|error|external|other",
    "action": "click|type|select|upload|wait|submit|skip|done",
    "target_text": "exact text of button to click or field label",
    "target_type": "button|input|link|dropdown|file_upload|checkbox|radio",
    "value": "value to type if action is type, otherwise empty",
    "reason": "brief explanation",
    "is_easy_apply": true/false (if this is an Easy Apply job vs external)
}}

Important:
- For "Apply on company site" or external redirects, set action to "skip" and is_easy_apply to false
- For "Easy Apply" or "Indeed Apply" buttons, set action to "click"
- For form fields, tell me what to fill
- For "Next", "Continue", "Submit" buttons, set action to "click"
- If application is complete/submitted, set action to "done"
"""
            
            response = self.client.chat.completions.create(
                model="gpt-4o",  # GPT-4 with vision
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
                max_tokens=500
            )
            
            # Parse response
            content = response.choices[0].message.content
            console.print(f"[dim]Vision AI: {content[:100]}...[/dim]")
            
            # Extract JSON from response
            import json
            import re
            
            # Find JSON in response
            json_match = re.search(r'\{[^{}]*\}', content, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                return result
            else:
                return {"action": "skip", "reason": "Could not parse response"}
                
        except Exception as e:
            console.print(f"[red]Vision error: {e}[/red]")
            return {"action": "skip", "reason": str(e)}
    
    def should_apply(self, driver) -> tuple[bool, str]:
        """Check if this job has Easy Apply (not external)"""
        result = self.analyze_page(driver, "Check if this job has Easy Apply or Indeed Apply button")
        
        if result.get("is_easy_apply") == False:
            return False, "External application - not Easy Apply"
        
        if result.get("action") == "skip":
            return False, result.get("reason", "Skipped by vision AI")
        
        return True, "Easy Apply detected"
    
    def get_next_action(self, driver) -> dict:
        """Get the next action to take on current page"""
        return self.analyze_page(driver, "Fill out job application form and submit")
    
    def get_form_answers(self, driver) -> dict:
        """Analyze form and get answers from resume"""
        if not self.client:
            return {}
        
        try:
            screenshot = driver.get_screenshot_as_png()
            base64_image = base64.b64encode(screenshot).decode('utf-8')
            
            prompt = f"""You are helping fill out a job application form. Look at the form in the screenshot and provide answers based on my resume.

MY RESUME:
{self.resume_text}

PERSONAL INFO:
- Full Name: Rishab Kumar
- First Name: Rishab
- Last Name: Kumar
- Email: rishirishab1@gmail.com
- Phone: 9492958727
- Address: 123 Main Street
- City: Austin
- State: Texas
- Postal Code / ZIP: 78701
- Country: United States
- LinkedIn: linkedin.com/in/rishab-kumar-13b70b17a
- Authorized to work in US: Yes
- Located in United States: Yes

MY ACTUAL EXPERIENCE (BE HONEST):
- Total years: 2 years
- Python: 2 years
- JavaScript/React: 2 years
- AI/LLM/Prompt Engineering: EXPERT - can make AI build anything
- Generative AI: YES - advanced user
- Machine Learning (training models): 0 (no ML model training)
- Data Science/Analytics: 0
- DevOps/Kubernetes: 0
- Mobile (iOS/Android): 0
- Go/Rust/Scala: 0

IMPORTANT: I'm an AI POWER USER - expert at using AI tools, prompt engineering, AI-first development
But I don't train ML models from scratch - that's different!

ADDRESS FIELDS (use these exact values):
- Address/Street: 123 Main Street
- City: Austin  
- State: Texas (or TX)
- ZIP/Postal Code: 78701
- Country: United States (or USA)

TASK:
1. Look at EACH form field in the screenshot
2. CHECK MY RESUME above for the answer
3. For experience questions - ONLY use what's actually in my resume
4. For skills NOT in my resume → answer "0" or "No"
5. For text questions → Write compelling answers using my resume

HOW TO ANSWER:
- "Years of Python?" → Check resume → Found Python → "2"
- "Years of Machine Learning?" → Check resume → NOT found → "0"
- "Years of Go/Rust?" → Check resume → NOT found → "0"
- "Data Science experience?" → Check resume → NOT found → "No"

FOR TEXT/ESSAY QUESTIONS:
- "Why are you a good fit?" → Write 2-3 sentences based on my resume skills matching the job
- "Cover letter" → Write a brief professional cover letter highlighting relevant experience
- "Tell us about yourself" → Summarize my resume in 2-3 sentences
- "Why do you want this job?" → Express genuine interest based on the role

EXAMPLE ANSWERS:
"Why are you a good fit?":
"With 2 years of experience in Python, JavaScript, and AI-first development at Gauntlet AI, I bring hands-on expertise in building intelligent applications. My background in prompt engineering and web development aligns well with this role's requirements."

"Cover letter":
"Dear Hiring Manager,

I am excited to apply for this position. As an AI First Developer at Gauntlet AI, I have developed expertise in building AI-powered applications using Python and modern web technologies. My experience in prompt engineering and creating intelligent solutions makes me well-suited for this role.

Thank you for considering my application.
Rishab Kumar"

WHEN UNSURE: Default to "0" or "No" for skills - don't lie

Respond in JSON format:
{{
    "fields": [
        {{"label": "field label/question", "answer": "the answer", "type": "text/number/select/radio/textarea"}},
        ...
    ],
    "next_button": "text of next/submit button to click"
}}

FIELD TYPES:
- "text" = short text input (name, email, phone, city)
- "number" = numeric input (years of experience, salary)
- "select" = dropdown menu
- "radio" = radio button options (yes/no, country selection)
- "textarea" = long text area (cover letter, why you're a good fit, tell us about yourself)

IMPORTANT:
- Be HONEST - only claim experience mentioned in my resume
- For years of experience questions, give realistic numbers from resume
- For skills not in resume (like Real Estate, Yardi, etc.), answer "0"
- For Yes/No questions about skills I don't have, answer "No"
"""
            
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
                max_tokens=1000
            )
            
            content = response.choices[0].message.content
            console.print(f"[dim]AI form analysis complete[/dim]")
            
            # Parse JSON response
            import json
            import re
            json_match = re.search(r'\{[\s\S]*\}', content)
            if json_match:
                return json.loads(json_match.group())
            
            return {}
            
        except Exception as e:
            console.print(f"[red]Form analysis error: {e}[/red]")
            return {}


# Singleton
vision_helper = VisionHelper()

