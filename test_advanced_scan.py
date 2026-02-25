import requests
import json
import time

url = "http://127.0.0.1:5000/scan"
headers = {"Content-Type": "application/json"}

def test_scenario(target_url, action):
    print(f"\nTesting Action: {action} on {target_url}")
    payload = {
        "url": target_url,
        "action": action,
        "region": "US"
    }
    
    try:
        start_time = time.time()
        response = requests.post(url, json=payload, headers=headers)
        duration = time.time() - start_time
        
        if response.status_code == 200:
            data = response.json()
            print(f"Success ({duration:.2f}s)")
        else:
            print(f"Failed with status code: {response.status_code}")
            print(f"Response Text: {response.text}")
            return
            
        if response.status_code == 200: # Re-check to keep indent logic simple

            print(f"OneTrust Detected (Banner): {data.get('onetrust_detected')}")
            print(f"GTM ID: {data.get('gtm_id')}")
            print(f"GA4 ID: {data.get('ga4_id')}")
            
            cookie_check = data.get('cookie_compliance')
            if cookie_check:
                print(f"Cookie Compliance: {cookie_check.get('status')}")
                if cookie_check.get('status') == 'FAIL':
                    print(f"New Cookies: {len(cookie_check.get('new_cookies', []))}")
            else:
                print("Cookie Compliance: N/A")

            print(f"Result Action: {data.get('action_taken')}")
            print(f"Captured Cookies: {len(data.get('cookies', []))}")
            
            print("\n--- Network Requests (Pixels) Verification ---")
            pixels = data.get('pixels', [])
            success_count = 0
            for pixel in pixels:
                # Check if status is 200
                if pixel['status'] == 200:
                    success_count += 1
                    if success_count <= 5: # Print first 5 for verification
                        print(f"PASS (200): {pixel['url'][:80]}...") 
            
            print(f"Total Requests: {len(pixels)}")
            print(f"Successful Requests (Status 200): {success_count}")
            
            if success_count > 0:
                print("✅ TEST PASS: Targeting pixels/resources fired successfully.")
            else:
                print("⚠️ TEST WARNING: No successful 200 OK requests captured (or network was silent).")

            # print(json.dumps(result, indent=2))
            print(f"Banner Reappeared (2nd Visit): {data.get('second_visit', {}).get('banner_reappeared')}")
            
            cookies_1st = len(data.get('cookies', []))
            cookies_2nd = len(data.get('second_visit', {}).get('cookies_retained', []))
            print(f"Cookies: 1st Visit={cookies_1st}, 2nd Visit={cookies_2nd}")
            
        else:
            print(f"Failed. Status: {response.status_code}")
            print(response.text)
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    # Test Reject All
    # test_scenario("https://www.cookiesandyou.com/", "reject_all")
    
    # Test Accept All
    # test_scenario("https://www.cookiesandyou.com/", "accept_all")

    # Test Targeting Only
    test_scenario("https://example.com/", "targeting_only")
