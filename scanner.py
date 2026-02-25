import asyncio
from playwright.async_api import async_playwright
import time
import re
from urllib.parse import urlparse, parse_qs

async def scan_website(url, region="US", action="accept_all"):
    """
    Scans a website using Playwright, detects OneTrust banner,
    interactions with it, and captures cookies/pixels.
    """
    async with async_playwright() as p:
        # Launch browser (headless for faster execution, or headed for debugging)
        browser = await p.chromium.launch(headless=True)
        
        # Create context with specific locale/timezone if region simulation is needed
        # For meaningful region simulation, a proxy is usually required.
        # Here we mock it by setting locale/timezone.
        context_options = {}
        if region == "EU":
            context_options = {"locale": "en-GB", "timezone_id": "Europe/London"}
        elif region == "US":
            context_options = {"locale": "en-US", "timezone_id": "America/New_York"}
            
        context = await browser.new_context(**context_options)
        page = await context.new_page()

        results = {
            "url": url,
            "region": region,
            "onetrust_detected": False,
            "gtm_id": None,
            "ga4_id": None,
            "cookie_compliance": None,
            "action_taken": None,
            "cookies": [],
            "pixels": [],
            "screenshot": None,
            "second_visit": {
                "banner_reappeared": False,
                "cookies_retained": []
            }
        }

        # Track network responses (pixels/scripts)
        # We capture response instead of request to get status code
        # Helper to extract Pixel ID
        def extract_pixel_id(url):
            # Common patterns
            patterns = [
                r'[?&]id=([^&]+)',      # Generic id= (FB, Google, etc.)
                r'[?&]pid=([^&]+)',     # LinkedIn pid=
                r'[?&]tid=([^&]+)',     # Google tid=
                r'[?&]partner_id=([^&]+)', # Generic
                r'facebook\.com\/tr\/?\?id=([0-9]+)', # Specific FB
                r'google-analytics\.com\/.*[?&]tid=(UA-[0-9]+-[0-9]+|G-[A-Z0-9]+)', # GA Classic/4
                r'googletagmanager\.com\/gtm\.js\?id=(GTM-[A-Z0-9]+)', # GTM
                r'linkedin\.com\/.*[?&]pid=([0-9]+)', # LinkedIn
            ]
            
            for pattern in patterns:
                match = re.search(pattern, url)
                if match:
                    return match.group(1)
            return None

        # Track network responses (pixels/scripts)
        # We capture response instead of request to get status code
        async def handle_response(response):
            try:
                # Filter for relevant types if needed (image, script, xhr, fetch)
                # For now capturing everything to be safe
                
                # Parse URL parameters
                parsed_url = urlparse(response.url)
                query_params = parse_qs(parsed_url.query)
                
                # Flatten single-item lists from parse_qs
                formatted_params = {k: v[0] if len(v) == 1 else v for k, v in query_params.items()}
                
                # Capture POST data if available (e.g. GA4 batch requests)
                post_data = None
                if response.request.method == "POST":
                    try:
                        post_data = response.request.post_data
                    except:
                        pass
                
                results["pixels"].append({
                    "url": response.url,
                    "status": response.status,
                    "type": response.request.resource_type,
                    "id": extract_pixel_id(response.url), # Add extracted ID
                    "params": formatted_params,
                    "post_data": post_data
                })
            except:
                pass

        page.on("response", handle_response)

        try:
            print(f"Navigating to {url}...")
            # Use domcontentloaded for faster initial load, then wait for network idle with timeout
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            
            try:
                await page.wait_for_load_state("networkidle", timeout=10000)
            except:
                print("Network idle timeout, proceeding anyway...")
            
            # Take initial screenshot
            results["initial_screenshot"] = "screenshot_placeholder.png" # Placeholder

            # Detect GTM Container ID (Source Check)
            content = await page.content()
            gtm_match = re.search(r"GTM-[A-Z0-9]+", content)
            if gtm_match:
                results["gtm_id"] = gtm_match.group(0)
                print(f"GTM Detected: {results['gtm_id']}")
            else:
                results["gtm_id"] = None
                print("GTM Not Detected")

            # Detect GA4 Measurement ID (Source Check)
            # Pattern 1: Standard G- code (case insensitive)
            ga4_matches = re.findall(r"G-[A-Za-z0-9]{6,}", content)
            
            # Pattern 2: Specific gtag config context
            gtag_matches = re.findall(r"gtag\s*\(\s*'config'\s*,\s*'(G-[A-Za-z0-9]+)'", content)
            
            final_ga4 = None
            if gtag_matches:
                final_ga4 = gtag_matches[0] # High confidence
            elif ga4_matches:
                # Filter out potential false positives (too long or short?)
                # Usually GA4 IDs are around 10-12 chars.
                final_ga4 = ga4_matches[0] 
            
            if final_ga4:
                results["ga4_id"] = final_ga4
                print(f"GA4 Detected: {results['ga4_id']}")
            else:
                results["ga4_id"] = None
                print("GA4 Not Detected")

            # Detect OneTrust Banner Visibility
            # Common selectors for OneTrust
            onetrust_selectors = [
                "#onetrust-banner-sdk",
                ".onetrust-pc-dark-filter",
                "#onetrust-accept-btn-handler",
                "#onetrust-reject-all-handler",
                "button[id='onetrust-accept-btn-handler']",
                "button[id='onetrust-reject-all-handler']"
            ]
            
            banner = None
            # Quick check for visibility
            for selector in onetrust_selectors:
                try:
                    if await page.is_visible(selector, timeout=5000):
                        banner = selector
                        results["onetrust_detected"] = True
                        break
                except:
                    continue
            
            if results["onetrust_detected"]:
                print(f"OneTrust banner detected. Performing action: {action}")
                
                if action == "accept_all":
                    accept_btn = page.locator("#onetrust-accept-btn-handler")
                    if await accept_btn.is_visible():
                        await accept_btn.click()
                        results["action_taken"] = "Accept All"
                        
                        # Wait for potential reload or network activity
                        print("Waiting for network to settle after Accept All...")
                        try:
                            await page.wait_for_load_state("networkidle", timeout=10000)
                        except:
                            print("Network idle timeout (proceeding...)")
                            
                        # Scroll to trigger lazy-loaded scripts
                        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        await page.wait_for_timeout(2000)
                    else:
                        results["action_taken"] = "Accept Button Not Found"
                
                elif action == "reject_all":
                    reject_btn = page.locator("#onetrust-reject-all-handler")
                    if await reject_btn.is_visible():
                        await reject_btn.click()
                        results["action_taken"] = "Reject All"
                    else:
                        results["action_taken"] = "Reject Button Not Found"
                
                elif action in ["targeting_only", "performance_only", "functional_only"]:
                    # Open Preference Center
                    pc_btn = page.locator("#onetrust-pc-btn-handler")
                    if await pc_btn.is_visible():
                        await pc_btn.click()
                        print("Opened Preference Center")
                        # Wait for cookies to set
                        print("Waiting for cookies to set...")
                        await page.wait_for_timeout(10000) # Wait for animation
                        
                        # Define category mappings (OneTrust standard codes)
                        # C0002: Performance, C0003: Functional, C0004: Targeting
                        category_map = {
                            "performance_only": "C0002",
                            "functional_only": "C0003",
                            "targeting_only": "C0004"
                        }
                        
                        target_category = category_map.get(action)
                        
                        # Selector strategies
                        strategies = [
                            f"input[type='checkbox'][value='{target_category}']", # Direct value match
                            f"label[for='{target_category}']", # Label for ID match
                            f"#{target_category}", # ID match
                            f"input[id*='{target_category}']", # Partial ID match
                            f"li:has-text('{target_category}') .ot-switch", # List item
                            f"div:has-text('{target_category}') input[type='checkbox']" # Div text
                        ]
                        
                        category_names = {
                            "C0002": ["Performance", "Analytics"],
                            "C0003": ["Functional", "Functionality"],
                            "C0004": ["Targeting", "Advertising", "Marketing"]
                        }
                        
                        found = False
                        
                        # Strategy 1: Link Code
                        for selector in strategies:
                            try:
                                el = page.locator(selector).first
                                if await el.count() > 0:
                                    print(f"Found category using selector: {selector}")
                                    if await el.evaluate("el => el.tagName === 'INPUT'"):
                                        if not await el.is_checked():
                                            await el.evaluate("el => el.click()")
                                            results["action_taken"] = f"Enabled {action} (Code)"
                                            found = True
                                            break
                                        else:
                                            results["action_taken"] = f"{action} already enabled"
                                            found = True
                                            break
                                    else:
                                         await el.click()
                                         results["action_taken"] = f"Clicked {action} (Code)"
                                         found = True
                                         break
                            except:
                                continue
                        
                        # Strategy 2: Link Name
                        if not found:
                            for name in category_names.get(target_category, []):
                                try:
                                    header = page.locator(f"h3:has-text('{name}'), h4:has-text('{name}'), span:has-text('{name}')").first
                                    if await header.count() > 0:
                                        print(f"Found category by Name: {name}")
                                        container = header.locator("xpath=./ancestor::div[contains(@class, 'ot-cat-grp') or contains(@class, 'ot-sdk-row')]").first
                                        if await container.count() > 0:
                                            toggle = container.locator("input[type='checkbox'], .ot-switch").first
                                            if await toggle.count() > 0:
                                                if await toggle.evaluate("el => el.tagName === 'INPUT'"):
                                                     if not await toggle.is_checked():
                                                         await toggle.click()
                                                         results["action_taken"] = f"Enabled {name} (Text)"
                                                else:
                                                     await toggle.click()
                                                     results["action_taken"] = f"Toggled {name} (Text)"
                                                found = True
                                                break
                                except Exception as e:
                                    print(f"Error checking name {name}: {e}")
                                    continue
                        
                        if not found:
                             results["action_taken"] = f"Category {target_category} (or names) not found"

                        try:        
                            # Click "Confirm My Choices"
                            save_btn = page.locator(".save-preference-btn-handler, #onetrust-pc-sdk .save-preference-btn-handler") 
                            if await save_btn.count() > 0:
                                if await save_btn.is_visible():
                                    await save_btn.click()
                            else:
                                print("Save button not found, trying generic selector")
                                await page.locator("button:has-text('Confirm')").click()
                                    
                        except Exception as e:
                            print(f"Error clicking save: {e}")

                    else:
                        results["action_taken"] = "Preference Center Button Not Found"

                await page.wait_for_timeout(5000) # Wait for cookies to set
            else:
                print("OneTrust banner NOT detected.")
                # results["action_taken"] = "None" 

            # Capture Cookies First Visit
            results["cookies"] = await context.cookies()

            # --- Second Visit Logic ---
            print(" performing second visit check...")
            await page.reload(wait_until="domcontentloaded")
            try:
                await page.wait_for_load_state("networkidle", timeout=10000)
            except:
                pass
            
            # Check if banner reappears
            banner_reappeared = False
            for selector in onetrust_selectors:
                try:
                    if await page.is_visible(selector, timeout=2000):
                        banner_reappeared = True
                        break
                except:
                    continue
            
            results["second_visit"]["banner_reappeared"] = banner_reappeared
            results["second_visit"]["banner_reappeared"] = banner_reappeared
            results["second_visit"]["cookies_retained"] = await context.cookies()
            
            # --- Cookie Compliance Check ---
            # Compare 1st vs 2nd visit
            cookies_v1 = results["cookies"]
            cookies_v2 = results["second_visit"]["cookies_retained"]
            
            # Create sets of (name, domain) tuples for comparison
            # Using domain + name to be specific
            v1_keys = {(c['name'], c['domain']) for c in cookies_v1}
            v2_keys = {(c['name'], c['domain']) for c in cookies_v2}
            
            # Identify new cookies in V2 that were NOT in V1
            new_cookies_keys = v2_keys - v1_keys
            
            new_cookies_details = []
            for c in cookies_v2:
                if (c['name'], c['domain']) in new_cookies_keys:
                    new_cookies_details.append(c)
            
            compliance_status = "PASS"
            if len(new_cookies_details) > 0:
                compliance_status = "FAIL"
                
            results["cookie_compliance"] = {
                "status": compliance_status,
                "new_cookies": new_cookies_details
            }
            print(f"Cookie Compliance: {compliance_status}")
            if compliance_status == "FAIL":
                 print(f"New Cookies Found: {[c['name'] for c in new_cookies_details]}")

        except Exception as e:
            print(f"Error scanning {url}: {e}")
            results["error"] = str(e)
        finally:
            await browser.close()
            
    return results

if __name__ == "__main__":
    # Test run
    # asyncio.run(scan_website("https://www.cookiesandyou.com/"))
    pass
