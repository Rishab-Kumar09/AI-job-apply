"""
Browser setup - Chrome with dedicated bot profile
"""
import time
import random
from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from config import settings
from rich.console import Console

console = Console()


class BrowserManager:
    """Uses your REAL Chrome browser with existing logins"""
    
    def __init__(self):
        self.driver = None
    
    
    def start(self, platform: str = "linkedin"):
        """Start Chrome with a dedicated bot profile"""
        
        console.print("[cyan]🌐 Starting Chrome...[/cyan]")
        
        # Use a separate profile for the bot (avoids conflicts)
        bot_profile_dir = settings.DATA_DIR / "chrome_bot_profile"
        bot_profile_dir.mkdir(parents=True, exist_ok=True)
        
        # Chrome options
        chrome_options = ChromeOptions()
        chrome_options.add_argument(f"--user-data-dir={bot_profile_dir}")
        
        # Make it look less like automation
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option("useAutomationExtension", False)
        chrome_options.add_argument("--start-maximized")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--remote-debugging-port=9222")
        
        console.print(f"[dim]Using bot profile: {bot_profile_dir}[/dim]")
        
        # Launch Chrome
        self.driver = webdriver.Chrome(options=chrome_options)
        
        # Remove webdriver flag
        self.driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        
        console.print("[green]✓ Chrome started![/green]")
        
        return self.driver
    
    def save_cookies(self, platform: str):
        """Cookies auto-save to your Chrome profile"""
        console.print(f"[green]✓ Session saved for {platform}[/green]")
    
    def random_delay(self, min_sec: float = None, max_sec: float = None):
        """Human-like random delay"""
        min_sec = min_sec or settings.MIN_DELAY
        max_sec = max_sec or settings.MAX_DELAY
        delay = random.uniform(min_sec, max_sec)
        time.sleep(delay)
    
    def human_type(self, element, text: str):
        """Type like a human"""
        for char in text:
            element.send_keys(char)
            time.sleep(random.uniform(0.05, 0.15))
    
    def scroll_page(self):
        """Random scroll"""
        scroll_amount = random.randint(200, 600)
        self.driver.execute_script(f"window.scrollBy(0, {scroll_amount})")
        time.sleep(random.uniform(0.5, 1.5))
    
    def wait_for_element(self, by: By, value: str, timeout: int = 10):
        """Wait for element"""
        try:
            element = WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((by, value))
            )
            return element
        except TimeoutException:
            return None
    
    def click_element(self, by: By, value: str, timeout: int = 10):
        """Wait and click"""
        try:
            element = WebDriverWait(self.driver, timeout).until(
                EC.element_to_be_clickable((by, value))
            )
            element.click()
            return True
        except TimeoutException:
            return False
    
    def dismiss_popups(self):
        """Dismiss common popups that block interaction"""
        popup_selectors = [
            # Cookie consent
            "button#onetrust-accept-btn-handler",
            "button[data-testid='cookie-banner-accept']",
            "button.cookie-consent-accept",
            "//button[contains(text(), 'Accept')]",
            "//button[contains(text(), 'Accept all')]",
            "//button[contains(text(), 'Accept cookies')]",
            "//button[contains(text(), 'I agree')]",
            "//button[contains(text(), 'Got it')]",
            "//button[contains(text(), 'OK')]",
            
            # Close/dismiss buttons
            "button[aria-label='Dismiss']",
            "button[aria-label='Close']",
            "button.modal-dismiss",
            ".artdeco-modal__dismiss",
            "[data-testid='modal-close-button']",
            "//button[contains(@aria-label, 'Close')]",
            "//button[contains(@aria-label, 'Dismiss')]",
            
            # Indeed specific
            "#mosaic-desktopserpjapopup button.icl-CloseButton",
            ".icl-Modal-close",
            "button[aria-label='Close']",
            "#popover-x",
            ".popover-x-button-close",
            
            # LinkedIn specific - messaging popups
            ".msg-overlay-bubble-header__control--close",
            "button.msg-overlay-bubble-header__control",
            ".msg-overlay-list-bubble__close-btn",
            "button[data-control-name='overlay.close_conversation_window']",
            ".artdeco-modal__dismiss",
            "//button[@aria-label='Dismiss']",
            "//button[@aria-label='Close your conversation']",
            ".msg-form__footer-action--btn-close",
            
            # LinkedIn new message popup - close it
            ".msg-overlay-conversation-bubble__close-btn",
            "button.msg-overlay-bubble-header__control[type='icon-button']",
            
            # Sign in later / skip
            "//button[contains(text(), 'Not now')]",
            "//button[contains(text(), 'Skip')]",
            "//button[contains(text(), 'Later')]",
            "//button[contains(text(), 'No thanks')]",
            "//a[contains(text(), 'Skip')]",
        ]
        
        dismissed = 0
        for selector in popup_selectors:
            try:
                if selector.startswith("//"):
                    elements = self.driver.find_elements(By.XPATH, selector)
                else:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                
                for el in elements:
                    if el.is_displayed():
                        try:
                            el.click()
                            dismissed += 1
                            time.sleep(0.5)
                        except:
                            pass
            except:
                continue
        
        if dismissed > 0:
            console.print(f"[dim]Dismissed {dismissed} popup(s)[/dim]")
        
        return dismissed
    
    def close(self):
        """Close browser"""
        if self.driver:
            self.driver.quit()
        console.print("[dim]Browser closed[/dim]")


# Singleton
browser_manager = BrowserManager()
