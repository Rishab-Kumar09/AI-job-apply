"""
LinkedIn job search and Easy Apply automation (Selenium + undetected-chromedriver)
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


class LinkedInBot:
    """Automate LinkedIn job search and Easy Apply"""
    
    def __init__(self):
        self.driver = None
        self.base_url = "https://www.linkedin.com"
    
    def start(self):
        """Initialize browser and login"""
        self.driver = browser_manager.start("linkedin")
        self._login()
    
    def _hide_messaging_permanently(self):
        """Inject CSS to permanently hide ALL messaging on LinkedIn"""
        css_hide = """
        var style = document.createElement('style');
        style.id = 'hide-messaging-style';
        
        // Remove old style if exists
        var oldStyle = document.getElementById('hide-messaging-style');
        if (oldStyle) oldStyle.remove();
        
        style.innerHTML = `
            /* Hide the messaging panel/sidebar completely */
            .msg-overlay-list-bubble,
            .msg-overlay-conversation-bubble,
            .msg-overlay-bubble-header,
            .msg-s-overlay,
            .msg-overlay,
            .msg-form,
            .msg-convo-wrapper,
            .msg-overlay-container,
            
            /* The right sidebar messaging panel */
            aside.msg-overlay-list-bubble,
            div.msg-overlay-list-bubble,
            .msg-overlay-list-bubble__default-conversation-container,
            .msg-overlay-bubble-header__container,
            
            /* All messaging overlays */
            [class*="msg-overlay"],
            [class*="msg-convo"],
            [class*="msg-form"],
            
            /* The entire messaging aside */
            aside[aria-label*="Messaging"],
            aside[aria-label*="messaging"],
            div[data-control-name*="overlay"],
            
            /* Messaging bubble/panel */
            .application-outlet + aside,
            .scaffold-layout__aside .msg-overlay-list-bubble,
            
            /* LinkedIn messaging widget */
            #msg-overlay,
            .global-nav__me-content + div {
                display: none !important;
                visibility: hidden !important;
                pointer-events: none !important;
                opacity: 0 !important;
                width: 0 !important;
                height: 0 !important;
                overflow: hidden !important;
            }
        `;
        document.head.appendChild(style);
        
        // Also try to remove the elements entirely
        var msgElements = document.querySelectorAll('.msg-overlay-list-bubble, [class*="msg-overlay"]');
        msgElements.forEach(function(el) {
            el.remove();
        });
        
        return 'Messaging completely hidden';
        """
        try:
            self.driver.execute_script(css_hide)
        except:
            pass
    
    def _login(self):
        """Check LinkedIn login - should already be logged in via Edge profile"""
        self.driver.get(f"{self.base_url}/feed")
        time.sleep(3)
        
        # Hide messaging permanently
        self._hide_messaging_permanently()
        
        # Check if already logged in (using your Edge profile)
        try:
            self.driver.find_element(By.CSS_SELECTOR, ".global-nav__me, .feed-identity-module")
            console.print("[green]✓ Already logged in to LinkedIn![/green]")
            return
        except NoSuchElementException:
            pass
        
        # Not logged in - need manual login
        console.print("\n[bold yellow]⚠ Not logged in to LinkedIn[/bold yellow]")
        console.print("[dim]Please login in the browser window (Google login works!)[/dim]")
        console.print("[dim]Press ENTER when done...[/dim]\n")
        
        self.driver.get(f"{self.base_url}/login")
        input("Press ENTER after logging in to LinkedIn: ")
        
        browser_manager.save_cookies("linkedin")
    
    def search_jobs(self, job_title: str, location: str = None, page: int = 0) -> list[dict]:
        """Search for jobs matching criteria with pagination"""
        # Keep messaging hidden
        self._hide_messaging_permanently()
        self._close_messaging()
        
        location = location or settings.JOB_LOCATION
        
        # Build search URL with Easy Apply filter and pagination
        start = page * 25  # LinkedIn shows ~25 jobs per page
        search_url = (
            f"{self.base_url}/jobs/search/?"
            f"keywords={job_title.replace(' ', '%20')}"
            f"&location={location.replace(' ', '%20')}"
            f"&f_AL=true"  # Easy Apply filter
            f"&f_TPR=r604800"  # Posted in last 7 days (more results)
            f"&start={start}"  # Pagination
        )
        
        if settings.REMOTE_ONLY:
            search_url += "&f_WT=2"  # Remote filter
        
        console.print(f"[blue]→ Searching: {job_title} in {location} (page {page + 1})[/blue]")
        self.driver.get(search_url)
        time.sleep(3)
        
        jobs = []
        
        try:
            # Scroll to load more jobs
            for _ in range(3):
                self.driver.execute_script("window.scrollBy(0, 500)")
                time.sleep(1)
            
            # Get job cards
            job_cards = self.driver.find_elements(By.CSS_SELECTOR, ".job-card-container")
            
            for card in job_cards[:30]:
                try:
                    job = self._extract_job_data(card)
                    if job:
                        jobs.append(job)
                except Exception:
                    continue
            
            console.print(f"[green]✓ Found {len(jobs)} Easy Apply jobs[/green]")
            
        except Exception as e:
            console.print(f"[red]Error searching jobs: {e}[/red]")
        
        return jobs
    
    def _extract_job_data(self, card) -> dict | None:
        """Extract job details from a job card"""
        try:
            # Try multiple selectors for job ID
            job_id = card.get_attribute("data-job-id")
            if not job_id:
                try:
                    link = card.find_element(By.CSS_SELECTOR, "a[href*='/jobs/view/']")
                    href = link.get_attribute("href")
                    job_id = href.split("/jobs/view/")[1].split("/")[0].split("?")[0]
                except:
                    return None
            
            # Try multiple selectors for title
            title = ""
            title_selectors = [
                ".job-card-list__title",
                ".job-card-list__title--link",
                "a.job-card-container__link",
                ".artdeco-entity-lockup__title",
                "strong",
                "a[data-control-name='job_card_title']"
            ]
            for selector in title_selectors:
                try:
                    el = card.find_element(By.CSS_SELECTOR, selector)
                    title = el.text.strip()
                    if title:
                        break
                except:
                    continue
            
            # Try multiple selectors for company
            company = ""
            company_selectors = [
                ".job-card-container__primary-description",
                ".job-card-container__company-name",
                ".artdeco-entity-lockup__subtitle",
                "span.job-card-container__primary-description"
            ]
            for selector in company_selectors:
                try:
                    el = card.find_element(By.CSS_SELECTOR, selector)
                    company = el.text.strip()
                    if company:
                        break
                except:
                    continue
            
            # Get location
            location = ""
            try:
                loc_el = card.find_element(By.CSS_SELECTOR, ".job-card-container__metadata-item, .artdeco-entity-lockup__caption")
                location = loc_el.text.strip()
            except:
                pass
            
            if not title:
                return None
            
            return {
                "id": job_id,
                "title": title,
                "company": company,
                "location": location,
                "url": f"{self.base_url}/jobs/view/{job_id}",
                "platform": "linkedin",
                "easy_apply": True
            }
        except:
            return None
    
    def _save_job_for_later(self, job: dict):
        """Save a job to apply later when stuck"""
        try:
            # Find and click Save button
            save_btns = self.driver.find_elements(By.XPATH,
                "//button[contains(@aria-label, 'Save')] | "
                "//button[contains(., 'Save')] | "
                "//button[contains(@class, 'jobs-save-button')]"
            )
            for btn in save_btns:
                if btn.is_displayed() and "save" in btn.text.lower():
                    self.driver.execute_script("arguments[0].click();", btn)
                    console.print(f"[yellow]💾 Saved job for later: {job['title']}[/yellow]")
                    return True
        except:
            pass
        return False
    
    def _close_application_modal(self):
        """Close the Easy Apply modal if stuck"""
        try:
            # Try clicking X button
            close_btns = self.driver.find_elements(By.CSS_SELECTOR,
                ".artdeco-modal__dismiss, "
                "[data-test-modal-close-btn], "
                "button[aria-label='Dismiss']"
            )
            for btn in close_btns:
                if btn.is_displayed():
                    btn.click()
                    time.sleep(0.5)
                    
            # Confirm discard if dialog appears
            discard_btns = self.driver.find_elements(By.XPATH,
                "//button[contains(., 'Discard')] | "
                "//button[contains(., 'discard')]"
            )
            for btn in discard_btns:
                if btn.is_displayed():
                    btn.click()
                    time.sleep(0.5)
        except:
            pass
    
    def apply_to_job(self, job: dict) -> bool:
        """Apply to a single job using Easy Apply - with timeout and save fallback"""
        job_id = job["id"]
        start_time = time.time()
        MAX_APPLICATION_TIME = 120  # 2 minutes max per application
        
        # Check if already applied (exact job)
        if db.job_already_applied("linkedin", job_id):
            console.print(f"[yellow]⊘ Already applied: {job['title']}[/yellow]")
            return False
        
        # Check if already applied to same company + title (different city)
        if db.already_applied_to_company_title(job.get("company", ""), job.get("title", "")):
            console.print(f"[yellow]⊘ Might have applied to {job['company']} for similar role[/yellow]")
            # Save it anyway in case the check was wrong
            self._save_job_for_later(job)
            console.print(f"[yellow]💾 Saved just in case[/yellow]")
            return False
        
        # Use AI Vision to decide if this job is relevant
        console.print("[dim]🤖 AI analyzing if job matches your preferences...[/dim]")
        should_apply, reason = job_filter.should_apply_with_vision(self.driver, job)
        if not should_apply:
            console.print(f"[yellow]⊘ AI Decision: {reason}[/yellow]")
            # SAVE the job instead of just skipping - can review later
            self._save_job_for_later(job)
            db.save_application("linkedin", job_id, job["title"], job["company"],
                              job["location"], job["url"], status="saved", error=f"Saved for review: {reason}")
            console.print(f"[yellow]💾 Saved for later review[/yellow]")
            return False
        
        console.print(f"[green]{reason}[/green]")
        
        console.print(f"[blue]→ Applying: {job['title']} at {job['company']}[/blue]")
        
        try:
            # Navigate to job page
            self.driver.get(job["url"])
            time.sleep(3)
            
            # HIDE MESSAGING COMPLETELY
            self._close_messaging()
            console.print("[dim]Messaging UI hidden[/dim]")
            
            # Dismiss any popups first
            browser_manager.dismiss_popups()
            time.sleep(1)
            
            # Use Vision AI to analyze the job page
            console.print("[dim]🔍 Analyzing job page with Vision AI...[/dim]")
            vision_result = vision_helper.analyze_page(self.driver, "Find the Easy Apply button on this job posting")
            
            action = vision_result.get("action", "")
            target_text = vision_result.get("target_text", "Easy Apply")
            is_easy_apply = vision_result.get("is_easy_apply", True)
            
            console.print(f"[dim]Vision AI: {action} - {vision_result.get('reason', '')}[/dim]")
            
            # Skip if not Easy Apply
            if is_easy_apply == False or action == "skip":
                console.print(f"[yellow]⊘ Skipped: {vision_result.get('reason', 'Not Easy Apply')}[/yellow]")
                db.save_application("linkedin", job_id, job["title"], job["company"],
                                  job["location"], job["url"], status="skipped", error="Not Easy Apply")
                return False
            
            # Close any messaging popups first
            try:
                msg_close_btns = self.driver.find_elements(By.CSS_SELECTOR, 
                    ".msg-overlay-bubble-header__control, .msg-overlay-list-bubble__close-btn, .artdeco-modal__dismiss")
                for btn in msg_close_btns:
                    if btn.is_displayed():
                        btn.click()
                        time.sleep(0.5)
            except:
                pass
            
            # Dismiss any other popups
            browser_manager.dismiss_popups()
            time.sleep(1)
            
            # Find Easy Apply button - VERY SPECIFIC selectors
            easy_apply_btn = None
            
            # These selectors are ONLY for the Easy Apply button, not other elements
            button_selectors = [
                # Most specific - the actual Easy Apply button
                "button.jobs-apply-button[aria-label*='Easy Apply']",
                "button.jobs-apply-button",
                ".jobs-apply-button--top-card button.jobs-apply-button",
                ".jobs-s-apply button.jobs-apply-button",
                
                # With Easy Apply text specifically
                "//button[contains(@class, 'jobs-apply-button') and contains(., 'Easy Apply')]",
                "//button[@aria-label and contains(@aria-label, 'Easy Apply')]",
                
                # Backup - but be careful
                "//button[contains(@class, 'jobs-apply') and not(contains(@class, 'save'))]",
            ]
            
            for selector in button_selectors:
                try:
                    if selector.startswith("//"):
                        elements = self.driver.find_elements(By.XPATH, selector)
                    else:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    
                    for el in elements:
                        if el.is_displayed():
                            btn_text = el.text.lower()
                            # Make sure it's Easy Apply, not Save or something else
                            if "easy apply" in btn_text or "apply" in btn_text:
                                easy_apply_btn = el
                                break
                    if easy_apply_btn:
                        break
                except:
                    continue
            
            if not easy_apply_btn:
                console.print("[yellow]⊘ No Easy Apply button found[/yellow]")
                return False
            
            # Scroll to button to make sure it's visible
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", easy_apply_btn)
            time.sleep(0.5)
            
            console.print(f"[green]→ Clicking Easy Apply button[/green]")
            
            # Use JavaScript click to avoid click interception
            self.driver.execute_script("arguments[0].click();", easy_apply_btn)
            time.sleep(2)
            
            # Close any messaging popup that might have opened (wrong click)
            try:
                msg_close = self.driver.find_element(By.CSS_SELECTOR, ".msg-overlay-bubble-header__control, .msg-form__footer-action--btn-close")
                if msg_close.is_displayed():
                    msg_close.click()
                    console.print("[yellow]Closed messaging popup - retrying Easy Apply...[/yellow]")
                    time.sleep(1)
                    # Try clicking Easy Apply again
                    self.driver.execute_script("arguments[0].click();", easy_apply_btn)
                    time.sleep(2)
            except:
                pass
            
            # Check for RATE LIMIT message from LinkedIn
            try:
                page_text = self.driver.page_source.lower()
                if "limit daily submissions" in page_text or "apply tomorrow" in page_text or "prevent bots" in page_text:
                    console.print("\n[bold red]━━━ LINKEDIN RATE LIMIT REACHED ━━━[/bold red]")
                    console.print("[red]LinkedIn says: 'We limit daily submissions to prevent bots'[/red]")
                    console.print("[yellow]Stop for today. Try again tomorrow![/yellow]")
                    
                    # Save this job
                    self._save_job_for_later(job)
                    db.save_application("linkedin", job_id, job["title"], job["company"],
                                      job["location"], job["url"], status="rate_limited",
                                      error="LinkedIn daily limit reached")
                    
                    # Return special value to stop the bot
                    raise Exception("RATE_LIMIT_REACHED")
            except Exception as e:
                if "RATE_LIMIT_REACHED" in str(e):
                    raise
            
            # Verify that Easy Apply modal opened (not messaging)
            try:
                modal = self.driver.find_element(By.CSS_SELECTOR, ".jobs-easy-apply-modal, .jobs-easy-apply-content, [data-test-modal-id='easy-apply-modal']")
                if modal.is_displayed():
                    console.print("[green]✓ Easy Apply modal opened![/green]")
            except:
                console.print("[yellow]⚠ Modal might not have opened, checking with Vision AI...[/yellow]")
                check = vision_helper.analyze_page(self.driver, "Did an Easy Apply form/modal open, or is this still the job page?")
                if "modal" not in check.get("reason", "").lower() and check.get("page_type") != "application_form":
                    console.print("[red]Easy Apply modal did not open[/red]")
                    return False
            
            # Handle the application modal with timeout
            applied = self._fill_application_form(start_time, MAX_APPLICATION_TIME)
            
            if applied:
                db.save_application("linkedin", job_id, job["title"], job["company"],
                                  job["location"], job["url"], status="applied")
                console.print(f"[green]✓ Applied: {job['title']}[/green]")
                
                # Random delay before next application
                browser_manager.random_delay()
                return True
            else:
                # If failed, try to save the job for later
                self._close_application_modal()
                self._save_job_for_later(job)
                db.save_application("linkedin", job_id, job["title"], job["company"],
                                  job["location"], job["url"], status="saved",
                                  error="Stuck - saved for later")
                console.print(f"[yellow]→ Moving to next job...[/yellow]")
                return False
                
        except Exception as e:
            console.print(f"[red]✗ Error applying: {e}[/red]")
            # Try to save and move on
            self._close_application_modal()
            self._save_job_for_later(job)
            db.save_application("linkedin", job_id, job["title"], job["company"],
                              job["location"], job["url"], status="failed", error=str(e))
            console.print(f"[yellow]→ Moving to next job...[/yellow]")
            return False
    
    def _get_modal(self):
        """Get the Easy Apply modal element - ALL interactions must be within this"""
        modal_selectors = [
            ".jobs-easy-apply-modal",
            ".jobs-easy-apply-content", 
            "[data-test-modal-id='easy-apply-modal']",
            ".artdeco-modal--layer-default",
            ".artdeco-modal__content"
        ]
        for selector in modal_selectors:
            try:
                modal = self.driver.find_element(By.CSS_SELECTOR, selector)
                if modal.is_displayed():
                    return modal
            except:
                continue
        return None
    
    def _close_messaging(self):
        """COMPLETELY REMOVE messaging from the page"""
        
        # Re-inject the hide CSS
        self._hide_messaging_permanently()
        
        # REMOVE all messaging elements from DOM
        remove_messaging_js = """
        // Remove ALL messaging elements
        var selectors = [
            '.msg-overlay-list-bubble',
            '.msg-overlay-conversation-bubble', 
            '.msg-overlay',
            '[class*="msg-overlay"]',
            '.msg-form',
            '.msg-convo-wrapper',
            'aside.msg-overlay-list-bubble'
        ];
        
        selectors.forEach(function(sel) {
            var elements = document.querySelectorAll(sel);
            elements.forEach(function(el) {
                // Don't remove if it's inside Easy Apply modal
                if (!el.closest('.jobs-easy-apply-modal')) {
                    el.style.cssText = 'display:none!important;visibility:hidden!important;width:0!important;height:0!important;overflow:hidden!important;pointer-events:none!important;position:absolute!important;left:-9999px!important;';
                }
            });
        });
        
        return 'Messaging removed';
        """
        
        try:
            self.driver.execute_script(remove_messaging_js)
        except:
            pass
        
        # Press Escape multiple times to close any popup
        try:
            from selenium.webdriver.common.keys import Keys
            body = self.driver.find_element(By.TAG_NAME, "body")
            for _ in range(3):
                body.send_keys(Keys.ESCAPE)
                time.sleep(0.1)
        except:
            pass
    
    def _fill_application_form(self, start_time: float = None, max_time: int = 120) -> bool:
        """Fill out the Easy Apply form using Vision AI for each step"""
        max_steps = 15
        start_time = start_time or time.time()
        stuck_counter = 0
        last_page_source = ""
        
        for step in range(max_steps):
            # CHECK TIMEOUT - if taking too long, give up and save job
            elapsed = time.time() - start_time
            if elapsed > max_time:
                console.print(f"[yellow]⏱ Timeout ({int(elapsed)}s) - saving job and moving on[/yellow]")
                return False
            
            time.sleep(2)
            console.print(f"[cyan]━━━ Step {step + 1} ({int(elapsed)}s) ━━━[/cyan]")
            
            # DETECT IF STUCK - same page for too long
            current_page = self.driver.page_source[:1000]  # First 1000 chars
            if current_page == last_page_source:
                stuck_counter += 1
                if stuck_counter >= 9:
                    console.print(f"[yellow]⚠ Stuck on same step 9 times - saving and moving on[/yellow]")
                    return False
                elif stuck_counter >= 5:
                    console.print(f"[dim]Stuck attempt {stuck_counter}/9...[/dim]")
            else:
                stuck_counter = 0
            last_page_source = current_page
            
            # IMPORTANT: Close any messaging that opened
            self._close_messaging()
            
            # Check that modal is still open
            modal = self._get_modal()
            if not modal:
                console.print("[yellow]⚠ Easy Apply modal closed unexpectedly[/yellow]")
                return False
            
            # Use Vision AI to analyze current page
            console.print("[dim]🔍 Analyzing page with Vision AI...[/dim]")
            vision_result = vision_helper.get_next_action(self.driver)
            
            action = vision_result.get("action", "")
            target_text = vision_result.get("target_text", "")
            page_type = vision_result.get("page_type", "")
            reason = vision_result.get("reason", "")
            
            console.print(f"[dim]Vision AI: {action} - {reason}[/dim]")
            
            # Check if application is done - VERIFY with Vision AI
            if action == "done" or page_type == "success":
                # Double-check with Vision AI that we actually submitted
                console.print("[yellow]Verifying submission with Vision AI...[/yellow]")
                verify_result = vision_helper.analyze_page(self.driver, "Check if this page confirms the job application was submitted successfully")
                
                if verify_result.get("page_type") == "success" or "submit" in verify_result.get("reason", "").lower() or "success" in verify_result.get("reason", "").lower():
                    console.print("[bold green]✓ Application CONFIRMED submitted![/bold green]")
                    # Close any modal
                    try:
                        dismiss_btn = self.driver.find_element(By.CSS_SELECTOR, "button[aria-label='Dismiss'], .artdeco-modal__dismiss")
                        dismiss_btn.click()
                    except:
                        pass
                    return True
                else:
                    console.print("[yellow]Not confirmed yet, continuing...[/yellow]")
            
            # Check if we should skip
            if action == "skip":
                console.print(f"[yellow]⊘ Vision AI says skip: {reason}[/yellow]")
                return False
            
            # Fill form fields based on Vision AI or defaults
            if action == "type" and target_text:
                # Vision AI found a specific field to fill
                value = vision_result.get("value", "")
                try:
                    field = self.driver.find_element(By.XPATH, f"//*[contains(@aria-label, '{target_text}')] | //label[contains(text(), '{target_text}')]/following::input[1]")
                    field.clear()
                    field.send_keys(value)
                    console.print(f"[dim]Filled: {target_text} = {value}[/dim]")
                except:
                    pass
            
            # Close messaging BEFORE filling anything
            self._close_messaging()
            
            # Make sure we're focused on modal
            modal = self._get_modal()
            if modal:
                try:
                    self.driver.execute_script("arguments[0].focus();", modal)
                except:
                    pass
            
            # Use AI to analyze form and get answers from resume
            console.print("[dim]🤖 AI reading form and your resume...[/dim]")
            form_data = vision_helper.get_form_answers(self.driver)
            
            if form_data and "fields" in form_data:
                # Fill fields using AI's answers
                self._fill_with_ai_answers(form_data.get("fields", []))
            else:
                # Fallback to basic filling
                self._fill_text_inputs()
                self._handle_dropdowns()
                self._handle_radio_buttons()
            
            self._close_messaging()
            self._upload_resume()
            self._close_messaging()
            
            # UNCHECK "Follow company" checkbox
            self._uncheck_follow_company()
            
            time.sleep(1)
            
            # IMPORTANT: Get modal again and ONLY click inside it
            modal = self._get_modal()
            if not modal:
                console.print("[yellow]⚠ Modal lost[/yellow]")
                return False
            
            # Close messaging again before clicking
            self._close_messaging()
            
            # Click the button Vision AI suggested - ONLY INSIDE MODAL
            clicked = False
            if action == "click" and target_text:
                try:
                    # Find button INSIDE modal only
                    btns = modal.find_elements(By.XPATH, f".//button[contains(., '{target_text}')] | .//span[contains(., '{target_text}')]/ancestor::button")
                    for btn in btns:
                        if btn.is_displayed() and btn.is_enabled():
                            console.print(f"[green]→ Clicking: {target_text}[/green]")
                            self.driver.execute_script("arguments[0].click();", btn)
                            clicked = True
                            time.sleep(2)
                            break
                except Exception as e:
                    console.print(f"[dim]Could not find '{target_text}': {e}[/dim]")
            
            # Fallback: try standard button selectors - INSIDE MODAL ONLY
            if not clicked:
                # Check for Submit first - INSIDE MODAL
                try:
                    submit_btns = modal.find_elements(By.XPATH, ".//button[contains(@aria-label, 'Submit')] | .//button[contains(., 'Submit')]")
                    for submit_btn in submit_btns:
                        if submit_btn.is_displayed():
                            console.print("[green]→ Submitting application...[/green]")
                            self.driver.execute_script("arguments[0].click();", submit_btn)
                            time.sleep(3)
                            clicked = True
                            break
                except:
                    pass
            
            if not clicked:
                # Try Next/Continue/Review buttons - INSIDE MODAL ONLY
                next_texts = ["Next", "Continue", "Review", "পরবর্তী"]
                for text in next_texts:
                    try:
                        btns = modal.find_elements(By.XPATH, f".//button[contains(., '{text}')] | .//button[contains(@aria-label, '{text}')]")
                        for btn in btns:
                            if btn.is_displayed() and btn.is_enabled():
                                console.print(f"[dim]→ Clicking: {text}[/dim]")
                                self.driver.execute_script("arguments[0].click();", btn)
                                clicked = True
                                time.sleep(2)
                                break
                        if clicked:
                            break
                    except:
                        continue
            
            if not clicked:
                # Last resort: click primary button in modal footer ONLY
                try:
                    primary_btns = modal.find_elements(By.CSS_SELECTOR, "footer button.artdeco-button--primary, button.artdeco-button--primary")
                    for primary_btn in primary_btns:
                        if primary_btn.is_displayed():
                            console.print(f"[dim]→ Clicking primary button: {primary_btn.text}[/dim]")
                            self.driver.execute_script("arguments[0].click();", primary_btn)
                            clicked = True
                            time.sleep(2)
                            break
                except:
                    pass
            
            # Close messaging if it opened
            self._close_messaging()
            
            if not clicked:
                console.print("[yellow]⚠ No button found this step[/yellow]")
                # Check with Vision AI if we're done
                verify_result = vision_helper.analyze_page(self.driver, "Is this a success/confirmation page showing the application was submitted?")
                if verify_result.get("page_type") == "success" or verify_result.get("action") == "done":
                    console.print("[bold green]✓ Application CONFIRMED submitted![/bold green]")
                    return True
        
        # Final verification before giving up
        console.print("[yellow]Final verification with Vision AI...[/yellow]")
        final_check = vision_helper.analyze_page(self.driver, "Did the job application get submitted successfully?")
        if "success" in final_check.get("reason", "").lower() or final_check.get("page_type") == "success":
            console.print("[bold green]✓ Application CONFIRMED submitted![/bold green]")
            return True
        
        console.print("[red]✗ Could not confirm submission[/red]")
        return False
    
    def _handle_autocomplete_fields(self):
        """Handle autocomplete/typeahead fields like Location (city)"""
        modal = self._get_modal()
        if not modal:
            return
        
        try:
            # Find all text inputs that might be autocomplete fields
            inputs = modal.find_elements(By.CSS_SELECTOR, 'input[type="text"]')
            
            for inp in inputs:
                try:
                    if not inp.is_displayed():
                        continue
                    
                    # Get field context
                    label = (inp.get_attribute("aria-label") or "").lower()
                    field_id = (inp.get_attribute("id") or "").lower()
                    name = (inp.get_attribute("name") or "").lower()
                    
                    # Check if there's an error message nearby (indicating incomplete autocomplete)
                    try:
                        parent = inp.find_element(By.XPATH, "./ancestor::div[contains(@class, 'form-component')]")
                        if "please enter a valid" in parent.text.lower():
                            # This field needs autocomplete selection
                            pass
                        else:
                            continue
                    except:
                        # Also check for location/city fields
                        field_context = f"{label} {field_id} {name}"
                        if not any(x in field_context for x in ["location", "city", "address"]):
                            continue
                    
                    current_val = inp.get_attribute("value") or ""
                    
                    # If field has partial value or is empty
                    if len(current_val) < 6:
                        console.print(f"[dim]Filling autocomplete: Location[/dim]")
                        inp.clear()
                        time.sleep(0.2)
                        
                        # Type slowly to trigger autocomplete
                        for char in "Austin, Texas":
                            inp.send_keys(char)
                            time.sleep(0.05)
                        
                        time.sleep(1)  # Wait for suggestions
                        
                        # Find and click autocomplete suggestions
                        suggestions = self.driver.find_elements(By.XPATH,
                            "//div[contains(@class, 'basic-typeahead')]//div[@role='option'] | "
                            "//div[contains(@class, 'typeahead')]//li | "
                            "//ul[contains(@role, 'listbox')]//li | "
                            "//div[@role='listbox']//div[@role='option'] | "
                            "//div[contains(@class, 'autocomplete')]//li | "
                            "//div[contains(@id, 'typeahead')]//div[contains(@class, 'result')]"
                        )
                        
                        if suggestions:
                            for sug in suggestions:
                                try:
                                    if sug.is_displayed():
                                        sug_text = sug.text.lower()
                                        if "austin" in sug_text or "texas" in sug_text:
                                            self.driver.execute_script("arguments[0].click();", sug)
                                            console.print(f"[green]✓ Selected: {sug.text[:40]}[/green]")
                                            time.sleep(0.5)
                                            break
                                except:
                                    continue
                            else:
                                # Click first visible suggestion
                                for sug in suggestions:
                                    if sug.is_displayed():
                                        self.driver.execute_script("arguments[0].click();", sug)
                                        console.print(f"[green]✓ Selected: {sug.text[:40]}[/green]")
                                        time.sleep(0.5)
                                        break
                except:
                    continue
        except Exception as e:
            console.print(f"[dim]Autocomplete error: {e}[/dim]")
    
    def _fill_text_inputs(self):
        """Fill text input fields in the form - ONLY INSIDE MODAL"""
        # Close messaging first
        self._close_messaging()
        
        modal = self._get_modal()
        if not modal:
            return
        
        # Handle autocomplete fields first (Location, etc.)
        self._handle_autocomplete_fields()
        
        # Click on modal to ensure focus is there, not on messaging
        try:
            self.driver.execute_script("arguments[0].focus();", modal)
        except:
            pass
        
        inputs = modal.find_elements(By.CSS_SELECTOR, 'input[type="text"], input[type="tel"], input[type="number"], textarea')
        
        for input_el in inputs:
            try:
                # Close messaging before each input (paranoid mode)
                self._close_messaging()
                
                # Skip if already has value
                current_value = input_el.get_attribute("value")
                if current_value and len(current_value) > 0:
                    continue
                
                # Skip if not visible
                if not input_el.is_displayed():
                    continue
                
                # IMPORTANT: Check this input is inside modal, not messaging
                try:
                    # Get parent elements to verify it's in modal
                    parent_class = self.driver.execute_script(
                        "return arguments[0].closest('.jobs-easy-apply-modal, .jobs-easy-apply-content, .artdeco-modal__content') ? true : false;",
                        input_el
                    )
                    if not parent_class:
                        console.print("[dim]Skipping input outside modal[/dim]")
                        continue
                except:
                    pass
                
                # Get label/context to determine what to fill
                label = (input_el.get_attribute("aria-label") or "").lower()
                name = (input_el.get_attribute("name") or "").lower()
                placeholder = (input_el.get_attribute("placeholder") or "").lower()
                field_id = (input_el.get_attribute("id") or "").lower()
                field_context = f"{label} {name} {placeholder} {field_id}"
                
                # Skip messaging-related fields
                if "message" in field_context or "search" in field_context or "compose" in field_context:
                    console.print("[dim]Skipping messaging field[/dim]")
                    continue
                
                # Determine answer based on field type - BE HONEST
                if "phone" in field_context or "mobile" in field_context:
                    answer = "9492958727"
                elif "email" in field_context:
                    answer = "rishirishab1@gmail.com"
                    
                # YOUR ACTUAL SKILLS - be honest about experience
                elif any(x in field_context for x in ["python", "javascript", "react", "node", "web", "ai", "machine learning", "software"]):
                    answer = "2"  # Your actual years
                elif any(x in field_context for x in ["sql", "database", "data"]):
                    answer = "1"
                    
                # Things you DON'T have experience in - say 0
                elif any(x in field_context for x in ["argus", "yardi", "real estate", "excel", "salesforce", "sap", "oracle"]):
                    answer = "0"  # Be honest - no experience
                elif any(x in field_context for x in ["finance", "accounting", "legal", "healthcare", "nursing"]):
                    answer = "0"
                    
                # Generic experience questions
                elif "year" in field_context or "experience" in field_context:
                    answer = "2"  # Your general experience
                elif "salary" in field_context or "pay" in field_context:
                    answer = "100000"
                elif "city" in field_context or "location" in field_context:
                    answer = "Austin, TX"
                elif "linkedin" in field_context or "url" in field_context:
                    continue
                else:
                    answer = "1"  # Default to 1 not 2
                
                # Click on the input first to focus it
                self.driver.execute_script("arguments[0].click();", input_el)
                time.sleep(0.1)
                
                input_el.clear()
                input_el.send_keys(answer)
                console.print(f"[dim]Filled: {label or name or 'field'} = {answer}[/dim]")
                time.sleep(0.3)
            except Exception as e:
                continue
    
    def _handle_dropdowns(self):
        """Handle ALL dropdown/select fields in LinkedIn Easy Apply"""
        modal = self._get_modal()
        if not modal:
            return
        
        from selenium.webdriver.support.ui import Select
        
        # FIRST: Handle standard <select> elements (LinkedIn uses these!)
        try:
            selects = modal.find_elements(By.CSS_SELECTOR, "select")
            console.print(f"[dim]Found {len(selects)} dropdown(s)[/dim]")
            
            for select_elem in selects:
                try:
                    if not select_elem.is_displayed():
                        continue
                    
                    # Skip if already has a value selected (not "Select an option")
                    current_value = select_elem.get_attribute("value")
                    if current_value and current_value != "":
                        continue
                    
                    # Skip language/locale dropdowns
                    select_id = (select_elem.get_attribute("id") or "").lower()
                    if any(x in select_id for x in ["language", "locale", "lang"]):
                        continue
                    
                    # Get the question text to decide answer
                    try:
                        parent_div = select_elem.find_element(By.XPATH, "./ancestor::div[@data-test-text-entity-list-form-component]")
                        question_text = parent_div.text.lower()
                    except:
                        question_text = ""
                    
                    # Use Selenium's Select for proper handling
                    select = Select(select_elem)
                    options = select.options
                    
                    if len(options) <= 1:
                        continue
                    
                    # Determine which option to select based on question
                    selected = False
                    
                    # For "located in United States" → Yes
                    if "united states" in question_text or "located" in question_text:
                        for opt in options:
                            if opt.text.strip().lower() == "yes":
                                select.select_by_visible_text(opt.text.strip())
                                console.print(f"[green]✓ Selected: Yes (US location)[/green]")
                                selected = True
                                break
                    
                    # For other Yes/No questions → default Yes
                    if not selected:
                        for opt in options:
                            opt_text = opt.text.strip().lower()
                            if opt_text == "yes":
                                select.select_by_visible_text(opt.text.strip())
                                console.print(f"[green]✓ Selected: Yes[/green]")
                                selected = True
                                break
                    
                    # If no Yes found, select first non-empty option
                    if not selected:
                        for opt in options[1:]:  # Skip first "Select an option"
                            if opt.text.strip() and opt.get_attribute("value"):
                                select.select_by_visible_text(opt.text.strip())
                                console.print(f"[green]✓ Selected: {opt.text.strip()[:30]}[/green]")
                                selected = True
                                break
                    
                    time.sleep(0.3)
                    
                except Exception as e:
                    console.print(f"[dim]Select error: {e}[/dim]")
                    continue
                    
        except Exception as e:
            console.print(f"[dim]Dropdown handling error: {e}[/dim]")
        
        # SECOND: Handle custom button dropdowns (backup)
        try:
            dropdown_buttons = modal.find_elements(By.XPATH, 
                ".//button[contains(text(), 'Select an option')]"
            )
            
            for btn in dropdown_buttons:
                try:
                    if not btn.is_displayed():
                        continue
                    
                    # Click to open
                    self.driver.execute_script("arguments[0].click();", btn)
                    time.sleep(0.5)
                    
                    # Find options
                    options = self.driver.find_elements(By.XPATH,
                        "//div[@role='option'] | //li[@role='option']"
                    )
                    
                    # Select "Yes" or first option
                    for opt in options:
                        if opt.text.strip().lower() == "yes":
                            self.driver.execute_script("arguments[0].click();", opt)
                            console.print(f"[green]✓ Selected: Yes[/green]")
                            break
                    else:
                        if options:
                            self.driver.execute_script("arguments[0].click();", options[0])
                            console.print(f"[green]✓ Selected: {options[0].text[:20]}[/green]")
                    
                    time.sleep(0.3)
                except:
                    continue
        except:
            pass
    
    def _handle_radio_buttons(self):
        """Handle radio button groups - ONLY INSIDE MODAL"""
        modal = self._get_modal()
        if not modal:
            return
        
        try:
            # Find all radio groups inside modal
            fieldsets = modal.find_elements(By.CSS_SELECTOR, 'fieldset[data-test-form-builder-radio-button-form-component]')
            for fieldset in fieldsets:
                try:
                    radios = fieldset.find_elements(By.CSS_SELECTOR, 'input[type="radio"]')
                    if radios and not any(r.is_selected() for r in radios):
                        radios[0].click()
                        time.sleep(0.3)
                except:
                    continue
            
            # Also try standalone radios inside modal
            radios = modal.find_elements(By.CSS_SELECTOR, 'input[type="radio"]:not(:checked)')
            for radio in radios[:5]:  # Limit to first 5
                try:
                    if not radio.is_selected():
                        radio.click()
                        time.sleep(0.3)
                        break
                except:
                    continue
        except:
            pass
    
    def _fill_with_ai_answers(self, fields: list):
        """Fill form fields using AI-generated answers from resume"""
        modal = self._get_modal()
        if not modal:
            return
        
        for field in fields:
            try:
                label = field.get("label", "")
                answer = field.get("answer", "")
                field_type = field.get("type", "text")
                
                if not answer:
                    continue
                
                console.print(f"[dim]  Filling: {label[:30]}... = {answer}[/dim]")
                
                # Try to find the field by label
                if field_type in ["text", "number"]:
                    # Find input by label text
                    try:
                        # Try various ways to find the input
                        inputs = modal.find_elements(By.XPATH, 
                            f".//label[contains(text(), '{label[:20]}')]/following::input[1] | "
                            f".//span[contains(text(), '{label[:20]}')]/following::input[1] | "
                            f".//input[contains(@aria-label, '{label[:20]}')]"
                        )
                        for inp in inputs:
                            if inp.is_displayed() and not inp.get_attribute("value"):
                                inp.clear()
                                inp.send_keys(str(answer))
                                time.sleep(0.2)
                                break
                    except:
                        pass
                
                elif field_type == "radio":
                    # Find and click radio button
                    try:
                        if answer.lower() in ["yes", "true", "1"]:
                            radios = modal.find_elements(By.XPATH, 
                                f".//label[contains(text(), 'Yes')]/input[@type='radio'] | "
                                f".//input[@type='radio'][@value='Yes']"
                            )
                        else:
                            radios = modal.find_elements(By.XPATH,
                                f".//label[contains(text(), 'No')]/input[@type='radio'] | "
                                f".//input[@type='radio'][@value='No']"
                            )
                        for radio in radios:
                            if radio.is_displayed():
                                self.driver.execute_script("arguments[0].click();", radio)
                                time.sleep(0.2)
                                break
                    except:
                        pass
                
                elif field_type == "select":
                    # Handle LinkedIn custom dropdowns
                    try:
                        # Find dropdown by label
                        dropdowns = modal.find_elements(By.XPATH,
                            f".//label[contains(text(), '{label[:15]}')]/following::button[contains(text(), 'Select')] | "
                            f".//span[contains(text(), '{label[:15]}')]/following::button[contains(text(), 'Select')] | "
                            ".//button[contains(text(), 'Select an option')]"
                        )
                        
                        for dropdown in dropdowns:
                            if dropdown.is_displayed():
                                # Click to open
                                self.driver.execute_script("arguments[0].click();", dropdown)
                                time.sleep(0.5)
                                
                                # Find matching option
                                options = self.driver.find_elements(By.XPATH,
                                    f"//div[@role='option'][contains(., '{answer}')] | "
                                    f"//li[contains(., '{answer}')] | "
                                    f"//div[@role='listbox']//div[contains(., '{answer}')]"
                                )
                                
                                if options:
                                    self.driver.execute_script("arguments[0].click();", options[0])
                                    console.print(f"[dim]  Dropdown: {answer}[/dim]")
                                else:
                                    # Click first option if no match
                                    first_opts = self.driver.find_elements(By.XPATH,
                                        "//div[@role='option'] | //div[@role='listbox']//li"
                                    )
                                    if first_opts:
                                        self.driver.execute_script("arguments[0].click();", first_opts[0])
                                
                                time.sleep(0.3)
                                break
                    except:
                        pass
                    
                    # Also try standard select
                    try:
                        selects = modal.find_elements(By.CSS_SELECTOR, "select")
                        for select in selects:
                            options = select.find_elements(By.XPATH, f".//option[contains(text(), '{answer}')]")
                            if options:
                                options[0].click()
                                break
                    except:
                        pass
                        
            except Exception as e:
                console.print(f"[dim]  Could not fill: {label[:20]}[/dim]")
                continue
        
        # Also run basic filling for any missed fields
        self._fill_text_inputs()
        self._handle_radio_buttons()
    
    def _uncheck_follow_company(self):
        """UNCHECK the 'Follow [Company] to stay up to date' checkbox"""
        modal = self._get_modal()
        if not modal:
            return
        
        try:
            # LinkedIn format: "Follow [Company] to stay up to date with their page."
            # Find the checkbox/label containing this text
            
            # Method 1: Find by text "to stay up to date"
            follow_elements = modal.find_elements(By.XPATH,
                ".//*[contains(text(), 'to stay up to date')] | "
                ".//*[contains(text(), 'Follow') and contains(text(), 'page')]"
            )
            
            for elem in follow_elements:
                try:
                    # Find the checkbox input near this element
                    parent = elem.find_element(By.XPATH, "./ancestor::label | ./ancestor::div[.//input[@type='checkbox']]")
                    checkbox = parent.find_element(By.XPATH, ".//input[@type='checkbox']")
                    
                    if checkbox.is_selected():
                        self.driver.execute_script("arguments[0].click();", checkbox)
                        console.print("[green]✓ Unchecked 'Follow company'[/green]")
                        time.sleep(0.3)
                        return
                except:
                    continue
            
            # Method 2: Find all checkboxes and check their labels
            all_checkboxes = modal.find_elements(By.CSS_SELECTOR, "input[type='checkbox']")
            for checkbox in all_checkboxes:
                try:
                    # Get parent/label text
                    parent = checkbox.find_element(By.XPATH, "./ancestor::label | ./following-sibling::*")
                    parent_text = parent.text.lower()
                    
                    if "follow" in parent_text and ("stay up to date" in parent_text or "page" in parent_text):
                        if checkbox.is_selected():
                            self.driver.execute_script("arguments[0].click();", checkbox)
                            console.print("[green]✓ Unchecked 'Follow company'[/green]")
                            time.sleep(0.3)
                            return
                except:
                    continue
            
            # Method 3: Click the label directly if it contains the text
            labels = modal.find_elements(By.XPATH, 
                ".//label[contains(., 'Follow') and contains(., 'stay up to date')]"
            )
            for label in labels:
                try:
                    checkbox = label.find_element(By.CSS_SELECTOR, "input[type='checkbox']")
                    if checkbox.is_selected():
                        label.click()
                        console.print("[green]✓ Unchecked 'Follow company'[/green]")
                        return
                except:
                    try:
                        # Just click the label
                        label.click()
                        console.print("[green]✓ Unchecked 'Follow company'[/green]")
                        return
                    except:
                        continue
                    
        except Exception as e:
            pass
    
    def _upload_resume(self):
        """Upload resume if requested - ONLY INSIDE MODAL"""
        modal = self._get_modal()
        if not modal:
            return
        
        try:
            file_input = modal.find_element(By.CSS_SELECTOR, 'input[type="file"]')
            resume_path = settings.RESUMES_DIR / "resume.pdf"
            if resume_path.exists() and file_input.is_displayed():
                file_input.send_keys(str(resume_path))
                console.print("[green]✓ Resume uploaded[/green]")
                time.sleep(1)
        except:
            pass
    
    def run(self, max_applications: int = None):
        """Main loop - KEEP GOING until target reached"""
        max_applications = max_applications or db.get_remaining_today("linkedin")
        
        if max_applications <= 0:
            console.print("[yellow]⊘ Daily limit reached for LinkedIn[/yellow]")
            return
        
        console.print(f"[bold blue]━━━ LinkedIn Bot ━━━[/bold blue]")
        console.print(f"[blue]🎯 Target: {max_applications} applications - WILL NOT STOP UNTIL REACHED[/blue]")
        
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
                
                console.print(f"\n[bold blue]━━━ Job Title {title_idx + 1}/{len(settings.JOB_TITLES)}: {job_title} ━━━[/bold blue]")
                
                jobs_found_for_title = 0
                skipped_for_title = 0
                
                # Search multiple pages for this title (5 pages then move on)
                for page in range(5):
                    if applied_count >= max_applications:
                        break
                    
                    console.print(f"\n[dim]Searching: {job_title} (page {page + 1}/5)[/dim]")
                    
                    try:
                        jobs = self.search_jobs(job_title, page=page)
                    except Exception as e:
                        console.print(f"[red]Search error: {e}[/red]")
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
                            error_msg = str(e).lower()
                            
                            # RATE LIMIT - Stop immediately
                            if "rate_limit_reached" in error_msg:
                                console.print("\n[bold yellow]⚠ LinkedIn daily limit reached![/bold yellow]")
                                console.print("[yellow]Stopping LinkedIn bot. Try again tomorrow.[/yellow]")
                                applied_count = max_applications  # Force exit
                                break
                            
                            # Browser crashed
                            if "invalid session" in error_msg:
                                console.print(f"[red]Browser crashed! Restarting...[/red]")
                                try:
                                    self.start()
                                except:
                                    pass
                            skipped_for_title += 1
                            continue
                        
                        if success:
                            applied_count += 1
                            skipped_for_title = 0
                            console.print(f"[bold green]✓ APPLIED {applied_count}/{max_applications}[/bold green]")
                        else:
                            skipped_for_title += 1
                        
                        # If too many skips, move to next title
                        if skipped_for_title >= 15:
                            console.print(f"[yellow]15 skips for '{job_title}', trying next title[/yellow]")
                            break
                        
                        time.sleep(2)
                    
                    if skipped_for_title >= 15:
                        break
                
                console.print(f"[dim]'{job_title}': {jobs_found_for_title} jobs found, moving to next title[/dim]")
            
            # After going through all titles
            if applied_count < max_applications:
                console.print(f"\n[yellow]Completed round {round_number}: {applied_count}/{max_applications}[/yellow]")
                console.print(f"[yellow]Total jobs seen: {total_jobs_seen}[/yellow]")
                
                if total_jobs_seen > 500:
                    console.print(f"[yellow]Seen 500+ jobs, may have exhausted listings[/yellow]")
                    break
                
                console.print(f"[cyan]Starting another round...[/cyan]")
                time.sleep(5)
        
        console.print(f"\n[bold green]━━━ LinkedIn Complete ━━━[/bold green]")
        console.print(f"[bold green]✓ Applied: {applied_count}/{max_applications}[/bold green]")
        console.print(f"[dim]Total jobs processed: {total_jobs_seen}[/dim]")
        browser_manager.close()


# Export instance
linkedin_bot = LinkedInBot()
