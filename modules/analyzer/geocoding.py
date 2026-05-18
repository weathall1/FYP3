import requests
from core.settings import settings
from core.logging import logger

def geocode_place(text: str, api_key: str = None):
    """
    Simple geocoding using Geoapify API.
    Returns latitude and longitude.
    """
    actual_key = api_key or settings.GEOAPIFY_API_KEY
    if not actual_key:
        logger.warning("GEOAPIFY_API_KEY not set, skipping geocoding.")
        return None, None

    # 加入香港地理圍欄過濾 (Rectangle for Hong Kong)
    # filter=rect:113.8,22.1,114.5,22.6
    # bias=proximity:22.3,114.1
    url = (
        f"https://api.geoapify.com/v1/geocode/search?text={text}"
        f"&filter=rect:113.833,22.153,114.441,22.562"
        f"&bias=proximity:22.3193,114.1694"
        f"&apiKey={actual_key}"
    )
    try:
        response = requests.get(url, timeout=5)
        response.raise_for_status()
        data = response.json()
        if data.get('features'):
            lon, lat = data['features'][0]['geometry']['coordinates']
            return lat, lon
    except Exception as e:
        logger.error(f"Geocoding error for '{text}': {e}")
    
    return None, None
