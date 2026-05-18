from apscheduler.schedulers.blocking import BlockingScheduler
from .td_fetcher import fetch_traffic_news
from .fb_scraper import fetch_group_data
from core.settings import settings
from core.logging import logger
import time

def td_job():
    logger.info("Starting scheduled TD Traffic News fetch...")
    fetch_traffic_news()

def fb_job():
    logger.info("Starting scheduled Facebook Scraping fetch...")
    from modules.chatbot.tools import process_facebook_posts
    group_data = fetch_group_data()
    if group_data:
        logger.info(f"Processing {len(group_data)} Facebook posts via MCP Tool...")
        result = process_facebook_posts(group_data)
        if result.get("success"):
            logger.info(f"Successfully processed Facebook posts: {result.get('message')}")
        else:
            logger.error(f"Failed to process Facebook posts: {result.get('error')}")

def cleanup_job():
    """Mark incidents older than 24 hours as closed."""
    logger.info("Checking for expired incidents (>24h)...")
    from database.manager import db_manager
    from database.models import TrafficIncident
    from datetime import datetime, timedelta
    
    threshold = datetime.now() - timedelta(hours=24)
    with db_manager.get_session() as session:
        expired = session.query(TrafficIncident).filter(
            TrafficIncident.is_closed == None,
            TrafficIncident.timestamp < threshold
        ).all()
        
        for inc in expired:
            inc.is_closed = datetime.now()
            logger.info(f"Auto-closed expired incident: {inc.incident_number}")

def start_scheduler():
    scheduler = BlockingScheduler()
    
    # TD Traffic News Fetching (Interval from settings)
    scheduler.add_job(
        td_job, 
        'interval', 
        minutes=settings.FETCH_INTERVAL_MINUTES, 
        id='td_fetcher_job'
    )
    
    # FB Group Scraping (Every 1 hour)
    scheduler.add_job(
        fb_job, 
        'interval', 
        hours=1, 
        id='fb_scraper_job'
    )

    # Cleanup Task (Every 1 minute)
    scheduler.add_job(
        cleanup_job,
        'interval',
        minutes=1,
        id='cleanup_task'
    )
    
    # Initial runs
    scheduler.add_job(td_job, 'date', id='td_fetcher_initial')
    scheduler.add_job(fb_job, 'date', id='fb_scraper_initial')
    scheduler.add_job(cleanup_job, 'date', id='cleanup_initial')

    logger.info(f"APScheduler started. TD interval: {settings.FETCH_INTERVAL_MINUTES}m, FB interval: 1h")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler shutting down...")

if __name__ == "__main__":
    start_scheduler()
