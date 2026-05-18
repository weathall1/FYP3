from datetime import datetime
import pytz
from core.settings import settings
from core.logging import logger

def to_hkt(dt_input):
    """
    Convert various datetime inputs to Hong Kong Time (Asia/Hong_Kong).
    Supports: ISO strings, Unix timestamps, and naive/aware datetime objects.
    """
    if not dt_input:
        return datetime.now(pytz.timezone("Asia/Hong_Kong")).replace(tzinfo=None)

    hkt_tz = pytz.timezone("Asia/Hong_Kong")
    
    try:
        # Case 1: Unix Timestamp (int or float)
        if isinstance(dt_input, (int, float)):
            dt = datetime.fromtimestamp(dt_input, pytz.utc)
            return dt.astimezone(hkt_tz).replace(tzinfo=None)

        # Case 2: String
        if isinstance(dt_input, str):
            # Try dateutil if available for complex strings, otherwise fallback to basic formats
            try:
                from dateutil import parser
                dt = parser.parse(dt_input)
            except ImportError:
                # Basic ISO format handling
                if 'T' in dt_input:
                    # Replace Z with +00:00 for fromisoformat if needed
                    iso_str = dt_input.replace('Z', '+00:00')
                    dt = datetime.fromisoformat(iso_str)
                else:
                    # Common TD/DB format
                    dt = datetime.strptime(dt_input, "%Y-%m-%d %H:%M:%S")

            # Handle localization
            if dt.tzinfo is None:
                # If no timezone info, assume it's already HKT (common for TD data)
                dt = hkt_tz.localize(dt)
            
            return dt.astimezone(hkt_tz).replace(tzinfo=None)

        # Case 3: datetime object
        if isinstance(dt_input, datetime):
            if dt_input.tzinfo is None:
                dt_input = hkt_tz.localize(dt_input)
            return dt_input.astimezone(hkt_tz).replace(tzinfo=None)

    except Exception as e:
        logger.error(f"Error converting to HKT: {dt_input} -> {e}")
        return datetime.now(hkt_tz).replace(tzinfo=None)

    return dt_input

def combine_date_with_time_hint(base_dt: datetime, time_hint: str) -> datetime:
    """
    Combine the date from base_dt with a time string like '10:30' or '2:45pm'.
    """
    if not time_hint or not base_dt:
        return base_dt
    
    try:
        from dateutil import parser
        # 這裡 parser 會嘗試解析時間，並補上 base_dt 的日期
        hint_dt = parser.parse(time_hint, default=base_dt)
        # 確保年份、月份、日期維持原樣，只更新時間部分 (防止 parser 誤判跨日)
        return base_dt.replace(hour=hint_dt.hour, minute=hint_dt.minute, second=0, microsecond=0)
    except Exception as e:
        logger.warning(f"Failed to combine time hint '{time_hint}': {e}")
        return base_dt

def parse_datetime(date_str):
    """Legacy wrapper for backward compatibility."""
    return to_hkt(date_str)
