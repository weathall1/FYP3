import xml.etree.ElementTree as ET
import xml.dom.minidom as minidom
import logging
from datetime import datetime
import pytz
from pathlib import Path
from core.settings import settings
from core.logging import logger
from database.manager import db_manager
from .utils import parse_datetime

def pretty_print_xml(tree):
    xml_str = ET.tostring(tree.getroot(), encoding='unicode')
    parsed = minidom.parseString(xml_str)
    pretty_xml = parsed.toprettyxml(indent="  ", encoding="utf-8").decode('utf-8')
    lines = [line.rstrip() for line in pretty_xml.splitlines() if line.strip()]
    return '\n'.join(lines)


def initialize_output_xml():
    output_xml_file = settings.OUTPUT_XML_PATH
    if not output_xml_file.exists():
        output_xml_file.parent.mkdir(parents=True, exist_ok=True)
        root = ET.Element("list", attrib={
            "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
            "xsi:schemaLocation": "https://www.td.gov.hk/en/special_news/trafficnews.xsd"
        })
        tree = ET.ElementTree(root)
        with open(output_xml_file, 'w', encoding='utf-8') as f:
            f.write(pretty_print_xml(tree))


def remove_from_output_xml(incident_number):
    output_xml_file = settings.OUTPUT_XML_PATH
    if not output_xml_file.exists():
        return
    try:
        tree = ET.parse(output_xml_file)
        root = tree.getroot()
        modified = False
        for message in root.findall('.//message'):
            if message.find('INCIDENT_NUMBER').text == incident_number:
                root.remove(message)
                modified = True
        if modified:
            with open(output_xml_file, 'w', encoding='utf-8') as f:
                f.write(pretty_print_xml(tree))
            logger.info(f"Removed {incident_number} from output XML")
            
            # 修正：不再從資料庫刪除紀錄，以保留歷史數據與符合 3 分鐘顯示規範
            # db_manager.delete_incident(incident_number)
            
    except Exception as e:
        logger.error(f"Error in remove_from_output_xml: {e}")


def cleanup_old_resolved():
    output_xml_file = settings.OUTPUT_XML_PATH
    if not output_xml_file.exists():
        return
    try:
        tree = ET.parse(output_xml_file)
        root = tree.getroot()
        local_tz = pytz.timezone(settings.TIMEZONE)
        now = datetime.now(local_tz)
        to_remove = []

        for message in root.findall('.//message'):
            incident_number = message.find('INCIDENT_NUMBER').text
            heading_en = message.find('INCIDENT_HEADING_EN').text
            if heading_en != "Road Incident":
                continue

            status_en = message.find('INCIDENT_STATUS_EN').text
            content_en = message.find('CONTENT_EN').text or ""
            ann_date_str = message.find('ANNOUNCEMENT_DATE').text
            ann_date = parse_datetime(ann_date_str) if ann_date_str else None

            if status_en == "CLOSED" and ann_date:
                age_threshold = 0
            elif ('re-opened' in content_en.lower() or 'reopened' in content_en.lower()) and ann_date:
                age_threshold = 3
            else:
                age_threshold = 24

            if ann_date and (now - ann_date).total_seconds() / 3600 > age_threshold:
                to_remove.append(incident_number)

        for inc_num in set(to_remove):
            remove_from_output_xml(inc_num)
    except Exception as e:
        logger.error(f"Error in cleanup_old_resolved: {e}")


def append_to_output_xml(message_data):
    """Add or update an incident in the output XML."""
    output_xml_file = settings.OUTPUT_XML_PATH
    try:
        if not isinstance(message_data, dict):
            logger.error(f"append_to_output_xml received non-dict: {type(message_data)}")
            return

        initialize_output_xml()
        
        tree = ET.parse(output_xml_file)
        root = tree.getroot()

        # Remove existing if present
        for existing in root.findall('.//message'):
            if existing.find('INCIDENT_NUMBER').text == message_data.get('INCIDENT_NUMBER'):
                root.remove(existing)

        message = ET.SubElement(root, "message")
        field_order = [
            'INCIDENT_NUMBER', 'INCIDENT_HEADING_EN', 'INCIDENT_HEADING_CN',
            'INCIDENT_DETAIL_EN', 'INCIDENT_DETAIL_CN',
            'LOCATION_EN', 'LOCATION_CN',
            'DISTRICT_EN', 'DISTRICT_CN',
            'DIRECTION_EN', 'DIRECTION_CN',
            'ANNOUNCEMENT_DATE',
            'INCIDENT_STATUS_EN', 'INCIDENT_STATUS_CN',
            'NEAR_LANDMARK_EN', 'NEAR_LANDMARK_CN',
            'BETWEEN_LANDMARK_EN', 'BETWEEN_LANDMARK_CN',
            'ID',
            'CONTENT_EN', 'CONTENT_CN',
            'LATITUDE', 'LONGITUDE'
        ]
        for key in field_order:
            elem = ET.SubElement(message, key)
            value = message_data.get(key)
            elem.text = str(value) if value is not None else ""

        with open(output_xml_file, 'w', encoding='utf-8') as f:
            f.write(pretty_print_xml(tree))
        logger.info(f"Updated output XML for incident: {message_data.get('INCIDENT_NUMBER')}")

    except Exception as e:
        logger.error(f"Error in append_to_output_xml: {e}")
