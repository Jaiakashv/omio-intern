from playwright.sync_api import sync_playwright
import json
import re
from datetime import datetime, timedelta

def scrape_12go():
    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto("https://12go.asia/en", timeout=60000)

        page.wait_for_timeout(8000)

        routes = page.query_selector_all("a[href*='/travel/']")

        try:
            for route in routes:
                data = {}

                href = route.get_attribute("href")
                if not href:
                    continue
                full_url = f"https://12go.asia{href}"
                data['Route URL'] = full_url

                raw_text = route.inner_text().strip()
                data['Title'] = raw_text

                lines = raw_text.split('\n')

                if len(lines) >= 2:
                    data['From-To'] = lines[1]
                    if ' → ' in lines[1]:
                        parts = lines[1].split(' → ')
                        data['From'] = parts[0].strip()
                        data['To'] = parts[1].strip()
                    else:
                        data['From'] = None
                        data['To'] = None
                else:
                    if '→' in data['Title']:
                        data['From-To'] = data['Title']
                        parts = data['Title'].split('→')
                        data['From'] = parts[0].strip()
                        data['To'] = parts[1].strip()
                    else:
                        data['From-To'] = None
                        data['From'] = None
                        data['To'] = None

                data['Duration'] = None
                data['Price'] = None

                for line in lines:
                    line = line.strip()
                    if re.search(r'\b\d+\s*(h|m)\b', line.lower()):
                        data['Duration'] = line

                detail_page = browser.new_page()
                detail_page.goto(full_url, timeout=60000)
                detail_page.wait_for_timeout(6000)

                trip_content = detail_page.query_selector("div.trip-content")

                if trip_content:
                    try:
                        info_block = trip_content.query_selector("div[data-qa='points-short-route-info']")
                        if info_block:
                            info_text = info_block.inner_text().strip()
                            lines_info = info_text.split('\n')

                            data['Transport Type'] = None
                            data['Operator'] = None

                            for line in lines_info:
                                line = line.strip()
                                if 'with' in line:
                                    match = re.search(r'with (.*?) in ', line, re.IGNORECASE)
                                    if match:
                                        data['Operator'] = match.group(1).strip()
                                    else:
                                        after_with = line.split('with', 1)[1].strip()
                                        data['Operator'] = after_with

                                    before_with = line.split('with', 1)[0].strip()
                                    data['Transport Type'] = before_with

                                elif any(mode in line.lower() for mode in ['bus', 'train', 'ferry', 'flight', 'van', 'minibus']):
                                    data['Transport Type'] = line

                    except:
                        data['Transport Type'] = None
                        data['Operator'] = None

                    try:
                        # Wait for price element to be visible
                        detail_page.wait_for_selector("div[class*='price']", timeout=5000)
                        price_element = detail_page.query_selector("div[class*='price']")
                        if price_element:
                            data['Price'] = price_element.inner_text().strip()
                    except Exception as e:
                        print(f"⚠️  Price not found on detail page: {str(e)[:100]}...")
                        data['Price'] = "Not Available"

                    try:
                        dep_time = trip_content.query_selector("strong[data-qa='trip-time dep']")
                        if dep_time:
                            data['Departure Time'] = dep_time.inner_text().strip()
                        else:
                            data['Departure Time'] = None
                    except:
                        data['Departure Time'] = None

                    try:
                        arr_time = trip_content.query_selector("strong[data-qa='trip-time arr']")
                        if arr_time:
                            data['Arrival Time'] = arr_time.inner_text().strip()
                        else:
                            data['Arrival Time'] = None
                    except:
                        data['Arrival Time'] = None

                    try:
                        dep = data['Departure Time']
                        arr = data['Arrival Time']
                        if dep and arr:
                            fmt = "%H:%M"
                            dep_time = datetime.strptime(dep, fmt)
                            arr_time = datetime.strptime(arr, fmt)

                            if arr_time < dep_time:
                                arr_time += timedelta(days=1)

                            duration_td = arr_time - dep_time
                            hours, remainder = divmod(duration_td.seconds, 3600)
                            minutes = remainder // 60

                            data['Duration'] = f"{hours}h {minutes}m"
                    except:
                        pass

                else:
                    data['Transport Type'] = None
                    data['Operator'] = None
                    data['Departure Time'] = None
                    data['Arrival Time'] = None

                if not data['Price']:
                    data['Price'] = "Not Available"

                detail_page.close()

                print(f"✅ Scraped: {data['From-To']}")
                results.append(data)
                
                # No maximum limit - will scrape all routes
                print(f"✅ Scraped route {len(results)}: {data['From']} → {data['To']}")

        except KeyboardInterrupt:
            print("\n⏹️ Interrupted by user.")

        finally:
            browser.close()
            
            # Save as JSON
            json_filename = "popular_routes_with_details.json"
            with open(json_filename, "w", encoding="utf-8") as f:
                json.dump(results, f, ensure_ascii=False, indent=4)
            
            # Save as JS
            js_filename = "popular_routes_with_details.js"
            with open(js_filename, "w", encoding="utf-8") as f:
                f.write(f"const popularRoutes = {json.dumps(results, ensure_ascii=False, indent=2)};\n")
                f.write("export default popularRoutes;")
            
            print(f"✅ Done! Saved {len(results)} routes to both {json_filename} and {js_filename}")

if __name__ == "__main__":
    scrape_12go()
