import sys
import os
import json
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any, Optional
from mcp.server.fastmcp import FastMCP
from core.logging import logger
from core.settings import settings
from core.ai_service import ai_service
from database.manager import db_manager
from modules.predictor.model_utils import load_model, predict_time
from modules.predictor.preprocessor import clean_time
from modules.analyzer.geocoding import geocode_place
import xml.etree.ElementTree as ET
import math

# Initialize MCP Server
mcp_chatbot = FastMCP("FYP3-Traffic-Enrichment")

# --- MCP Tool Registration ---
@mcp_chatbot.tool()
def report_user_traffic_incident(
    location_text: str,
    description: str,
    location_en: Optional[str] = None,
    content_en: Optional[str] = None,
    direction_cn: Optional[str] = None,
    direction_en: Optional[str] = None,
    near_landmark_cn: Optional[str] = None,
    near_landmark_en: Optional[str] = None,
    image_url: Optional[str] = None,
    severity: Optional[str] = "Moderate"
) -> Dict[str, Any]:
    """
    Allow users to report a traffic incident manually.
    The AI will geocode the location and store the incident in the database.
    """
    try:
        from modules.crawler.utils import to_hkt
        now = datetime.now()
        hkt_time = to_hkt(now)
        incident_number = f"UR-{now.strftime('%y%m%d')}-{int(now.timestamp()) % 100000:05d}"
        
        logger.info(f"🚨 User Report: {location_text} | {description}")

        # Geocoding
        lat, lon = geocode_place(location_text)

        record = {
            "incident_number": incident_number,
            "timestamp": hkt_time,
            "location_latitude": lat,
            "location_longitude": lon,
            "location_cn": location_text,
            "location_en": location_en or "",
            "content_cn": description,
            "content_en": content_en or "",
            "direction_cn": direction_cn or "",
            "direction_en": direction_en or "",
            "near_landmark_cn": near_landmark_cn or "",
            "near_landmark_en": near_landmark_en or "",
            "severity": severity or "Moderate",
            "cctv_link": image_url or "",
            "is_closed": None
        }

        db_manager.add_or_update_incident(record)
        
        # Trigger enrichment (Vision & Prediction)
        update_traffic_xml_event(incident_number)

        return {
            "success": True,
            "incident_number": incident_number,
            "message": f"Successfully recorded user incident {incident_number}"
        }
    except Exception as e:
        logger.error(f"report_user_traffic_incident failed: {e}")
        return {"success": False, "error": str(e)}

@mcp_chatbot.tool()
def close_traffic_incident(
    incident_number: str,
    closing_description: Optional[str] = None
) -> Dict[str, Any]:
    """
    Mark an existing traffic incident as closed.
    """
    try:
        from modules.crawler.utils import to_hkt
        now_hkt = to_hkt(datetime.now())
        
        logger.info(f"🚪 Closing Incident: {incident_number}")
        
        update_data = {"is_closed": now_hkt}
        if closing_description:
            update_data["content_cn"] = closing_description

        success = db_manager.update_incident(incident_number, **update_data)
        
        if success:
            return {
                "success": True,
                "incident_number": incident_number,
                "message": f"Incident {incident_number} marked as closed at {now_hkt}"
            }
        return {"success": False, "error": f"Incident {incident_number} not found"}
    except Exception as e:
        logger.error(f"close_traffic_incident failed: {e}")
        return {"success": False, "error": str(e)}

@mcp_chatbot.tool()
def enrich_traffic_incident(incident_number: str) -> str:
    """
    Manually trigger AI enrichment (Vision & Prediction) for a specific incident.
    Returns a success/failure message.
    """
    result = update_traffic_xml_event(incident_number)
    if result.get("success"):
        return f"Successfully enriched incident {incident_number}"
    return f"Failed to enrich incident {incident_number}"

def calculate_distance(lat1, lon1, lat2, lon2):
    if None in (lat1, lon1, lat2, lon2): return float('inf')
    return math.sqrt((float(lat1) - float(lat2))**2 + (float(lon1) - float(lon2))**2)

