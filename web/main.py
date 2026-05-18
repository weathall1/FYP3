from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from database.manager import db_manager
from core.settings import settings
from core.logging import logger
from core.ai_service import ai_service
import os

app = FastAPI(title=settings.APP_NAME)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Templates
templates = Jinja2Templates(directory="web/templates")

@app.get("/", response_class=HTMLResponse)
async def read_item(request: Request):
    logger.info("GET / - Loading index page")
    try:
        # 新版 Starlette 要求 request 必須作為明確參數傳入
        return templates.TemplateResponse(
            request=request, 
            name="index.html"
        )
    except Exception as e:
        logger.error(f"Error rendering index.html: {e}", exc_info=True)
        return HTMLResponse(content=f"Template Error: {e}", status_code=500)

@app.get("/api/data")
async def get_traffic_data():
    logger.info("GET /api/data - Fetching active incidents from database")
    try:
        # 只獲取尚未關閉的事件 (is_closed is None)
        incidents = db_manager.list_incidents(limit=100, include_closed=False)
        logger.info(f"Retrieved {len(incidents)} active incidents from DB")
        data = []
        for inc in incidents:
            try:
                # inc is now a dict
                item = {
                    "incident_number": inc.get("incident_number"),
                    "timestamp": inc.get("timestamp").isoformat() if inc.get("timestamp") else "",
                    "location_latitude": inc.get("location_latitude"),
                    "location_longitude": inc.get("location_longitude"),
                    "location_cn": inc.get("location_cn"),
                    "location_en": inc.get("location_en"),
                    "direction_cn": inc.get("direction_cn"),
                    "direction_en": inc.get("direction_en"),
                    "near_landmark_cn": inc.get("near_landmark_cn"),
                    "near_landmark_en": inc.get("near_landmark_en"),
                    "content_cn": inc.get("content_cn"),
                    "content_en": inc.get("content_en"),
                    "prediction_time": inc.get("prediction_time"), 
                    "severity": inc.get("severity"),
                    "is_closed": inc.get("is_closed").isoformat() if inc.get("is_closed") else "",
                    "cctv_link": inc.get("cctv_link"),
                    "analyze_sentence_cn": inc.get("analyze_sentence_cn"),
                    "analyze_sentence_en": inc.get("analyze_sentence_en")
                }
                data.append(item)
            except Exception as item_err:
                logger.error(f"Error processing item {inc.get('incident_number')}: {item_err}")
                continue
        
        logger.info(f"Successfully processed {len(data)} items for JSON response")
        return JSONResponse(content=data)
    except Exception as e:
        logger.error(f"Error fetching traffic data: {e}", exc_info=True)
        return JSONResponse(status_code=500, content={"error": str(e)})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)
