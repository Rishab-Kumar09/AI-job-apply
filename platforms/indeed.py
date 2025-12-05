"""
Indeed job search and Apply automation (Selenium + undetected-chromedriver)
"""
import time
import random
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from core.browser import browser_manager
from core.database import db
from core.filters import job_filter
from core.ai_helper import ai_helper
from core.vision_helper import vision_helper
from config import settings
from rich.console import Console

console = Console()


class IndeedBot:
    """Automate Indeed job search and application"""
    
    def __init__(self):
        self.driver = None
        self.base_url = "https://www.indeed.com"
    
    def start(self):
        """Initialize browser and login"""
        self.driver = browser_manager.start("indeed")
        self._login()
    
    def _login(self):
        """Check Indeed login - should already be logged in via Edge profile"""
        console.print("[yellow]→ Opening Indeed...[/yellow]")
        
        self.driver.get(self.base_url)
        time.sleep(3)
        
        # Check for Cloudflare
        if "Additional Verification Required" in self.driver.page_source:
            console.print("\n[bold yellow]⚠ Cloudflare check - please wait...[/bold yellow]")
            time.sleep(5)
        
        # Check if already logged in - multiple ways to detect
        if self._is_logged_in():
            console.print("[green]✓ Already logged in to Indeed![/green]")
            return
        
        # Not logged in - need manual login
        console.print("\n[bold yellow]⚠ Not logged in to Indeed[/bold yellow]")
        console.print("[dim]Please login in the browser window (Google login works!)[/dim]")
        console.print("[dim]Press ENTER when done...[/dim]\n")
        
        input("Press ENTER after logging in to Indeed: ")
        
        browser_manager.save_cookies("indeed")
    
    def _is_logged_in(self) -> bool:
        """Check if user is logged in to Indeed"""
        # Method 1: Check for profile/account elements
        logged_in_selectors = [
            '[data-gnav-element-name="ProfilePic"]',
            '.gnav-LoggedInAccountLink',
            '.gnav-AccountLink',
            '#AccountMenu',
            '[data-gnav-element-name="Account"]',
            '.gnav-header-1 [data-gnav-element-name="Account"]',
            # Check for user menu
            'button[aria-label*="Account"]',
            'a[href*="/account"]',
            # Check page content
            '[data-testid="account-menu"]',
        ]
        
        for selector in logged_in_selectors:
            try:
                elem = self.driver.find_element(By.CSS_SELECTOR, selector)
                if elem.is_displayed():
                    return True
            except:
                continue
        
        # Method 2: Check if "Sign in" button is NOT visible
        try:
            sign_in_btn = self.driver.find_element(By.XPATH, "//a[contains(text(), 'Sign in')] | //button[contains(text(), 'Sign in')]")
            if sign_in_btn.is_displayed():
                return False  # Sign in button visible = not logged in
        except:
            pass  # No sign in button = probably logged in
        
        # Method 3: Try going to account page
        try:
            current_url = self.driver.current_url
            self.driver.get("https://www.indeed.com/account/view")
            time.sleep(2)
            
            # If redirected to login page, not logged in
            if "login" in self.driver.current_url.lower() or "auth" in self.driver.current_url.lower():
                self.driver.get(current_url)  # Go back
                return False
            
            # If stayed on account page, logged in
            self.driver.get(current_url)  # Go back
            return True
        except:
            pass
        
        # Default: assume logged in if using persistent profile
        return True
    
    def search_jobs(self, job_title: str, location: str = None, page: int = 0) -> list[dict]:
        """Search for jobs - AI SCANS THE LIST to pick relevant ones"""
        location = location or settings.JOB_LOCATION
        
        # Build search URL with pagination
        start = page * 10
        search_url = (
            f"{self.base_url}/jobs?"
            f"q={job_title.replace(' ', '+')}"
            f"&l={location.replace(' ', '+')}"
            f"&fromage=7"
            f"&sc=0kf%3Aattr(DSQF7)%3B"  # Easily Apply filter
            f"&start={start}"
        )
        
        if settings.REMOTE_ONLY:
            search_url += "&remotejob=032b3046-06a3-4876-8dfd-474eb5e7ed11"
        
        console.print(f"[blue]→ Searching: {job_title} in {location} (page {page + 1})[/blue]")
        self.driver.get(search_url)
        time.sleep(3)
        
        jobs = []
        
        try:
            # Scroll to load all jobs in the list
            for i in range(3):
                self.driver.execute_script("window.scrollBy(0, 500)")
                time.sleep(0.5)
            self.driver.execute_script("window.scrollTo(0, 0)")
            time.sleep(1)
            
            # ═══════════════════════════════════════════════════════════
            # STEP 1: Extract ALL job titles from the list (fast scan)
            # ═══════════════════════════════════════════════════════════
            job_cards = self.driver.find_elements(By.CSS_SELECTOR, 
                ".job_seen_beacon, .jobsearch-ResultsList > li, [data-jk]"
            )
            
            # Build a quick list of visible jobs for AI to scan
            job_list_text = []
            card_data = []
            
            for idx, card in enumerate(job_cards[:15]):
                try:
                    # Get basic info without clicking
                    title = ""
                    company = ""
                    salary = ""
                    easy_apply = False
                    
                    # Title
                    try:
                        title_el = card.find_element(By.CSS_SELECTOR, "h2.jobTitle span, .jobTitle, h2 a span")
                        title = title_el.text.strip()
                    except:
                        pass
                    
                    # Company
                    try:
                        company_el = card.find_element(By.CSS_SELECTOR, "[data-testid='company-name'], .companyName")
                        company = company_el.text.strip()
                    except:
                        pass
                    
                    # Salary
                    try:
                        salary_el = card.find_element(By.CSS_SELECTOR, ".salary-snippet-container, [data-testid='attribute_snippet_testid']")
                        salary = salary_el.text.strip()
                    except:
                        pass
                    
                    # Check for "Easily apply"
                    card_text = card.text.lower()
                    if "easily apply" in card_text:
                        easy_apply = True
                    
                    # Get job ID
                    job_id = card.get_attribute("data-jk")
                    if not job_id:
                        try:
                            link = card.find_element(By.CSS_SELECTOR, "a[data-jk]")
                            job_id = link.get_attribute("data-jk")
                        except:
                            job_id = f"job_{idx}"
                    
                    if title:
                        card_data.append({
                            "idx": idx,
                            "card": card,
                            "id": job_id,
                            "title": title,
                            "company": company,
                            "salary": salary,
                            "easy_apply": easy_apply
                        })
                        job_list_text.append(f"{idx+1}. {title} | {company} | {salary} | {'Easily Apply' if easy_apply else 'External'}")
                except:
                    continue
            
            console.print(f"[dim]Found {len(card_data)} jobs in list[/dim]")
            
            if not card_data:
                return jobs
            
            # ═══════════════════════════════════════════════════════════
            # STEP 2: Ask AI to pick which jobs to apply to FROM THE LIST
            # ═══════════════════════════════════════════════════════════
            console.print("[dim]🤖 AI scanning job list...[/dim]")
            
            job_list_str = "\n".join(job_list_text)
            relevant_indices = self._ai_filter_job_list(job_list_str)
            
            if relevant_indices:
                console.print(f"[green]✓ AI selected {len(relevant_indices)} relevant jobs[/green]")
            else:
                # Fallback: just pick jobs with "Easily Apply"
                relevant_indices = [d["idx"] for d in card_data if d["easy_apply"]][:5]
                console.print(f"[dim]Fallback: {len(relevant_indices)} Easy Apply jobs[/dim]")
            
            # ═══════════════════════════════════════════════════════════
            # STEP 3: Only extract full data for selected jobs
            # ═══════════════════════════════════════════════════════════
            for data in card_data:
                if data["idx"] in relevant_indices:
                    # Only click/extract jobs AI selected
                    console.print(f"[dim]  ✓ {data['title'][:40]}[/dim]")
                    
                    jobs.append({
                        "id": data["id"],
                        "title": data["title"],
                        "company": data["company"],
                        "location": location,
                        "url": f"{self.base_url}/viewjob?jk={data['id']}",
                        "platform": "indeed",
                        "easy_apply": data["easy_apply"]
                    })
            
            console.print(f"[green]✓ {len(jobs)} relevant jobs to apply[/green]")
            
        except Exception as e:
            console.print(f"[red]Error searching jobs: {e}[/red]")
        
        return jobs
    
    def _ai_filter_job_list(self, job_list: str) -> list[int]:
        """Ask AI to pick relevant jobs from the list"""
        try:
            import httpx
            import json
            
            prompt = f"""You are helping filter jobs for a candidate with these skills:
- AI First Developer / Vibe Coder / Prompt Engineer
- Python, JavaScript, Web Development
- AI/LLM integration, building AI-powered apps
- Located in Austin, Texas, USA

NOT experienced in: ML model training, Data Science, DevOps specialist roles, specific frameworks like ServiceNow/Oracle/SAP

Review this job list and return ONLY the line numbers (1, 2, 3, etc.) of jobs worth applying to.
Focus on: Software Engineer, AI Developer, Python Developer, Web Developer, Full Stack roles.
Skip: Highly specialized roles (ServiceNow, Oracle EBS, SAP), Data Scientist, ML Engineer, DevOps.

JOB LIST:
{job_list}

Return a JSON array of line numbers, e.g. [1, 3, 5]
Only return the JSON array, nothing else."""

            response = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 100,
                    "temperature": 0
                },
                timeout=15
            )
            
            result = response.json()
            content = result["choices"][0]["message"]["content"].strip()
            
            # Parse JSON array
            if "[" in content:
                start = content.index("[")
                end = content.index("]") + 1
                indices = json.loads(content[start:end])
                # Convert to 0-indexed
                return [i - 1 for i in indices if isinstance(i, int)]
            
        except Exception as e:
            console.print(f"[dim]AI filter error: {e}[/dim]")
        
        return []
    
    def _extract_job_data(self, card) -> dict | None:
        """Extract job details from job card AND right panel"""
        try:
            # Get job ID from multiple possible sources
            job_id = None
            try:
                job_id = card.get_attribute("data-jk")
            except:
                pass
            
            if not job_id:
                try:
                    link = card.find_element(By.CSS_SELECTOR, "a[data-jk]")
                    job_id = link.get_attribute("data-jk")
                except:
                    pass
            
            if not job_id:
                try:
                    link = card.find_element(By.CSS_SELECTOR, "a[href*='jk=']")
                    href = link.get_attribute("href")
                    job_id = href.split("jk=")[1].split("&")[0]
                except:
                    pass
            
            # Also try to get from current URL
            if not job_id:
                try:
                    current_url = self.driver.current_url
                    if "vjk=" in current_url:
                        job_id = current_url.split("vjk=")[1].split("&")[0]
                except:
                    pass
            
            if not job_id:
                return None
            
            # Get title - try card first, then right panel
            title = ""
            title_selectors = [
                "h2.jobTitle span",
                ".jobTitle",
                "h2.jobTitle",
                "a.jcs-JobTitle span",
                "[data-testid='jobTitle']"
            ]
            for selector in title_selectors:
                try:
                    el = card.find_element(By.CSS_SELECTOR, selector)
                    title = el.text.strip()
                    if title:
                        break
                except:
                    continue
            
            # If no title from card, try right panel
            if not title:
                try:
                    right_panel = self.driver.find_element(By.CSS_SELECTOR, ".jobsearch-JobInfoHeader-title, h1.jobTitle, [data-testid='jobTitle']")
                    title = right_panel.text.strip()
                except:
                    pass
            
            # Get company - try card then right panel
            company = ""
            company_selectors = [
                "[data-testid='company-name']",
                ".companyName",
                "span.companyName",
                ".company_location .companyName"
            ]
            for selector in company_selectors:
                try:
                    el = card.find_element(By.CSS_SELECTOR, selector)
                    company = el.text.strip()
                    if company:
                        break
                except:
                    continue
            
            # Try right panel for company
            if not company:
                try:
                    company_el = self.driver.find_element(By.CSS_SELECTOR, "[data-testid='inlineHeader-companyName'], .jobsearch-InlineCompanyRating-companyHeader a")
                    company = company_el.text.strip()
                except:
                    pass
            
            # Get location
            location = ""
            try:
                loc_el = card.find_element(By.CSS_SELECTOR, "[data-testid='text-location'], .companyLocation")
                location = loc_el.text.strip()
            except:
                pass
            
            # Check for "Easily apply" tag on the job card
            easy_apply = False
            card_text = card.text.lower()
            
            # Look for "Easily apply" indicator (shown with arrow icon in Indeed)
            if "easily apply" in card_text:
                easy_apply = True
                
            # Also check right panel for the blue "Apply now" button
            try:
                right_panel = self.driver.find_element(By.CSS_SELECTOR, ".jobsearch-ViewJobLayout-jobDisplay")
                right_text = right_panel.text.lower()
                
                # If "Apply on company site" is in right panel, it's external
                if "apply on company" in right_text or "apply on employer" in right_text:
                    easy_apply = False
                # If we see "Apply now" button class, it's Indeed Apply
                elif self.driver.find_elements(By.CSS_SELECTOR, "button.jobsearch-IndeedApplyButton-newDesign"):
                    easy_apply = True
            except:
                pass
            
            # Skip jobs that redirect externally
            if not easy_apply:
                return None
            
            if not title:
                return None
            
            return {
                "id": job_id,
                "title": title,
                "company": company,
                "location": location,
                "url": f"{self.base_url}/viewjob?jk={job_id}",
                "platform": "indeed",
                "easy_apply": easy_apply
            }
        except:
            return None
    
    def _save_job_for_later(self, job: dict):
        """Save job when stuck - ONLY ONCE per job"""
        job_id = job.get("id", "")
        
        # Track saved jobs to avoid double-saving (which would unsave!)
        if not hasattr(self, '_saved_jobs'):
            self._saved_jobs = set()
        
        if job_id in self._saved_jobs:
            # Already saved this job - don't click again (would unsave!)
            return True
        
        try:
            # Switch back to default content first
            try:
                self.driver.switch_to.default_content()
            except:
                pass
            
            # Go back to job page if needed
            if "indeed.com/viewjob" not in self.driver.current_url:
                try:
                    self.driver.get(job.get("url", ""))
                    time.sleep(2)
                except:
                    pass
            
            # Find save button - Indeed uses various formats
            save_selectors = [
                "//button[contains(@aria-label, 'Save')]",
                "//button[contains(., 'Save')]",
                "//button[contains(@class, 'save')]",
                "//span[contains(., 'Save')]/ancestor::button",
                "[data-testid='saveJobButton']",
                ".jobsearch-JobSave button",
            ]
            
            for selector in save_selectors:
                try:
                    if selector.startswith("//"):
                        btns = self.driver.find_elements(By.XPATH, selector)
                    else:
                        btns = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    
                    for btn in btns:
                        if btn.is_displayed():
                            # Check if already saved (button might say "Saved" or "Unsave")
                            btn_text = btn.text.lower()
                            if "unsave" in btn_text or "saved" in btn_text:
                                # Already saved - don't click!
                                self._saved_jobs.add(job_id)
                                return True
                            
                            self.driver.execute_script("arguments[0].click();", btn)
                            self._saved_jobs.add(job_id)
                            console.print(f"[yellow]💾 Saved: {job.get('title', 'Unknown')[:40]}[/yellow]")
                            time.sleep(1)
                            return True
                except:
                    continue
        except Exception as e:
            pass
        return False
    
    def apply_to_job(self, job: dict) -> bool:
        """Apply to a single job - SAME FLOW AS LINKEDIN"""
        job_id = job["id"]
        start_time = time.time()
        MAX_APPLICATION_TIME = 120  # 2 minutes max
        
        # ═══════════════════════════════════════════════════════════════
        # Navigate to job page
        # ═══════════════════════════════════════════════════════════════
        console.print(f"\n[bold blue]━━━ {job['title'][:40]} at {job['company'][:20]} ━━━[/bold blue]")
        
        try:
            self.driver.get(job["url"])
            time.sleep(2)
            browser_manager.dismiss_popups()
        except Exception as e:
            console.print(f"[red]Failed to load job page: {e}[/red]")
            return False
        
        # Quick blacklist check
        company_lower = job.get("company", "").lower()
        blacklist = ["turing", "revature", "infosys", "wipro", "tcs", "cognizant"]
        if any(b in company_lower for b in blacklist):
            console.print(f"[yellow]⊘ Blacklisted company[/yellow]")
            return False
        
        # ═══════════════════════════════════════════════════════════════
        # Vision AI decides if job is relevant (lenient - 70% match is OK)
        # ═══════════════════════════════════════════════════════════════
        console.print("[dim]🤖 Vision AI checking job...[/dim]")
        should_apply, reason = job_filter.should_apply_with_vision(self.driver, job)
        
        if not should_apply:
            # Save but still continue (don't block)
            console.print(f"[yellow]⊘ {reason}[/yellow]")
            self._save_job_for_later(job)
            return False
        
        console.print(f"[green]✓ {reason}[/green]")
        
        # ═══════════════════════════════════════════════════════════════
        # STEP 4: Find the blue "Apply now" button (NOT "Apply on company site")
        # ═══════════════════════════════════════════════════════════════
        console.print("[dim]🔍 Looking for Indeed 'Apply now' button...[/dim]")
        
        apply_btn = None
        
        # First check if this is an external application (skip immediately)
        try:
            page_text = self.driver.page_source.lower()
            
            # Skip if "Apply on company site" or similar external indicators
            if "apply on company site" in page_text or "apply on employer" in page_text:
                console.print(f"[yellow]⊘ Skipped: External application (Apply on company site)[/yellow]")
                db.save_application("indeed", job_id, job["title"], job["company"],
                                  job["location"], job["url"], status="skipped", error="External application")
                return False
        except:
            pass
        
        # Look for the blue "Apply now" button (Indeed Easy Apply)
        apply_selectors = [
            # The blue "Apply now" button shown in screenshot
            "button.jobsearch-IndeedApplyButton-newDesign",
            "button[data-testid='indeedApplyButton']",
            "#indeedApplyButton",
            "button[id*='indeedApply']",
            ".jobsearch-IndeedApplyButton",
            # XPath for text matching
            "//button[contains(@class, 'IndeedApply') and contains(., 'Apply')]",
            "//button[contains(., 'Apply now') and not(contains(., 'company'))]",
        ]
        
        for selector in apply_selectors:
            try:
                if selector.startswith("//"):
                    btns = self.driver.find_elements(By.XPATH, selector)
                else:
                    btns = self.driver.find_elements(By.CSS_SELECTOR, selector)
                
                for btn in btns:
                    if btn.is_displayed():
                        btn_text = btn.text.lower()
                        # ONLY click if it's "Apply now" and NOT "Apply on company site"
                        if "company" in btn_text or "external" in btn_text or "employer" in btn_text:
                            continue  # Skip external
                        apply_btn = btn
                        console.print(f"[green]✓ Found 'Apply now' button[/green]")
                        break
                if apply_btn:
                    break
            except:
                continue
        
        if not apply_btn:
            console.print(f"[yellow]⊘ Skipped: No Indeed Apply button found (external application?)[/yellow]")
            db.save_application("indeed", job_id, job["title"], job["company"],
                              job["location"], job["url"], status="skipped", error="No Indeed Apply button")
            return False
        
        console.print(f"[blue]→ Applying: {job['title']} at {job['company']}[/blue]")
        
        try:
            # ═══════════════════════════════════════════════════════════════
            # STEP 5: Click the "Apply now" button
            # ═══════════════════════════════════════════════════════════════
            console.print(f"[dim]Clicking: Apply now[/dim]")
            
            # Store original window handle
            original_window = self.driver.current_window_handle
            original_windows = set(self.driver.window_handles)
            
            # Click the apply button
            self.driver.execute_script("arguments[0].click();", apply_btn)
            time.sleep(3)
            
            # Check if new tab/window opened
            new_windows = set(self.driver.window_handles) - original_windows
            if new_windows:
                # Switch to new tab
                new_window = new_windows.pop()
                self.driver.switch_to.window(new_window)
                console.print("[dim]Switched to application tab[/dim]")
                time.sleep(2)
            
            # Check for iframe (Indeed Apply opens in iframe sometimes)
            try:
                iframe = self.driver.find_element(By.CSS_SELECTOR, 
                    'iframe[id*="indeed"], iframe[src*="indeed"], iframe[title*="apply"], #indeed-ia iframe'
                )
                self.driver.switch_to.frame(iframe)
                console.print("[dim]Switched to application iframe[/dim]")
                time.sleep(1)
            except:
                pass  # No iframe, continue normally
            
            # Handle the application flow with timeout
            applied = self._fill_application_form(start_time, MAX_APPLICATION_TIME)
            
            # Switch back to default content/original window
            try:
                self.driver.switch_to.default_content()
            except:
                pass
            
            # Close new tab if opened
            if new_windows and len(self.driver.window_handles) > 1:
                try:
                    self.driver.close()  # Close application tab
                    self.driver.switch_to.window(original_window)
                    console.print("[dim]Closed application tab[/dim]")
                except:
                    pass
            
            if applied:
                db.save_application("indeed", job_id, job["title"], job["company"],
                                  job["location"], job["url"], status="applied")
                console.print(f"[green]✓ Applied: {job['title']}[/green]")
                
                browser_manager.random_delay()
                return True
            else:
                # Save job and move on
                self._save_job_for_later(job)
                db.save_application("indeed", job_id, job["title"], job["company"],
                                  job["location"], job["url"], status="saved",
                                  error="Couldn't complete application")
                return False
                
        except Exception as e:
            console.print(f"[red]✗ Error: {e}[/red]")
            # Try to save job
            self._save_job_for_later(job)
            db.save_application("indeed", job_id, job["title"], job["company"],
                              job["location"], job["url"], status="saved", error=str(e))
            
            # Try to get back to original window
            try:
                if len(self.driver.window_handles) > 1:
                    self.driver.switch_to.window(self.driver.window_handles[0])
            except:
                pass
            return False
    
    def _fill_application_form(self, start_time: float = None, max_time: int = 60) -> bool:
        """Fill Indeed form - FAST, don't get stuck"""
        max_steps = 10  # Reduced from 15
        start_time = start_time or time.time()
        stuck_counter = 0
        last_page_content = ""
        
        for step in range(max_steps):
            # ═══════════════════════════════════════════════════════════
            # 1. CHECK TIMEOUT - 60 seconds max
            # ═══════════════════════════════════════════════════════════
            elapsed = time.time() - start_time
            if elapsed > max_time:
                console.print(f"[yellow]⏱ Timeout - moving on[/yellow]")
                return False
            
            time.sleep(1)  # Reduced from 2
            console.print(f"[cyan]Step {step + 1}[/cyan]")
            
            # ═══════════════════════════════════════════════════════════
            # 2. DETECT IF STUCK - only 3 tries then move on
            # ═══════════════════════════════════════════════════════════
            try:
                current_content = self.driver.page_source[:500]
                if current_content == last_page_content and current_content:
                    stuck_counter += 1
                    if stuck_counter >= 3:  # Reduced from 9
                        console.print(f"[yellow]⚠ Stuck - moving on[/yellow]")
                        return False
                else:
                    stuck_counter = 0
                last_page_content = current_content
            except:
                pass
            
            # ═══════════════════════════════════════════════════════════
            # 3. HANDLE IFRAMES (Indeed uses them)
            # ═══════════════════════════════════════════════════════════
            browser_manager.dismiss_popups()
            try:
                iframes = self.driver.find_elements(By.CSS_SELECTOR, 
                    'iframe[id*="indeed"], iframe[src*="indeed"], iframe[title*="apply"]'
                )
                for iframe in iframes:
                    if iframe.is_displayed():
                        self.driver.switch_to.frame(iframe)
                        break
            except:
                pass
            
            # ═══════════════════════════════════════════════════════════
            # 4. CHECK SUCCESS INDICATORS FIRST
            # ═══════════════════════════════════════════════════════════
            try:
                page_text = self.driver.page_source.lower()
                if any(x in page_text for x in ["application submitted", "thank you for applying", "successfully applied"]):
                    console.print("[bold green]✓ Application submitted![/bold green]")
                    return True
            except:
                pass
            
            # ═══════════════════════════════════════════════════════════
            # 5. CHECK FOR SUCCESS
            # ═══════════════════════════════════════════════════════════
            try:
                page_text = self.driver.page_source.lower()
                if "application submitted" in page_text or "thank you for applying" in page_text:
                    console.print("[bold green]✓ Applied![/bold green]")
                    return True
            except:
                pass
            
            # ═══════════════════════════════════════════════════════════
            # 6. FILL FORM FIELDS (traditional + AI fallback)
            # ═══════════════════════════════════════════════════════════
            self._fill_form_fields_traditional()
            self._handle_checkboxes()
            self._handle_radio_buttons_smart()
            
            # Ask AI for any remaining unknown fields
            self._fill_unknown_fields_with_ai()
            
            # ═══════════════════════════════════════════════════════════
            # 7. SCROLL DOWN AND CLICK CONTINUE/SUBMIT
            # ═══════════════════════════════════════════════════════════
            # Scroll down
            self.driver.execute_script("window.scrollBy(0, 500);")
            time.sleep(0.3)
            
            # Click any continue/submit button
            clicked = False
            for text in ["Submit your application", "Submit", "Continue", "Next", "Apply", "Review"]:
                try:
                    btns = self.driver.find_elements(By.XPATH, 
                        f"//button[contains(., '{text}')] | "
                        f"//span[contains(., '{text}')]/ancestor::button"
                    )
                    for btn in btns:
                        if btn.is_displayed() and btn.is_enabled():
                            self.driver.execute_script("arguments[0].click();", btn)
                            clicked = True
                            console.print(f"[green]✓ {text}[/green]")
                            
                            # WAIT LONGER for Submit buttons
                            if "submit" in text.lower():
                                console.print("[dim]Waiting for submission...[/dim]")
                                time.sleep(5)  # 5 seconds for submit
                            else:
                                time.sleep(2)  # 2 seconds for continue/next
                            break
                    if clicked:
                        break
                except:
                    continue
            
            if not clicked:
                # Try clicking any visible button
                try:
                    btns = self.driver.find_elements(By.CSS_SELECTOR, "button[type='submit'], button.ia-continueButton")
                    for btn in btns:
                        if btn.is_displayed():
                            self.driver.execute_script("arguments[0].click();", btn)
                            console.print(f"[green]✓ Clicked button[/green]")
                            break
                except:
                    pass
        
        # Final check
        try:
            if "submitted" in self.driver.page_source.lower():
                console.print("[bold green]✓ Applied![/bold green]")
                return True
        except:
            pass
        
        console.print("[yellow]Moving on[/yellow]")
        return False
    
    def _fill_form_fields(self):
        """Use AI Vision to analyze and fill ALL form fields intelligently"""
        console.print("[dim]🤖 AI analyzing form fields...[/dim]")
        
        # Use Vision AI to get answers for all fields based on resume
        form_data = vision_helper.get_form_answers(self.driver)
        
        if form_data and "fields" in form_data:
            # Fill fields using AI's answers
            for field in form_data.get("fields", []):
                try:
                    label = field.get("label", "")
                    answer = field.get("answer", "")
                    field_type = field.get("type", "text")
                    
                    if not answer:
                        continue
                    
                    console.print(f"[dim]  AI filling: {label[:40]}... = {answer[:30]}[/dim]")
                    
                    self._fill_field_by_label(label, answer, field_type)
                    
                except Exception as e:
                    continue
        
        # Also run traditional filling as backup
        self._fill_form_fields_traditional()
        
        # Handle radio buttons
        self._handle_radio_buttons_smart()
        
        # Handle dropdowns
        self._handle_dropdowns_smart()
    
    def _fill_field_by_label(self, label: str, answer: str, field_type: str):
        """Find and fill a field by its label - ONLY IF EMPTY"""
        try:
            label_lower = label.lower()[:30]
            
            if field_type in ["text", "number", "email", "tel"]:
                # Find input by label
                inputs = self.driver.find_elements(By.XPATH,
                    f"//label[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{label_lower}')]/following::input[1] | "
                    f"//span[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{label_lower}')]/following::input[1] | "
                    f"//div[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{label_lower}')]/following::input[1]"
                )
                
                for inp in inputs:
                    if inp.is_displayed():
                        # SKIP if already has value
                        current = (inp.get_attribute("value") or "").strip()
                        if current:
                            return True  # Already filled, don't overwrite
                        inp.send_keys(str(answer))
                        time.sleep(0.2)
                        return True
                        
            elif field_type == "textarea":
                textareas = self.driver.find_elements(By.XPATH,
                    f"//label[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{label_lower}')]/following::textarea[1]"
                )
                for ta in textareas:
                    if ta.is_displayed():
                        ta.clear()
                        ta.send_keys(str(answer))
                        return True
                        
            elif field_type == "radio":
                # Find radio by answer text
                radios = self.driver.find_elements(By.XPATH,
                    f"//input[@type='radio']/following-sibling::*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{answer.lower()}')] | "
                    f"//label[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{answer.lower()}')]/input[@type='radio']"
                )
                for radio in radios:
                    if radio.is_displayed():
                        self.driver.execute_script("arguments[0].click();", radio)
                        return True
                        
            elif field_type == "select":
                selects = self.driver.find_elements(By.CSS_SELECTOR, "select")
                for select in selects:
                    try:
                        from selenium.webdriver.support.ui import Select
                        sel = Select(select)
                        sel.select_by_visible_text(answer)
                        return True
                    except:
                        continue
                        
        except Exception as e:
            pass
        return False
    
    def _fill_form_fields_traditional(self):
        """Fill ONLY EMPTY fields - DON'T touch pre-filled fields"""
        # Load profile data
        try:
            import json
            profile_path = settings.BASE_DIR / "config" / "profile.json"
            with open(profile_path) as f:
                profile = json.load(f)
            personal = profile.get("personal", {})
            address = personal.get("address", {})
            common = profile.get("common_answers", {})
        except:
            return
        
        # Field mappings - includes JOB TITLE and COMPANY
        field_rules = [
            # Personal info
            (["email"], personal.get("email")),
            (["phone", "mobile", "tel"], personal.get("phone")),
            (["first name", "firstname"], personal.get("first_name")),
            (["last name", "lastname"], personal.get("last_name")),
            (["linkedin"], personal.get("linkedin_url")),
            (["github", "git hub", "git-hub"], personal.get("github_url")),
            (["portfolio", "website", "personal site"], personal.get("github_url")),
            (["salary", "compensation"], common.get("salary_expectation")),
            
            # JOB TITLE / CURRENT ROLE
            (["job title", "jobtitle", "current title", "position title", "role title", "current role", "current position", "most recent title"], "AI First Developer"),
            
            # COMPANY / EMPLOYER
            (["company", "employer", "current company", "current employer", "organization", "most recent company", "most recent employer"], "Gauntlet AI"),
        ]
        
        inputs = self.driver.find_elements(By.CSS_SELECTOR,
            'input[type="text"], input[type="email"], input[type="tel"], input[type="number"]'
        )
        
        for inp in inputs:
            try:
                if not inp.is_displayed():
                    continue
                
                # If field ALREADY HAS VALUE, DON'T TOUCH IT
                current_value = (inp.get_attribute("value") or "").strip()
                if current_value:
                    continue
                
                # Get context
                context = " ".join([
                    inp.get_attribute("name") or "",
                    inp.get_attribute("aria-label") or "",
                    inp.get_attribute("placeholder") or "",
                    inp.get_attribute("id") or "",
                    inp.get_attribute("data-testid") or ""
                ]).lower()
                
                # Also check parent/label text
                try:
                    parent = inp.find_element(By.XPATH, "./ancestor::div[1]")
                    context += " " + parent.text.lower()
                except:
                    pass
                
                # Only fill if empty AND we have matching data
                for keywords, value in field_rules:
                    if not value:
                        continue
                    if any(kw in context for kw in keywords):
                        inp.send_keys(str(value))
                        console.print(f"[dim]  ✓ {keywords[0]}: {value}[/dim]")
                        break
                        
            except:
                continue
        
        # Also fill any textarea fields (for job description, cover letter, etc.)
        self._fill_textarea_fields()
        
        # Handle checkboxes
        self._handle_checkboxes()
    
    def _fill_textarea_fields(self):
        """Fill textarea fields like cover letter, job description, etc."""
        textareas = self.driver.find_elements(By.CSS_SELECTOR, "textarea")
        
        for ta in textareas:
            try:
                if not ta.is_displayed():
                    continue
                
                # Skip if already has value
                current = (ta.get_attribute("value") or "").strip()
                if current:
                    continue
                
                # Get context
                context = " ".join([
                    ta.get_attribute("name") or "",
                    ta.get_attribute("aria-label") or "",
                    ta.get_attribute("placeholder") or "",
                    ta.get_attribute("id") or ""
                ]).lower()
                
                # Job description / responsibilities
                if any(word in context for word in ["description", "responsibilities", "duties", "experience"]):
                    ta.send_keys("AI First Developer at Gauntlet AI. Building AI-powered applications using Python, JavaScript, and modern web technologies. Expertise in prompt engineering, LLM integration, and full-stack development.")
                    console.print("[dim]  ✓ Filled job description[/dim]")
                
                # Cover letter / Why interested
                elif any(word in context for word in ["cover", "letter", "why", "interested", "about yourself"]):
                    ta.send_keys("I am excited about this opportunity as it aligns with my experience in AI-first development and full-stack engineering. I bring strong skills in Python, JavaScript, and building AI-powered applications.")
                    console.print("[dim]  ✓ Filled cover letter[/dim]")
                    
            except:
                continue
    
    def _ask_ai_for_field(self, field_context: str) -> str:
        """Ask AI what to fill in an unknown field"""
        try:
            import httpx
            
            prompt = f"""I'm filling a job application form. What should I put in this field?

FIELD: {field_context}

MY INFO:
- Name: Rishab Kumar
- Current Role: AI First Developer at Gauntlet AI
- Skills: Python, JavaScript, React, AI/LLM, Full Stack, Web Dev
- Location: Austin, Texas
- Experience: 2 years
- Green Card holder (no sponsorship needed)
- Email: rishirishab1@gmail.com
- Phone: 9492958727
- LinkedIn: https://www.linkedin.com/in/rishab-kumar-13b70b17a/
- GitHub: https://github.com/Rishab-Kumar09

Give me ONLY the text to fill in (no explanation). Keep it brief and professional.
If it's a number field, give just the number.
If it's yes/no, give just Yes or No."""

            response = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 100,
                    "temperature": 0.3
                },
                timeout=10
            )
            
            result = response.json()
            answer = result["choices"][0]["message"]["content"].strip()
            # Clean up the answer
            answer = answer.strip('"\'')
            return answer
            
        except Exception as e:
            console.print(f"[dim]AI error: {e}[/dim]")
            return ""
    
    def _fill_unknown_fields_with_ai(self):
        """AI fills ALL unknown fields - inputs, radios, checkboxes, dropdowns"""
        console.print("[dim]🤖 AI checking all remaining fields...[/dim]")
        
        # Collect ALL unfilled fields
        all_fields = []
        
        # ═══════════════════════════════════════════════════════════
        # 1. TEXT INPUTS & TEXTAREAS
        # ═══════════════════════════════════════════════════════════
        inputs = self.driver.find_elements(By.CSS_SELECTOR,
            'input[type="text"], input[type="number"], input[type="email"], input[type="tel"], textarea'
        )
        for inp in inputs:
            try:
                if not inp.is_displayed():
                    continue
                current = (inp.get_attribute("value") or "").strip()
                if current:
                    continue
                context = self._get_field_context(inp)
                if context:
                    all_fields.append({"element": inp, "type": "text", "context": context})
            except:
                continue
        
        # ═══════════════════════════════════════════════════════════
        # 2. RADIO BUTTONS (unanswered groups)
        # ═══════════════════════════════════════════════════════════
        fieldsets = self.driver.find_elements(By.CSS_SELECTOR, 
            "fieldset, [role='radiogroup'], .ia-Questions-item"
        )
        for fs in fieldsets:
            try:
                radios = fs.find_elements(By.CSS_SELECTOR, "input[type='radio']")
                if not radios:
                    continue
                # Skip if already answered
                if any(r.is_selected() for r in radios):
                    continue
                
                question = fs.text[:300]
                options = []
                for r in radios:
                    try:
                        label = r.find_element(By.XPATH, "./following-sibling::*|./parent::label|./ancestor::label").text
                        options.append(label.strip())
                    except:
                        pass
                
                if question and options:
                    all_fields.append({
                        "element": radios,
                        "type": "radio",
                        "context": f"QUESTION: {question}\nOPTIONS: {' | '.join(options)}"
                    })
            except:
                continue
        
        # ═══════════════════════════════════════════════════════════
        # 3. CHECKBOXES (unchecked)
        # ═══════════════════════════════════════════════════════════
        checkboxes = self.driver.find_elements(By.CSS_SELECTOR, 'input[type="checkbox"]:not(:checked)')
        for cb in checkboxes:
            try:
                if not cb.is_displayed():
                    continue
                label = ""
                try:
                    label_el = cb.find_element(By.XPATH, "./parent::label|./following-sibling::label|./ancestor::label")
                    label = label_el.text.strip()
                except:
                    pass
                if label:
                    all_fields.append({
                        "element": cb,
                        "type": "checkbox",
                        "context": f"CHECKBOX: {label}"
                    })
            except:
                continue
        
        # ═══════════════════════════════════════════════════════════
        # 4. DROPDOWNS (unselected)
        # ═══════════════════════════════════════════════════════════
        selects = self.driver.find_elements(By.CSS_SELECTOR, "select")
        for sel in selects:
            try:
                if not sel.is_displayed():
                    continue
                # Skip if already has selection
                current_val = sel.get_attribute("value")
                if current_val and current_val != "":
                    continue
                
                options = [o.text.strip() for o in sel.find_elements(By.TAG_NAME, "option") if o.text.strip()]
                context = self._get_field_context(sel)
                
                if options:
                    all_fields.append({
                        "element": sel,
                        "type": "dropdown",
                        "context": f"{context}\nOPTIONS: {' | '.join(options[:15])}"
                    })
            except:
                continue
        
        if not all_fields:
            return
        
        # ═══════════════════════════════════════════════════════════
        # ASK AI FOR ALL FIELDS AT ONCE
        # ═══════════════════════════════════════════════════════════
        fields_prompt = "\n\n".join([f"FIELD {i+1} ({f['type'].upper()}): {f['context']}" for i, f in enumerate(all_fields)])
        
        try:
            import httpx
            import json
            
            prompt = f"""Fill these job application fields. I am:
- Rishab Kumar, AI First Developer at Gauntlet AI
- Skills: Python, JavaScript, React, AI/LLM, Full Stack
- Location: Austin, Texas, USA
- Experience: 2 years
- GREEN CARD HOLDER - NO SPONSORSHIP NEEDED
- Authorized to work in US: YES
- Email: rishirishab1@gmail.com | Phone: 9492958727
- LinkedIn: https://www.linkedin.com/in/rishab-kumar-13b70b17a/
- GitHub: https://github.com/Rishab-Kumar09

FIELDS TO FILL:
{fields_prompt}

Return JSON array:
[
  {{"field": 1, "answer": "value"}},
  {{"field": 2, "answer": "Yes"}},
  ...
]

RULES:
- For TEXT: give the value to type
- For RADIO: give EXACT option text to select
- For CHECKBOX: "check" to check it, "skip" to leave unchecked
- For DROPDOWN: give EXACT option text to select
- Sponsorship questions → NO
- Work authorization → YES
- Keep answers brief and professional"""

            response = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 800,
                    "temperature": 0.2
                },
                timeout=20
            )
            
            result = response.json()
            content = result["choices"][0]["message"]["content"]
            
            # Parse JSON
            json_start = content.find("[")
            json_end = content.rfind("]") + 1
            if json_start >= 0 and json_end > json_start:
                answers = json.loads(content[json_start:json_end])
            else:
                return
            
            # Fill each field with AI's answer
            for ans in answers:
                try:
                    idx = ans.get("field", 1) - 1
                    answer = str(ans.get("answer", "")).strip()
                    
                    if idx >= len(all_fields) or not answer:
                        continue
                    
                    field = all_fields[idx]
                    elem = field["element"]
                    field_type = field["type"]
                    
                    if field_type == "text":
                        elem.send_keys(answer)
                        console.print(f"[green]  ✓ AI text: {answer[:40]}[/green]")
                        
                    elif field_type == "radio":
                        for radio in elem:
                            try:
                                label = radio.find_element(By.XPATH, 
                                    "./following-sibling::*|./parent::label|./ancestor::label"
                                ).text.lower().strip()
                                if answer.lower() in label or label in answer.lower():
                                    self.driver.execute_script("arguments[0].click();", radio)
                                    console.print(f"[green]  ✓ AI radio: {answer}[/green]")
                                    break
                            except:
                                continue
                                
                    elif field_type == "checkbox":
                        if answer.lower() in ["check", "yes", "true"]:
                            self.driver.execute_script("arguments[0].click();", elem)
                            console.print(f"[green]  ✓ AI checked[/green]")
                            
                    elif field_type == "dropdown":
                        from selenium.webdriver.support.ui import Select
                        sel = Select(elem)
                        # Try exact match first
                        try:
                            sel.select_by_visible_text(answer)
                            console.print(f"[green]  ✓ AI dropdown: {answer}[/green]")
                        except:
                            # Try partial match
                            for opt in sel.options:
                                if answer.lower() in opt.text.lower():
                                    sel.select_by_visible_text(opt.text)
                                    console.print(f"[green]  ✓ AI dropdown: {opt.text}[/green]")
                                    break
                                    
                except Exception as e:
                    continue
                    
        except Exception as e:
            console.print(f"[dim]AI fill error: {e}[/dim]")
    
    def _get_field_context(self, elem) -> str:
        """Get context about a form field"""
        parts = []
        for attr in ["name", "aria-label", "placeholder", "id"]:
            val = elem.get_attribute(attr)
            if val:
                parts.append(val)
        
        # Try to get label
        try:
            label = elem.find_element(By.XPATH, "./preceding::label[1]|./ancestor::label")
            if label and label.text:
                parts.append(label.text)
        except:
            pass
        
        return " | ".join(parts) if parts else ""
    
    def _handle_checkboxes(self):
        """Handle checkbox fields in application"""
        try:
            checkboxes = self.driver.find_elements(By.CSS_SELECTOR, 
                'input[type="checkbox"]:not(:checked)'
            )
            
            for cb in checkboxes:
                try:
                    if not cb.is_displayed():
                        continue
                    
                    # Get label/context
                    label = ""
                    try:
                        label_el = cb.find_element(By.XPATH, "./parent::label | ./following-sibling::label | ./ancestor::label")
                        label = label_el.text.lower()
                    except:
                        pass
                    
                    # Check boxes for agreements, acknowledgments, etc.
                    should_check = any(word in label for word in [
                        "agree", "acknowledge", "confirm", "accept", "certify",
                        "understand", "consent", "authorize", "terms"
                    ])
                    
                    # DON'T check promotional/marketing boxes
                    should_skip = any(word in label for word in [
                        "marketing", "newsletter", "promotional", "receive email",
                        "subscribe", "offers", "follow"
                    ])
                    
                    if should_check and not should_skip:
                        self.driver.execute_script("arguments[0].click();", cb)
                        console.print(f"[dim]  ☑ Checked: {label[:30]}...[/dim]")
                        
                except:
                    continue
        except:
            pass
    
    def _handle_radio_buttons_smart(self):
        """Smart radio button handling - GREEN CARD HOLDER (No sponsorship needed)"""
        try:
            # Find all radio groups
            fieldsets = self.driver.find_elements(By.CSS_SELECTOR, 
                "fieldset, [role='radiogroup'], .ia-Questions-item, div:has(input[type='radio'])"
            )
            
            for fieldset in fieldsets:
                try:
                    question_text = fieldset.text.lower()
                    radios = fieldset.find_elements(By.CSS_SELECTOR, "input[type='radio']")
                    
                    if not radios:
                        continue
                    
                    # Already answered?
                    if any(r.is_selected() for r in radios):
                        continue
                    
                    # ═══════════════════════════════════════════════════════
                    # SPONSORSHIP QUESTIONS → ALWAYS SELECT "NO"
                    # ═══════════════════════════════════════════════════════
                    is_sponsorship_question = any(word in question_text for word in [
                        "sponsor", "sponsorship", "visa", "h1b", "h-1b", "immigration"
                    ])
                    
                    if is_sponsorship_question:
                        # Find and click "No" radio
                        for radio in radios:
                            try:
                                label = ""
                                try:
                                    label_el = radio.find_element(By.XPATH, 
                                        "./following-sibling::* | ./parent::label | ./ancestor::label"
                                    )
                                    label = label_el.text.lower()
                                except:
                                    pass
                                
                                if "no" in label:
                                    self.driver.execute_script("arguments[0].click();", radio)
                                    console.print(f"[green]  ✓ Sponsorship: NO (Green Card holder)[/green]")
                                    break
                            except:
                                continue
                        continue  # Move to next question
                    
                    # ═══════════════════════════════════════════════════════
                    # WORK AUTHORIZATION → ALWAYS SELECT "YES"
                    # ═══════════════════════════════════════════════════════
                    is_auth_question = any(word in question_text for word in [
                        "authorized", "legally", "eligible to work", "lawfully", "legal right"
                    ])
                    
                    if is_auth_question:
                        for radio in radios:
                            try:
                                label = ""
                                try:
                                    label_el = radio.find_element(By.XPATH, 
                                        "./following-sibling::* | ./parent::label | ./ancestor::label"
                                    )
                                    label = label_el.text.lower()
                                except:
                                    pass
                                
                                if "yes" in label:
                                    self.driver.execute_script("arguments[0].click();", radio)
                                    console.print(f"[green]  ✓ Work Authorization: YES[/green]")
                                    break
                            except:
                                continue
                        continue
                    
                    # ═══════════════════════════════════════════════════════
                    # OTHER QUESTIONS - Use smart answer
                    # ═══════════════════════════════════════════════════════
                    answer = self._get_smart_answer(question_text)
                    
                    for radio in radios:
                        try:
                            label_el = radio.find_element(By.XPATH, 
                                "./following-sibling::* | ./parent::label | ./ancestor::label"
                            )
                            label_text = label_el.text.lower()
                            
                            if answer.lower() in label_text or label_text.startswith(answer.lower()):
                                self.driver.execute_script("arguments[0].click();", radio)
                                console.print(f"[dim]  Selected: {label_text[:30]}[/dim]")
                                break
                        except:
                            continue
                except:
                    continue
        except:
            pass
    
    def _get_smart_answer(self, question: str) -> str:
        """Get smart answer based on question context - GREEN CARD HOLDER"""
        question = question.lower()
        
        # ═══════════════════════════════════════════════════════════
        # SPONSORSHIP - ALWAYS NO (I have Green Card)
        # ═══════════════════════════════════════════════════════════
        if any(word in question for word in ["sponsor", "sponsorship", "visa", "h1b", "h-1b"]):
            return "no"
        
        # Do you NEED/REQUIRE sponsorship? → NO
        if "need" in question and ("sponsor" in question or "visa" in question):
            return "no"
        if "require" in question and ("sponsor" in question or "visa" in question):
            return "no"
        
        # ═══════════════════════════════════════════════════════════
        # WORK AUTHORIZATION - ALWAYS YES (Green Card)
        # ═══════════════════════════════════════════════════════════
        if "authorized" in question or "legally" in question or "eligible to work" in question:
            return "yes"
        if "work in" in question and ("us" in question or "united states" in question):
            return "yes"
        if "lawfully" in question or "legal right" in question:
            return "yes"
        
        # ═══════════════════════════════════════════════════════════
        # LOCATION
        # ═══════════════════════════════════════════════════════════
        if "located" in question or "country" in question or "where are you" in question:
            return "united states"
        if "current location" in question or "reside" in question:
            return "austin"
        
        # ═══════════════════════════════════════════════════════════
        # OTHER COMMON QUESTIONS
        # ═══════════════════════════════════════════════════════════
        # Experience
        if "experience" in question and "year" in question:
            return "2"
        
        # Clearance
        if "clearance" in question or "secret" in question:
            return "no"
        
        # Remote/relocation
        if "remote" in question or "reloca" in question or "willing to" in question:
            return "yes"
        
        # Start date
        if "start" in question or "available" in question or "begin" in question:
            return "immediately"
        
        # 18+ / Background check
        if "18" in question or "background" in question or "drug" in question:
            return "yes"
        
        # Default
        return "yes"
    
    def _handle_dropdowns_smart(self):
        """Smart dropdown handling"""
        try:
            from selenium.webdriver.support.ui import Select
            
            selects = self.driver.find_elements(By.CSS_SELECTOR, "select")
            
            for select_el in selects:
                try:
                    if not select_el.is_displayed():
                        continue
                    
                    # Check if already selected
                    if select_el.get_attribute("value"):
                        continue
                    
                    select = Select(select_el)
                    options = select.options
                    
                    # Get context
                    select_id = (select_el.get_attribute("id") or "").lower()
                    select_name = (select_el.get_attribute("name") or "").lower()
                    
                    # Try to select best option
                    best_options = ["united states", "yes", "2-3 years", "2 years", "immediately"]
                    
                    for best in best_options:
                        for opt in options:
                            if best in opt.text.lower():
                                select.select_by_visible_text(opt.text)
                                console.print(f"[dim]  Dropdown: {opt.text[:30]}[/dim]")
                                break
                        else:
                            continue
                        break
                    else:
                        # Select first non-empty option
                        if len(options) > 1:
                            select.select_by_index(1)
                            
                except:
                    continue
        except:
            pass
    
    def _handle_resume_upload(self):
        """Handle resume file upload - WAIT for it to process"""
        try:
            file_input = self.driver.find_element(By.CSS_SELECTOR, 'input[type="file"]')
            resume_path = settings.RESUMES_DIR / "resume.pdf"
            if resume_path.exists():
                file_input.send_keys(str(resume_path))
                console.print("[green]✓ Resume uploaded[/green]")
                console.print("[dim]Waiting for resume to process...[/dim]")
                time.sleep(5)  # Wait 5 seconds for resume to upload/process
        except Exception as e:
            pass
        
        # Scroll down after resume step
        self._scroll_to_continue()
    
    def _click_continue_button(self):
        """Find and click Continue/Next/Submit button - WAIT after submit"""
        # Scroll to reveal buttons
        for _ in range(3):
            self.driver.execute_script("window.scrollBy(0, 300);")
            time.sleep(0.2)
        
        time.sleep(0.5)
        
        # Button selectors - Submit first (higher priority)
        button_selectors = [
            ("xpath", "//button[contains(text(), 'Submit your application')]"),
            ("xpath", "//button[contains(text(), 'Submit')]"),
            ("css", "button[data-testid='ia-continueButton']"),
            ("css", "button.ia-continueButton"),
            ("xpath", "//button[contains(text(), 'Continue')]"),
            ("xpath", "//button[contains(text(), 'Next')]"),
            ("xpath", "//span[contains(text(), 'Continue')]/ancestor::button"),
            ("xpath", "//button[@type='submit']"),
        ]
        
        for selector_type, selector in button_selectors:
            try:
                if selector_type == "css":
                    btns = self.driver.find_elements(By.CSS_SELECTOR, selector)
                else:
                    btns = self.driver.find_elements(By.XPATH, selector)
                
                for btn in btns:
                    if btn.is_displayed() and btn.is_enabled():
                        self.driver.execute_script(
                            "arguments[0].scrollIntoView({block: 'center'});", btn
                        )
                        time.sleep(0.3)
                        
                        btn_text = btn.text.lower()
                        self.driver.execute_script("arguments[0].click();", btn)
                        console.print(f"[green]✓ Clicked: {btn.text or 'Button'}[/green]")
                        
                        # WAIT LONGER for Submit buttons
                        if "submit" in btn_text:
                            console.print("[dim]Waiting for submission to complete...[/dim]")
                            time.sleep(5)  # 5 seconds for submit
                        else:
                            time.sleep(2)  # 2 seconds for continue
                        return True
            except:
                continue
        
        console.print("[dim]No button found[/dim]")
        return False
    
    def _scroll_to_continue(self):
        """Scroll down to find Continue/Next/Submit button"""
        try:
            # Scroll down the page
            self.driver.execute_script("window.scrollBy(0, 500);")
            time.sleep(0.3)
            
            # Try to find and scroll to Continue button specifically
            continue_buttons = [
                "//button[contains(text(), 'Continue')]",
                "//button[contains(text(), 'Next')]",
                "//button[contains(text(), 'Submit')]",
                "//button[contains(@class, 'continue')]",
                "//button[contains(@data-testid, 'continue')]",
                "//a[contains(text(), 'Continue')]",
            ]
            
            for xpath in continue_buttons:
                try:
                    btn = self.driver.find_element(By.XPATH, xpath)
                    # Scroll button into view
                    self.driver.execute_script(
                        "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", 
                        btn
                    )
                    time.sleep(0.5)
                    console.print("[dim]Scrolled to Continue button[/dim]")
                    return
                except:
                    continue
            
            # If no specific button found, scroll to bottom
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(0.3)
            
        except Exception as e:
            pass
    
    def run(self, max_applications: int = None):
        """Main loop - KEEP GOING until target reached"""
        max_applications = max_applications or db.get_remaining_today("indeed")
        
        if max_applications <= 0:
            console.print("[yellow]⊘ Daily limit reached for Indeed[/yellow]")
            return
        
        console.print(f"[bold yellow]━━━ Indeed Bot ━━━[/bold yellow]")
        console.print(f"[yellow]🎯 Target: {max_applications} applications - WILL NOT STOP UNTIL REACHED[/yellow]")
        
        self.start()
        applied_count = 0
        total_jobs_seen = 0
        round_number = 0
        
        # KEEP TRYING until target reached
        while applied_count < max_applications:
            round_number += 1
            console.print(f"\n[bold cyan]━━━ Round {round_number} ━━━[/bold cyan]")
            console.print(f"[cyan]Progress: {applied_count}/{max_applications}[/cyan]")
            
            for title_idx, job_title in enumerate(settings.JOB_TITLES):
                if applied_count >= max_applications:
                    break
                
                console.print(f"\n[bold yellow]━━━ Job Title {title_idx + 1}/{len(settings.JOB_TITLES)}: {job_title} ━━━[/bold yellow]")
                
                jobs_found_for_title = 0
                skipped_for_title = 0
                
                # Search multiple pages for this title
                for page in range(5):  # 5 pages per title, then move to next title
                    if applied_count >= max_applications:
                        break
                    
                    console.print(f"\n[dim]Searching: {job_title} (page {page + 1}/5)[/dim]")
                    
                    try:
                        jobs = self.search_jobs(job_title, page=page)
                    except Exception as e:
                        console.print(f"[red]Search error: {e}[/red]")
                        # Browser might have crashed - try to restart
                        try:
                            self.start()
                        except:
                            pass
                        continue
                    
                    if not jobs:
                        console.print(f"[dim]No more jobs for '{job_title}'[/dim]")
                        break
                    
                    jobs_found_for_title += len(jobs)
                    
                    for job in jobs:
                        if applied_count >= max_applications:
                            break
                        
                        total_jobs_seen += 1
                        
                        try:
                            success = self.apply_to_job(job)
                        except Exception as e:
                            if "invalid session" in str(e).lower():
                                console.print(f"[red]Browser crashed! Restarting...[/red]")
                                try:
                                    self.start()
                                except:
                                    pass
                            skipped_for_title += 1
                            continue
                        
                        if success:
                            applied_count += 1
                            skipped_for_title = 0  # Reset skip counter on success
                            console.print(f"[bold green]✓ APPLIED {applied_count}/{max_applications}[/bold green]")
                        else:
                            skipped_for_title += 1
                        
                        # If too many skips for this title, move to next
                        if skipped_for_title >= 15:
                            console.print(f"[yellow]15 skips for '{job_title}', trying next title[/yellow]")
                            break
                        
                        time.sleep(2)
                    
                    # If too many skips, break out of page loop
                    if skipped_for_title >= 15:
                        break
                
                console.print(f"[dim]'{job_title}': {jobs_found_for_title} jobs found, moving to next title[/dim]")
            
            # After going through all titles, check progress
            if applied_count < max_applications:
                console.print(f"\n[yellow]Completed round {round_number}: {applied_count}/{max_applications}[/yellow]")
                console.print(f"[yellow]Total jobs seen: {total_jobs_seen}[/yellow]")
                
                if total_jobs_seen > 500:
                    console.print(f"[yellow]Seen 500+ jobs, may have exhausted listings[/yellow]")
                    break
                
                console.print(f"[cyan]Starting another round...[/cyan]")
                time.sleep(5)
        
        console.print(f"\n[bold green]━━━ Indeed Complete ━━━[/bold green]")
        console.print(f"[bold green]✓ Applied: {applied_count}/{max_applications}[/bold green]")
        console.print(f"[dim]Total jobs processed: {total_jobs_seen}[/dim]")
        browser_manager.close()


# Export instance
indeed_bot = IndeedBot()