def get_700m_cameras(lat, lon):
    cctv_xml_path = settings.DATA_DIR / "Traffic_Camera_Locations_En.xml"
    if not cctv_xml_path.exists(): return []
    tree = ET.parse(cctv_xml_path)
    root = tree.getroot()
    nearby = []
    for cam in root.findall('.//image'):
        c_lat = float(cam.find('latitude').text)
        c_lon = float(cam.find('longitude').text)
        dist = calculate_distance(lat, lon, c_lat, c_lon)
        if dist < 0.0063:
            nearby.append({
                "id": cam.find('key').text,
                "region": cam.find('region').text if cam.find('region') is not None else "",
                "district": cam.find('district').text if cam.find('district') is not None else "",
                "description": cam.find('description').text or "",
                "easting": cam.find('easting').text if cam.find('easting') is not None else "",
                "northing": cam.find('northing').text if cam.find('northing') is not None else "",
                "lat": c_lat, "lon": c_lon, "distance": dist
            })
    return nearby

# --- Redundancy-Safe Facebook Processing ---
def clean_record(data: Dict[str, Any]) -> Dict[str, Any]:
    """Helper to ensure no literal 'null' or None values are stored as strings."""
    cleaned = {}
    for k, v in data.items():
        if v is None or str(v).lower() == "null" or str(v).strip() == "":
            # 座標欄位保持 None，文字欄位轉為 ""
            if k in ["location_latitude", "location_longitude", "is_closed", "timestamp"]:
                cleaned[k] = v if v is not None else None
            else:
                cleaned[k] = ""
        else:
            cleaned[k] = v
    return cleaned

def process_facebook_posts(posts: List[Dict[str, Any]]) -> Dict[str, Any]:
    logger.info(f"Processing {len(posts)} Facebook posts...")
    added = 0
    for item in posts:
        raw_id = item.get("legacyId") or str(item.get("id", "unknown"))
        incident_number = f"FB-{raw_id}" if not raw_id.startswith("FB-") else raw_id
        
        if db_manager.get_incident(incident_number): continue

        text = item.get("text", "")
        logger.info(f"New post: {incident_number}. Calling AI...")
        extracted = ai_service.analyze_traffic_text(text)
        if not extracted: continue

        # 提取 FB 貼文中的圖片 (優先使用 FB 現場直連圖)
        # 修正：根據實測資料結構，圖片是放在 'attachments' 而非 'media'
        fb_image = None
        attachments = item.get("attachments", [])
        if isinstance(attachments, list) and len(attachments) > 0:
            for a in attachments:
                if a.get("__isMedia") == "Photo" or a.get("__typename") == "Photo":
                    # 優先取 JPG 直連網址 (photo_image.uri)，其次取展示網址 (url)
                    p_img = a.get("photo_image", {})
                    fb_image = p_img.get("uri") or a.get("url")
                    if fb_image: break
            
            # 如果迴圈沒找到，退而求其次找第一個 attachment 的 thumbnail
            if not fb_image:
                fb_image = attachments[0].get("thumbnail") or attachments[0].get("url")
        
        # 兼容性 Fallback
        if not fb_image:
            fb_image = item.get("thumbnail")
        
        if fb_image:
            logger.info(f"Successfully extracted FB image for {incident_number}: {fb_image[:50]}...")

        place = extracted.get("location_cn") or extracted.get("location_en")
        lat, lon = geocode_place(place) if place else (None, None)

        # --- 時間處理：使用統一工具轉換為香港時間 (HKT) ---
        from modules.crawler.utils import to_hkt, combine_date_with_time_hint
        base_hkt_time = to_hkt(item.get("time"))
        
        # 套用內文時間暗示 (Time Hint)
        hkt_time = combine_date_with_time_hint(base_hkt_time, extracted.get("time_hint"))

        record = {
            "incident_number": incident_number,
            "timestamp": hkt_time,
            "location_latitude": lat, "location_longitude": lon,
            "location_cn": extracted.get("location_cn", ""), "location_en": extracted.get("location_en", ""),
            "direction_cn": extracted.get("direction_cn", ""), "direction_en": extracted.get("direction_en", ""),
            "near_landmark_cn": extracted.get("near_landmark_cn", ""), "near_landmark_en": extracted.get("near_landmark_en", ""),
            "content_cn": extracted.get("content_cn") or text, "content_en": extracted.get("content_en", ""),
            "severity": extracted.get("severity", "Moderate"), "is_closed": None,
            "cctv_link": fb_image # 預填 FB 圖片 URL
        }
        
        # 強制清理 null 欄位
        final_record = clean_record(record)
        db_manager.add_or_update_incident(final_record)
        
        # 觸發後續補全 (會自動判斷要不要找 CCTV)
        update_traffic_xml_event(incident_number)
        added += 1
    return {"success": True, "processed_count": added}

