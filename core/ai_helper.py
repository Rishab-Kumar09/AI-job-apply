"""
AI helper using free Grok or OpenAI API for cover letters and form answers
"""
import httpx
from openai import OpenAI
from config import settings


class AIHelper:
    """Generate cover letters and smart form answers using free AI APIs"""
    
    def __init__(self):
        self.openai_client = None
        self.use_grok = bool(settings.GROK_API_KEY)
        self.use_openai = bool(settings.OPENAI_API_KEY)
        
        if self.use_openai:
            self.openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)
    
    def generate_cover_letter(self, job_title: str, company: str, 
                               job_description: str = "") -> str:
        """Generate a personalized cover letter"""
        prompt = f"""Write a brief, professional cover letter (3 paragraphs max) for:

Job Title: {job_title}
Company: {company}
Job Description: {job_description[:500] if job_description else 'Not provided'}

Applicant: Rishab Kumar
Make it genuine, not generic. No fluff. Focus on value I can bring."""

        return self._call_ai(prompt)
    
    def answer_question(self, question: str, options: list = None) -> str:
        """Generate answer for application form questions"""
        
        # Check common answers first
        common = self._check_common_answers(question)
        if common:
            return common
        
        # Use AI for complex questions
        prompt = f"""Answer this job application question concisely (1-2 sentences max):

Question: {question}
{f"Options: {options}" if options else ""}

Answer as a qualified candidate. Be honest and professional."""

        return self._call_ai(prompt)
    
    def _check_common_answers(self, question: str) -> str | None:
        """Check if question matches common patterns"""
        question_lower = question.lower()
        
        patterns = {
            "years of experience": "2 years",
            "experience": "2 years",
            "relocate": "Yes",
            "authorized to work": "Yes",
            "work authorization": "Yes",
            "sponsorship": "No",
            "visa": "No",
            "start date": "2 weeks notice",
            "when can you start": "2 weeks notice",
            "salary": "Open to discussion based on total compensation",
            "expected salary": "Open to discussion based on total compensation",
        }
        
        for pattern, answer in patterns.items():
            if pattern in question_lower:
                return answer
        return None
    
    def _call_ai(self, prompt: str) -> str:
        """Call Grok or OpenAI API"""
        try:
            if self.use_grok:
                return self._call_grok(prompt)
            elif self.use_openai:
                return self._call_openai(prompt)
            else:
                return "I am a qualified candidate excited about this opportunity."
        except Exception as e:
            print(f"AI API error: {e}")
            return "I am a qualified candidate excited about this opportunity."
    
    def _call_grok(self, prompt: str) -> str:
        """Call Grok API (xAI)"""
        with httpx.Client() as client:
            response = client.post(
                "https://api.x.ai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.GROK_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "grok-beta",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 500
                },
                timeout=30.0
            )
            data = response.json()
            return data["choices"][0]["message"]["content"]
    
    def _call_openai(self, prompt: str) -> str:
        """Call OpenAI API"""
        response = self.openai_client.chat.completions.create(
            model="gpt-3.5-turbo",  # Free tier friendly
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500
        )
        return response.choices[0].message.content


# Singleton instance
ai_helper = AIHelper()
