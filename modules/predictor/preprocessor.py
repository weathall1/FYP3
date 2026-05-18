import pandas as pd
import re
import numpy as np
import category_encoders as ce
import requests
from core.settings import settings
from core.logging import logger

# GEMINI REMOVED - FYP3 CLEAN BOOT
model = None

def get_severity_from_keywords(eng_text):
    if not eng_text or str(eng_text).strip() == "":
        return 2
    
    text = eng_text.lower()
    if 'all lanes' in text or 'whole carriageway' in text or 'serious' in text:
        return 4
    if 'two lanes' in text or 'some lanes' in text:
        return 3
    if 'one lane' in text or 'slow lane' in text or 'part of' in text:
        return 2
    return 1

def add_weather_from_api_local(df):
    """Fetch latest rainfall and use simple matching for weather station"""
    logger.info("Fetching latest hourly rainfall from HKO API (Local Matching)...")

    try:
        url = "https://data.weather.gov.hk/weatherAPI/opendata/hourlyRainfall.php?lang=en"
        response = requests.get(url, timeout=15)
        data = response.json()

        rainfall_dict = {}
        for station in data.get("hourlyRainfall", []):
            station_name = station.get("automaticWeatherStation", "").strip()
            value = float(station.get("value", 0))
            rainfall_dict[station_name.lower()] = value

        logger.info(f"Fetched rainfall from {len(rainfall_dict)} stations.")

        def get_weather_numeric(row):
            location_text = f"{row.get('location', '')} {row.get('eng_text', '')}".lower()
            
            # Simple keyword matching for station names
            matched_station = None
            for station in rainfall_dict.keys():
                if station in location_text:
                    matched_station = station
                    break
            
            if matched_station:
                rainfall_value = rainfall_dict[matched_station]
                weather_numeric = 2 if rainfall_value > 0 else 1
                return weather_numeric
            
            return 1 # Default Normal

        df['weather_numeric'] = df.apply(get_weather_numeric, axis=1)
        df['weather'] = df['weather_numeric'].map({1: 'normal', 2: 'rainy'})

    except Exception as e:
        logger.error(f"Weather API error: {e} → All set to Normal")
        df['weather_numeric'] = 1
        df['weather'] = 'normal'

    return df


def enhance_features(df):
    df = df.copy()

    logger.info("Starting feature engineering (Clean Mode)...")

    # Time features
    if 'time' in df.columns:
        df['hour'] = df['time'].dt.hour
        df['day_of_week'] = df['time'].dt.dayofweek
        df['is_weekend'] = df['day_of_week'].isin([5, 6]).astype(int)
        df['is_peak_hour'] = df['hour'].isin([7, 8, 9, 17, 18, 19]).astype(int)
        df['is_night'] = df['hour'].isin([22, 23, 0, 1, 2, 3, 4, 5]).astype(int)
        df['season'] = ((df['time'].dt.month % 12 + 3) // 3).astype(int)

    # Text features
    text_lower = df['eng_text'].str.lower().fillna('')

    df['is_emergency_repair'] = text_lower.str.contains('emergency|urgent', na=False).astype(int)
    df['heavy_vehicle'] = text_lower.str.contains('heavy traffic', na=False).astype(int) + 1
    df['number_of_lanes_closed'] = df['eng_text'].apply(count_lanes_closed)

    df['road_type'] = df['location'].apply(extract_road_type)
    df['direction_type'] = df.apply(extract_direction, axis=1)
    df['location_direction'] = df.apply(
        lambda row: extract_bound_nearby(row['eng_text'], row['location']), axis=1
    )

    # Severity using Local Keywords
    df['severity_numeric'] = df['eng_text'].apply(get_severity_from_keywords)

    # Weather using HKO API + Local Matching
    df = add_weather_from_api_local(df)

    # Other numeric features
    if 'traffic_density' not in df.columns:
        df['traffic_density'] = 'Medium'
    
    df['traffic_density_numeric'] = df['traffic_density'].map({
        'Low': 1, 'Medium': 2, 'High': 3
    }).fillna(2).astype(int)

    if 'incident_type' not in df.columns:
        df['incident_type'] = 'road_incidents_and_hazards'

    df['incident_type_numeric'] = df['incident_type'].map({
        'road_and_infrastructure_maintenance': 1,
        'road_incidents_and_hazards': 2,
        'environmental_and_safety_incidents': 3
    }).fillna(2).astype(int)

    df['is_tunnel'] = df['location'].str.contains('tunnel', case=False, na=False).astype(int)
    df['peak_and_major_road'] = (df['is_peak_hour'] * (df['road_type'] == 'major').astype(int)).astype(int)

    logger.info("Feature engineering completed.")
    return df

def clean_time(df):
    df = df.copy()
    df['time'] = pd.to_datetime(df['time'], format='%Y-%m-%dT%H:%M:%S', errors='coerce')
    # If any NaT after conversion, fill with current time to avoid dropping
    df.loc[df['time'].isna(), 'time'] = pd.Timestamp.now()
    return df

# Helper functions
def extract_road_type(location):
    loc = str(location).lower()
    if any(x in loc for x in ['tunnel', 'bridge', 'highway', 'expressway', 'bypass']):
        return 'major'
    elif any(x in loc for x in ['road', 'street']):
        return 'local'
    return 'other'


def extract_direction(row):
    text = f"{str(row.get('location', ''))} {str(row.get('eng_text', ''))}".lower()
    if re.search(r'\bboth\s+(bounds?|directions?|ways?)\b', text):
        return 'both_ways'
    elif re.search(r'\b(north|south|east|west|bound|inbound|outbound|towards|to)\b', text):
        return 'one_way'
    return 'unknown'


def count_lanes_closed(text):
    text = str(text).lower()
    if 'all lanes' in text or 'whole carriageway' in text:
        return 4
    elif any(x in text for x in ['single lane', 'one lane', 'slow lane']):
        return 1
    elif any(x in text for x in ['three lanes', '3 lanes']):
        return 3
    elif 'two lanes' in text or 'part of the lanes' in text:
        return 2
    return 0


def extract_bound_nearby(text, location):
    text_lower = str(text).lower()
    loc = str(location).strip()
    near = re.search(r'near\s+([^.,;]+)', text_lower)
    if near:
        return f"{loc} near {near.group(1).strip()}"
    between = re.search(r'between\s+([^and]+?)\s+and\s+([^.,;]+)', text_lower)
    if between:
        return f"{loc} between {between.group(1).strip()} and {between.group(2).strip()}"
    return loc
