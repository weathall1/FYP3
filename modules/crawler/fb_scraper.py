import json
from apify_client import ApifyClient
from core.settings import settings
from core.logging import logger

def fetch_group_data():
    """Use Apify Facebook Groups Scraper to scrape group posts and save to file."""
    logger.info("Starting Facebook group scraping...")
    
    if not settings.APIFY_API_TOKEN:
        logger.error("APIFY_API_TOKEN is not set in settings.")
        return []

    try:
        client = ApifyClient(settings.APIFY_API_TOKEN)

        run_input = {
            "persistCookiesPerSession": False,
            "proxy": {"apifyProxyGroups": ["RESIDENTIAL"]},
            "resultsLimit": settings.FB_RESULTS_LIMIT,
            "startUrls": [{"url": settings.FB_GROUP_URL}],
            "useSessionPool": True,
            "viewOption": "CHRONOLOGICAL",
            "maxRequestRetries": 10
        }

        # Run the Apify Actor
        run = client.actor("apify/facebook-groups-scraper").call(run_input=run_input)

        # Get and store results
        group_data = []
        for item in client.dataset(run["defaultDatasetId"]).iterate_items():
            group_data.append(item)

        if group_data:
            settings.FB_DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(settings.FB_DATA_FILE, "w", encoding="utf-8") as file:
                json.dump(group_data, file, ensure_ascii=False, indent=4)
            logger.info(f"Facebook group scraping complete: {len(group_data)} items saved to {settings.FB_DATA_FILE}")
            
            # --- AI PROCESSING INTEGRATION ---
            from modules.chatbot.tools import process_facebook_posts
            logger.info("Processing scraped data with AI Service...")
            ai_result = process_facebook_posts(group_data)
            if ai_result.get("success"):
                logger.info(f"AI Processing Success: {ai_result.get('processed_count')} posts updated in DB.")
            else:
                logger.error(f"AI Processing Failed: {ai_result.get('error')}")
        else:
            logger.info("Facebook group scraping complete: No data found.")
        
        return group_data

    except Exception as e:
        logger.error(f"Error during Facebook group scraping: {e}")
        return []

if __name__ == "__main__":
    fetch_group_data()
