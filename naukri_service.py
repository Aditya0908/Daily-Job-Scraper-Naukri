import requests # FIXED 1: Added requests import
from apify_client import ApifyClient
import os

class NaukriScraper:
    def __init__(self, api_token):
        self.client = ApifyClient(api_token)
        self.actor_id = "alpcnRV9YI9lYVPWk"
        
        # Mapping common city names to Naukri's required IDs
        self.CITY_MAP = {
            "bangalore": "213", "bengaluru": "213",
            "delhi": "1", "mumbai": "169", "pune": "185",
            "hyderabad": "204", "chennai": "224", "kolkata": "25",
            "gurgaon": "7", "noida": "5", "ahmedabad": "43"
        }

    def _get_city_ids(self, location_name):
        """Convert city name to ID. Return [] for 'India' or unknown to search nationwide."""
        loc = location_name.lower().strip()
        if loc in ["india", "all", "any", ""]:
            return []
        
        city_id = self.CITY_MAP.get(loc)
        return [city_id] if city_id else []

    def search_jobs(self, 
                    keyword, 
                    experience, 
                    location, 
                    max_jobs=50, 
                    freshness="all", 
                    sort_by="relevance", 
                    work_modes=None):
        
        # 1. Translate city and fix parameters
        city_ids = self._get_city_ids(location)
        limit = max(50, int(max_jobs))  # Scraper requires minimum 50
        
        run_input = {
            "keyword": keyword,
            "experience": str(experience),
            "cities": city_ids,
            "maxJobs": limit,
            "freshness": str(freshness),
            "sortBy": sort_by,
            "workMode": work_modes if work_modes else [],
            "fetchDetails": False
        }

        print(f"\n--- Starting Scrape ---")
        print(f"Keyword: {keyword} | Exp: {experience} | Location: {location} (IDs: {city_ids})")
        print(f"Filters: Freshness: {freshness}, Modes: {work_modes}")

        try:
            # 2. Run the Actor
            run = self.client.actor(self.actor_id).call(run_input=run_input)
            
            # FIXED 3: Fixed the weird line break here
            # 3. Fetch Results from Dataset
            dataset_items = list(self.client.dataset(run["defaultDatasetId"]).iterate_items())
            
            if dataset_items:
                print(f"\n[DEBUG] Raw Keys from Scraper: {list(dataset_items[0].keys())}")
            
            processed_jobs = []
            for item in dataset_items:
                # Target the nested dictionary if it exists, otherwise use the item itself
                details = item.get("jobDetails", item)
                
                # Safely extract nested company name
                company_data = details.get("company", {})
                company_name = details.get("companyName") or (company_data.get("name") if isinstance(company_data, dict) else "No Company")

                # URL is often in the 'seo' block when nested
                url = item.get("seo", {}).get("url") or details.get("jdURL") or details.get("url") or "#"

                processed_jobs.append({
                    "title": details.get("title") or details.get("jobTitle") or "No Title",
                    "company": company_name,
                    "location": details.get("location") or details.get("place") or "No Location",
                    "salary": details.get("salary") or "Not Disclosed",
                    "url": url,
                    "posted": details.get("createdDate") or details.get("postedDay") or "Unknown"
                })

            return processed_jobs

        except Exception as e:
            print(f"ERROR: {e}")
            return []

# FIXED 2: Moved this function OUTSIDE the NaukriScraper class
def send_telegram_message(job_list, bot_token, chat_id):
    """Sends the top 15 jobs to your Telegram app."""
    if not job_list:
        message = "🤖 Daily Job Alert: No new jobs found today matching your criteria."
    else:
        message = f"🌟 <b>Daily Job Alerts: Found {len(job_list)} Jobs</b>\n\n"
        # Send top 15 to avoid hitting Telegram's message length limit
        for i, job in enumerate(job_list[:15], 1): 
            message += f"<b>{i}. {job['title']}</b>\n"
            message += f"🏢 {job['company']} | 📍 {job['location']}\n"
            message += f"💰 {job['salary']}\n"
            message += f"🔗 <a href='{job['url']}'>Apply Here</a>\n\n"

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True # Keeps the message clean
    }
    
    response = requests.post(url, json=payload)
    if response.status_code == 200:
        print("Telegram message sent successfully!")
    else:
        print(f"Failed to send Telegram message: {response.text}")

# --- DUMMY USER INPUT DATA ---
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()                 

    # Fetch secrets safely
    MY_TOKEN = os.environ.get("APIFY_TOKEN")
    TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
    TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
    
    scraper = NaukriScraper(MY_TOKEN)

    # 2. Dummy user parameters
    results = scraper.search_jobs(
        keyword="AI Engineer",
        experience="2",          
        location="India",        
        max_jobs=50,             
        freshness="15",           
        sort_by="date",          
        work_modes=["office","remote", "hybrid"]
    )
    
    # Send to Telegram
    send_telegram_message(results, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID)
    
    # 3. Display Final Output on Terminal
    if results:
        print(f"\nSUCCESS: Found {len(results)} jobs.")
        print("-" * 50)
        for i, job in enumerate(results[:5], 1): 
            print(f"{i}. {job['title']} | {job['company']}")
            print(f"   Loc: {job['location']} | Sal: {job['salary']}")
            print(f"   Link: {job['url']}")
            print("-" * 50)
    else:
        print("\nNo jobs found. Try broadening your filters (e.g., set freshness to 'all').")