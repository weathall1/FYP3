import typer
from core.logging import logger
from core.settings import settings
import subprocess
import sys
import os

app = typer.Typer(help="FYP2 Traffic Monitoring System CLI")

@app.command()
def web():
    """Start the Web API server."""
    logger.info("Starting Web API server on 127.0.0.1:5000...")
    import uvicorn
    # 開啟 reload=True 以便開發時自動同步代碼
    uvicorn.run("web.main:app", host="127.0.0.1", port=5000, reload=True)

@app.command()
def scheduler():
    """Start the Crawler Scheduler."""
    logger.info("Starting Crawler Scheduler...")
    from modules.crawler.scheduler import start_scheduler
    start_scheduler()

@app.command()
def chatbot():
    """Start the MCP Chatbot Servers."""
    logger.info("Starting MCP Chatbot Servers...")
    from modules.chatbot.server import main as start_chatbot
    start_chatbot()

@app.command()
def migrate():
    """Migrate legacy JSON data to the database."""
    logger.info("Starting data migration...")
    from database.manager import db_manager
    import json
    from pathlib import Path
    
    json_path = settings.TRAFFIC_JSON_PATH
    if not json_path.exists():
        logger.error(f"JSON file not found at {json_path}")
        return

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    logger.info(f"Migrating {len(data)} records...")
    for item in data:
        # Map JSON fields to DB columns
        db_data = {
            "incident_number": item.get("legacyId") or item.get("id"),
            "timestamp": item.get("time"),
            "content_cn": item.get("text"),
            "location_cn": item.get("groupTitle"), # Fallback if no specific location
            "severity": "Moderate",
            "is_closed": None
        }
        
        # If there's an analyze result or prediction in legacy (optional)
        if "predictiontime" in item:
            db_data["prediction_time"] = item["predictiontime"]

        db_manager.add_or_update_incident(db_data)
    logger.info("Migration complete.")

@app.command()
def all():
    """Start all services in parallel (Development mode)."""
    # 啟動前驗證
    if not settings.validate_config():
        logger.error("Startup aborted due to configuration errors.")
        sys.exit(1)

    logger.info("Starting all services (Web, Scheduler, Chatbot)...")
    processes = []
    import time
    try:
        # 啟動 Web
        p_web = subprocess.Popen([sys.executable, "-m", "main", "web"])
        processes.append(p_web)
        
        # 啟動 Scheduler
        p_sched = subprocess.Popen([sys.executable, "-m", "main", "scheduler"])
        processes.append(p_sched)
        
        # 啟動 Chatbot
        p_chat = subprocess.Popen([sys.executable, "-m", "main", "chatbot"])
        processes.append(p_chat)
        
        logger.info("All processes spawned. Monitoring logs...")
        
        while True:
            # 檢查子行程是否還活著
            for p in processes:
                if p.poll() is not None:
                    logger.error(f"Process {p.args} has terminated unexpectedly.")
            time.sleep(5)
            
    except KeyboardInterrupt:
        logger.info("Stopping all services...")
        for p in processes:
            p.terminate()
            try:
                p.wait(timeout=5)
            except:
                p.kill()

if __name__ == "__main__":
    app()
