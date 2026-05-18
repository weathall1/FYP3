import requests
import xml.etree.ElementTree as ET
from datetime import datetime
from core.settings import settings
from core.logging import logger
from database.manager import db_manager
from .xml_utils import append_to_output_xml, remove_from_output_xml, cleanup_old_resolved

def fetch_traffic_news():
    """Fetch traffic news from TD XML and update database and output XML."""
    logger.info(f"Starting TD traffic news fetch from {settings.TRAFFIC_NEWS_URL}")
    try:
        response = requests.get(settings.TRAFFIC_NEWS_URL, timeout=10)
        response.raise_for_status()

        settings.LATEST_XML_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(settings.LATEST_XML_PATH, "wb") as f:
            f.write(response.content)
        logger.info(f"Saved latest traffic news XML to {settings.LATEST_XML_PATH}")

        root = ET.fromstring(response.content)

        for message in root.findall('.//message'):
            incident_number = message.find('INCIDENT_NUMBER').text
            incident_status_en = message.find('INCIDENT_STATUS_EN').text
            content_en = message.find('CONTENT_EN').text or ""
            heading_en = message.find('INCIDENT_HEADING_EN').text
            announcement_date = message.find('ANNOUNCEMENT_DATE').text

            if heading_en != "Road Incident":
                continue

            # Check if closed or re-opened
            if incident_status_en == "CLOSED" or ('re-opened' in content_en.lower() or 'reopened' in content_en.lower()):
                existing = db_manager.get_incident(incident_number)
                # 只有當資料庫中尚未標記為關閉時，才更新關閉時間
                if existing and existing.is_closed is None:
                    logger.info(f"Incident {incident_number} newly closed. Setting is_closed timestamp.")
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    db_manager.update_incident(incident_number, is_closed=now_str)
                else:
                    logger.debug(f"Incident {incident_number} is already closed in DB. Skipping timestamp update.")
                
                remove_from_output_xml(incident_number)
                continue

            # Prepare data for DB and XML
            message_data = {
                'incident_number': incident_number,
                'INCIDENT_NUMBER': incident_number,
                'INCIDENT_HEADING_EN': heading_en,
                'INCIDENT_HEADING_CN': (message.find('INCIDENT_HEADING_CN').text if message.find('INCIDENT_HEADING_CN') is not None else "") or "",
                'INCIDENT_DETAIL_EN': (message.find('INCIDENT_DETAIL_EN').text if message.find('INCIDENT_DETAIL_EN') is not None else "") or "",
                'INCIDENT_DETAIL_CN': (message.find('INCIDENT_DETAIL_CN').text if message.find('INCIDENT_DETAIL_CN') is not None else "") or "",
                'LOCATION_EN': (message.find('LOCATION_EN').text if message.find('LOCATION_EN') is not None else "") or "",
                'LOCATION_CN': (message.find('LOCATION_CN').text if message.find('LOCATION_CN') is not None else "") or "",
                'DISTRICT_EN': (message.find('DISTRICT_EN').text if message.find('DISTRICT_EN') is not None else "") or "",
                'DISTRICT_CN': (message.find('DISTRICT_CN').text if message.find('DISTRICT_CN') is not None else "") or "",
                'DIRECTION_EN': (message.find('DIRECTION_EN').text if message.find('DIRECTION_EN') is not None else "") or "",
                'DIRECTION_CN': (message.find('DIRECTION_CN').text if message.find('DIRECTION_CN') is not None else "") or "",
                'ANNOUNCEMENT_DATE': announcement_date,
                'INCIDENT_STATUS_EN': incident_status_en,
                'INCIDENT_STATUS_CN': (message.find('INCIDENT_STATUS_CN').text if message.find('INCIDENT_STATUS_CN') is not None else "") or "",
                'NEAR_LANDMARK_EN': (message.find('NEAR_LANDMARK_EN').text if message.find('NEAR_LANDMARK_EN') is not None else "") or "",
                'NEAR_LANDMARK_CN': (message.find('NEAR_LANDMARK_CN').text if message.find('NEAR_LANDMARK_CN') is not None else "") or "",
                'BETWEEN_LANDMARK_EN': (message.find('BETWEEN_LANDMARK_EN').text if message.find('BETWEEN_LANDMARK_EN') is not None else "") or "",
                'BETWEEN_LANDMARK_CN': (message.find('BETWEEN_LANDMARK_CN').text if message.find('BETWEEN_LANDMARK_CN') is not None else "") or "",
                'ID': (message.find('ID').text if message.find('ID') is not None else "") or "",
                'CONTENT_EN': content_en,
                'CONTENT_CN': (message.find('CONTENT_CN').text if message.find('CONTENT_CN') is not None else "") or "",
                'LATITUDE': (message.find('LATITUDE').text if message.find('LATITUDE') is not None else "0.0") or "0.0",
                'LONGITUDE': (message.find('LONGITUDE').text if message.find('LONGITUDE') is not None else "0.0") or "0.0",
            }

            # Map to DB model fields
            raw_status = message_data['INCIDENT_STATUS_EN']

            # 初步映射 TD 狀態到新的 4 個等級 (首字母大寫)
            severity_map = {
                "Serious": "Severe",
                "Moderate": "Moderate",
                "Normal": "Minor",
                "High": "Critical"
            }
            final_severity = severity_map.get(raw_status, "Moderate")

            # 獲取現有案件以檢查舊有的嚴重程度
            existing_incident = db_manager.get_incident(incident_number)

            # 如果是已存在案件且新狀態是 "Updated"，保留舊等級
            if raw_status == "Updated" and existing_incident:
                final_severity = existing_incident.severity

            # 處理座標：如果 XML 沒提供，則進行 Geocoding
            from modules.analyzer.geocoding import geocode_place
            lat_str = message_data.get('LATITUDE', "0.0")
            lon_str = message_data.get('LONGITUDE', "0.0")

            try:
                lat = float(lat_str) if lat_str and lat_str != "0.0" else None
                lon = float(lon_str) if lon_str and lon_str != "0.0" else None
            except:
                lat, lon = None, None

            if lat is None or lon is None:
                # 嘗試使用地點進行 Geocoding
                search_text = f"{message_data['LOCATION_CN']} {message_data['NEAR_LANDMARK_CN']}".strip()
                if search_text:
                    logger.info(f"Geocoding missing coordinates for {incident_number}: {search_text}")
                    lat, lon = geocode_place(search_text)

            from modules.crawler.utils import to_hkt
            db_data = {
                'incident_number': incident_number,
                'timestamp': to_hkt(announcement_date),
                'location_en': message_data['LOCATION_EN'],
                'location_cn': message_data['LOCATION_CN'],
                'direction_en': message_data['DIRECTION_EN'],
                'direction_cn': message_data['DIRECTION_CN'],
                'near_landmark_en': message_data['NEAR_LANDMARK_EN'],
                'near_landmark_cn': message_data['NEAR_LANDMARK_CN'],
                'content_en': message_data['CONTENT_EN'],
                'content_cn': message_data['CONTENT_CN'],
                'location_latitude': lat,
                'location_longitude': lon,
                'severity': final_severity
            }

            # Update DB
            incident_exists = existing_incident is not None
            db_manager.add_or_update_incident(db_data)

            # --- AI ENRICHMENT & PREDICTION ---
            if not incident_exists:
                from modules.chatbot.tools import update_traffic_xml_event
                logger.info(f"New TD incident detected: {incident_number}. Triggering enrichment...")
                update_traffic_xml_event(incident_number)

            # Update output XML
            append_to_output_xml(message_data)
            
            # Note: trigger_update call is omitted here as it depends on mcpmodule
            # which might need further refactoring to be compatible with new structure.
            # If enrichment is needed, it should be called via a centralized service.
            
        cleanup_old_resolved()

    except Exception as e:
        logger.error(f"Error fetching traffic news: {e}")

if __name__ == "__main__":
    fetch_traffic_news()
