import re
from playwright.sync_api import sync_playwright, Page, expect

class BrowserAgent:
    """
    The BrowserAgent is responsible for all interactions with the web browser.
    It can navigate, capture UI states, and execute actions like clicking and typing.
    """
    def __init__(self, headless=False):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=headless)
        self.page = self.browser.new_page()
        print("🤖 BrowserAgent initialized.")

        # Names that are dangerous or likely to produce undesired effects
        # (deleting content, logging out, navigating away). Clicks on
        # elements containing these substrings will be skipped by the
        # exploration "click_links" strategy.
        self._click_blacklist_substrings = {
            'delete', 'remove', 'trash', 'log out', 'logout', 'sign out',
            'cancel', 'close', 'invite', 'share', 'add cover', 'add icon'
        }

    def navigate(self, url: str):
        """Navigates to a specific URL."""
        print(f"➡️ Navigating to {url}...")
        # Increase timeouts to accommodate slower pages and avoid premature failures.
        # `goto` timeout controls navigation; `wait_for_load_state` waits for network idle.
        self.page.goto(url, wait_until="domcontentloaded", timeout=120000)
        try:
            self.page.wait_for_load_state('networkidle', timeout=120000)
        except Exception:
            # Some pages never reach a true 'networkidle' state (third-party resources).
            # We'll log and continue; callers should handle partial content accordingly.
            print("⚠️ Warning: wait_for_load_state('networkidle') timed out — continuing anyway.")

    def capture_screenshot(self, path: str):
        """Captures a screenshot of the current page."""
        print(f"📸 Capturing screenshot to {path}...")
        try:
            # If the page was closed unexpectedly, try to recover by opening a new page.
            if getattr(self.page, 'is_closed', None) and self.page.is_closed():
                print("⚠️ Current page is closed — opening a new page to continue.")
                try:
                    self.page = self.browser.new_page()
                except Exception as e:
                    print(f"❌ Failed to open a new page: {e}")
                    return False

            self.page.screenshot(path=path)
            return True
        except Exception as e:
            print(f"❌ Failed to capture screenshot: {e}")
            return False

    def get_simplified_dom(self) -> str:
        """
        This is the "Eyes" of the agent. It captures a simplified, text-based
        representation of the interactive elements on the page.
        """
        try:
            # Using JavaScript to extract interactive elements directly in the browser
            interactive_elements_js = """
            () => {
                const elements = Array.from(document.querySelectorAll(
                    'a, button, input:not([type="hidden"]), textarea, select, [role="button"], [role="link"], [role="menuitem"]'
                ));
                const uniqueElements = [];
                const seenElements = new Set();

                for (const el of elements) {
                    if (!el.offsetParent || el.offsetWidth === 0 || el.offsetHeight === 0) continue; // Skip invisible elements
                    
                    let accessibleName = (el.getAttribute('aria-label') || el.textContent || el.getAttribute('placeholder') || el.title || el.alt || '').trim();
                    accessibleName = accessibleName.replace(/\s+/g, ' ').substring(0, 100);
                    
                    if (accessibleName && !seenElements.has(accessibleName)) {
                        let role = el.tagName.toLowerCase();
                        if (el.hasAttribute('role')) role = el.getAttribute('role');
                        
                        uniqueElements.push({ role: role, name: accessibleName });
                        seenElements.add(accessibleName);
                    }
                }
                return uniqueElements;
            }
            """
            # Guard against closed page
            if getattr(self.page, 'is_closed', None) and self.page.is_closed():
                print("⚠️ Cannot get DOM: page is closed.")
                return ""

            elements = self.page.evaluate(interactive_elements_js)
            # Format the output for the LLM
            return "\n".join([f"<{elem['role']} name='{elem['name']}'>" for elem in elements])
        except Exception as e:
            print(f"❌ Error getting simplified DOM: {e}")
            return "Error: Could not retrieve interactive elements."

    def execute_action(self, action: dict):
        """
        Executes a given action (click or type) on the page.
        This is the "Hands" of the agent.
        """
        action_type = action.get("action")
        target = action.get("target")
        text = action.get("text")
        
        print(f"⚡ Executing action: {action_type} on '{target}'")
        
        try:
            if action_type == "click":
                # Use a robust selector strategy
                self.page.get_by_text(target, exact=True).first.click(timeout=10000)
            elif action_type == "type":
                # Use a robust selector strategy
                self.page.get_by_label(target, exact=True).first.fill(text, timeout=10000)
            else:
                print(f"⚠️ Unknown action type: {action_type}")
        except Exception as e:
            print(f"❌ Failed to execute action '{action_type}' on '{target}'. Error: {e}")
            # Fallback for dynamic elements that might not have perfect labels
            if action_type == "click":
                 self.page.locator(f"text='{target}'").first.click(timeout=5000)
            elif action_type == "type":
                 self.page.locator(f'[placeholder="{target}"]').first.fill(text, timeout=5000)


    def close(self):
        """Closes the browser and cleans up."""
        print("🤖 BrowserAgent shutting down.")
        self.browser.close()
        self.playwright.stop()

    def wait_for_login(self, selector: str = None, timeout: int = 300000) -> bool:
        """
        Waits for the user to be logged in.

        If `selector` is provided, waits for that selector to appear in the page
        (useful for headless runs where you can detect a logged-in UI element).

        If no selector is provided, prompts the user to log in manually in the
        opened browser window and press Enter in the console to continue.

        Returns True if login was detected or user confirmed, False if the
        selector wait timed out.
        """
        if selector:
            try:
                print(f"⏳ Waiting up to {timeout}ms for login selector: {selector}")
                self.page.wait_for_selector(selector, timeout=timeout)
                print("✅ Login detected via selector.")
                return True
            except Exception as e:
                print(f"⚠️ Login selector wait timed out or failed: {e}")
                return False
        else:
            # Interactive flow: prompt the developer to log in.
            try:
                print("Please log in using the opened browser. When finished, come back here and press Enter to continue...")
                input("Press Enter after logging in: ")
                return True
            except Exception:
                # If input() is not possible in this environment, fall back to False
                print("⚠️ Could not wait for interactive input. If running headless, provide a login_check_selector in the task config.")
                return False

    def get_viewport_height(self) -> int:
        """Return the current viewport innerHeight in pixels (fallback 800)."""
        try:
            return int(self.page.evaluate("() => window.innerHeight"))
        except Exception:
            return 800

    def scroll_by(self, dy: int = 800) -> bool:
        """Scroll the page vertically by `dy` pixels. Returns True on success."""
        try:
            self.page.evaluate(f"() => window.scrollBy(0, {dy})")
            return True
        except Exception as e:
            print(f"⚠️ Failed to scroll page: {e}")
            return False

    def auto_scroll_step(self, step_size: int = None) -> bool:
        """Scroll by viewport height (or provided step_size) to explore the page."""
        if step_size is None:
            step_size = self.get_viewport_height()
        return self.scroll_by(step_size)

    def get_interactive_elements(self):
        """
        Returns the list of interactive elements detected on the page as
        [{'role': role, 'name': accessibleName}, ...]. Returns an empty list
        on error or if the page is closed.
        """
        try:
            if getattr(self.page, 'is_closed', None) and self.page.is_closed():
                return []

            # Skip elements that are inside overlay/modal containers to avoid
            # interacting with transient UI (drop-downs, modals) that intercept
            # pointer events. Also normalize accessible names.
            interactive_elements_js = (
                "() => {"
                "const selector = 'a, button, input:not([type=\"hidden\"]), textarea, select, [role=\"button\"], [role=\"link\"], [role=\"menuitem\"]';"
                "const elements = Array.from(document.querySelectorAll(selector));"
                "const uniqueElements = []; const seenElements = new Set();"
                "for (const el of elements) {"
                "  if (!el.offsetParent || el.offsetWidth === 0 || el.offsetHeight === 0) continue;"
                "  // Skip elements that are inside common overlay containers"
                "  if (el.closest('.notion-overlay-container, .notion-default-overlay-container, .notion-modal-underlay, .notion-overlay-container')) continue;"
                "  let accessibleName = (el.getAttribute('aria-label') || el.textContent || el.getAttribute('placeholder') || el.title || el.alt || '').trim();"
                "  accessibleName = accessibleName.replace(/\s+/g, ' ').substring(0, 100);"
                "  if (accessibleName && !seenElements.has(accessibleName)) {"
                "    let role = el.tagName.toLowerCase(); if (el.hasAttribute('role')) role = el.getAttribute('role');"
                "    uniqueElements.push({ role: role, name: accessibleName }); seenElements.add(accessibleName);"
                "  }"
                "}"
                "return uniqueElements;}"
            )

            elements = self.page.evaluate(interactive_elements_js)
            return elements
        except Exception as e:
            print(f"⚠️ Error getting interactive elements: {e}")
            return []

    def click_first_unseen(self, seen_names: set) -> str:
        """
        Clicks the first visible interactive element whose accessible name
        is not in `seen_names`. Returns the name clicked, or None if nothing
        was clicked.
        """
        elements = self.get_interactive_elements()
        for elem in elements:
            name = elem.get('name')
            if not name or name in seen_names:
                continue

            # Skip obviously dangerous or undesired actions by substring blacklist
            low = name.lower()
            if any(b in low for b in self._click_blacklist_substrings):
                print(f"⛔ Skipping blacklisted clickable: '{name}'")
                seen_names.add(name)
                continue

            print(f"🔎 Trying to click element: '{name}'")
            try:
                # Try robust text-based selector first
                self.page.get_by_text(name, exact=True).first.click(timeout=10000)
                return name
            except Exception:
                try:
                    # Fallback locator strategy
                    self.page.locator(f"text='{name}'").first.click(timeout=5000)
                    return name
                except Exception as e:
                    print(f"⚠️ Click failed for '{name}': {e}")
                    # Try next candidate
                    continue

        return None