def update_traffic_xml_event(incident_number: str) -> Dict[str, Any]:
    logger.info(f"🚀 Enrichment Chain: {incident_number}")
    try:
        incident = db_manager.get_incident(incident_number)
        if not incident: return {"success": False}

        # --- 第一步：文字深度分析 (判定等級與提取更多資訊) ---
        # 如果是 TD 案件且尚未經過 AI 判定，則觸發一次文字分析
        if incident.incident_number.startswith("IN") and (not incident.content_en or incident.severity not in ["Minor", "Moderate", "Severe", "Critical"]):
            logger.info(f"Refining TD incident with AI Text Analysis: {incident_number}")
            text_to_analyze = f"{incident.location_cn} {incident.content_cn}"
            extracted = ai_service.analyze_traffic_text(text_to_analyze)
            if extracted:
                db_manager.update_incident(
                    incident_number, 
                    severity=extracted.get("severity", incident.severity),
                    content_en=extracted.get("content_en", incident.content_en),
                    location_en=extracted.get("location_en", incident.location_en),
                    near_landmark_en=extracted.get("near_landmark_en", incident.near_landmark_en)
                )
                # 重新獲取更新後的物件
                incident = db_manager.get_incident(incident_number)

        # 杜絕重複分析 (影像與預測)
        if incident.analyze_sentence_cn and incident.prediction_time:
             return {"success": True}

        image_url = None
        
        # --- 策略：FB 圖片優先，無圖則找 CCTV ---
        if incident.cctv_link and (incident.cctv_link.startswith("http") or "facebook" in incident.cctv_link):
            logger.info(f"Using FB local image: {incident.cctv_link}")
            image_url = incident.cctv_link
        else:
            # 找 CCTV
            best_cam_id = None
            landmark_name = incident.near_landmark_en
            location_name = incident.location_en
            
            if incident.location_latitude and incident.location_longitude:
                candidates = get_700m_cameras(incident.location_latitude, incident.location_longitude)
                if candidates:
                    event_context = f"Loc: {location_name}, Landmark: {landmark_name}, Content: {incident.content_en}"
                    selection = ai_service.select_camera(event_info=event_context, cameras_info=json.dumps(candidates[:10]))
                    best_cam_id = selection.get("selected_id")
            
            if best_cam_id:
                db_manager.update_incident(incident_number, cctv_link=best_cam_id)
                image_url = f"https://tdcctv.data.one.gov.hk/{best_cam_id}.JPG"

        # --- 執行影像分析 ---
        if image_url:
            vision_prompt = (
                "請根據以下要求描述這張影像：\n"
                "1. 簡潔描述此圖片中的交通狀況，重點關注事故痕跡或車道狀態。道路是否暢通，適合行車。\n"
                "2. Concisely describe the traffic conditions, focusing on accident traces or lane status. Indicate if the road is clear and suitable for driving.\n"
                "Format: \nCN: [描述]\nEN: [Description]"
            )
            analysis = ai_service.analyze_image(image_url, vision_prompt)
            if analysis:
                cn_part, en_part = analysis, analysis
                if "CN:" in analysis and "EN:" in analysis:
                    parts = analysis.split("EN:")
                    cn_part = parts[0].replace("CN:", "").strip()
                    en_part = parts[1].strip()
                db_manager.update_incident(incident_number, analyze_sentence_cn=cn_part, analyze_sentence_en=en_part)

        perform_traffic_prediction(incident_number)
        return {"success": True}
    except Exception as e:
        logger.error(f"Enrichment error: {e}")
        return {"success": False}

def perform_traffic_prediction(incident_number: str) -> Dict[str, Any]:
    try:
        from modules.predictor.predictor import FullPredictor
        sys.modules['__main__'].FullPredictor = FullPredictor
        incident = db_manager.get_incident(incident_number)
        if not incident: return {"success": False}
        df = pd.DataFrame([{
            'incident_number': incident_number, 'eng_text': incident.content_en or '',
            'location': incident.location_en or '', 'status': 'NEW',
            'time': incident.timestamp.isoformat() if incident.timestamp else datetime.now().isoformat(),
            'is_start': True, 'traffic_density': 'Medium', 'incident_type': 'road_incidents_and_hazards', 'is_end': False
        }])
        df = clean_time(df)
        local_model = load_model(os.path.join(settings.BASE_DIR, settings.MODEL_PATH))
        if local_model:
            status, results = predict_time(local_model, df)
            if status == 1 and results:
                db_manager.update_incident(incident_number, prediction_time=f"{results[0].get('predicted_duration_minutes', 0):.1f} ")
        return {"success": True}
    except Exception as e:
        logger.error(f"Prediction failed: {e}")
        return {"success": False}

if __name__ == "__main__":
    pass
