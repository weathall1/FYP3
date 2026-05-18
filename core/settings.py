import os
import logging
from pathlib import Path
from pydantic import BaseModel
from dotenv import load_dotenv

# Initialize logger manually here to avoid circular imports during startup validation
logger = logging.getLogger("FYP2")

load_dotenv()

class Settings(BaseModel):
    # App Settings
    APP_NAME: str = "FYP3 Traffic System (OpenRouter)"
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    
    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://postgres:123456@localhost:5432/testdb")
    
    # File Paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    DATA_DIR: Path = BASE_DIR / "data"
    LOG_DIR: Path = BASE_DIR / "logs"
    MODEL_PATH: str = "modules/predictor/traffic_model_final.pkl"
    TRAFFIC_JSON_PATH: Path = DATA_DIR / "group_data.json"
    LATEST_XML_PATH: Path = DATA_DIR / "trafficnews.xml"
    OUTPUT_XML_PATH: Path = DATA_DIR / "output_trafficnews.xml"
    CCTV_XML_PATH: Path = DATA_DIR / "Traffic_Camera_Locations_En.xml"
    
    # External URLs
    TRAFFIC_NEWS_URL: str = "https://www.td.gov.hk/en/special_news/trafficnews.xml"
    
    # Feature Toggles
    ENABLE_AI: bool = os.getenv("ENABLE_AI", "True").lower() == "true"

    # OpenRouter Settings (Universal Bridge)
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    OPENROUTER_BASE_URL: str = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    
    # Models via OpenRouter
    TEXT_MODEL: str = os.getenv("TEXT_MODEL", "deepseek/deepseek-chat") 
    VISION_MODEL: str = os.getenv("VISION_MODEL", "qwen/qwen-2-vl-72b-instruct") 

    # Geocoding & Utilities
    FETCH_INTERVAL_MINUTES: int = int(os.getenv("FETCH_INTERVAL_MINUTES", "1"))
    GEOAPIFY_API_KEY: str = os.getenv("GEOAPIFY_API_KEY", "")
    APIFY_API_TOKEN: str = os.getenv("APIFY_API_TOKEN", "")
    
    # Facebook Scraper
    FB_RESULTS_LIMIT: int = int(os.getenv("FB_RESULTS_LIMIT", "10"))
    FB_DATA_FILE: Path = DATA_DIR / "fb_data.json"
    FB_GROUP_URL: str = os.getenv("FB_GROUP_URL", "https://www.facebook.com/groups/479723452218194")
    TIMEZONE: str = os.getenv("TIMEZONE", "Asia/Hong_Kong")

    def validate_config(self):
        """Validate that all required environment variables are set correctly."""
        errors = []
        
        # 1. 檢查 API Keys
        keys_to_check = {
            "OPENROUTER_API_KEY": self.OPENROUTER_API_KEY,
            "GEOAPIFY_API_KEY": self.GEOAPIFY_API_KEY,
            "APIFY_API_TOKEN": self.APIFY_API_TOKEN
        }
        
        for name, value in keys_to_check.items():
            if not value or "your_actual_key" in value:
                errors.append(f"❌ {name} is not set or contains placeholder text.")
        
        # 2. 測試資料庫連線
        try:
            from sqlalchemy import create_engine
            engine = create_engine(self.DATABASE_URL)
            with engine.connect() as conn:
                pass
        except Exception as e:
            errors.append(f"❌ Database connection failed: {e}")

        # 輸出結果
        if errors:
            print("\n🚨 Configuration Validation FAILED:")
            for err in errors:
                print(err)
            print("-" * 30)
            return False
        
        print("✅ Configuration Validation Passed (DB connected and Keys present).")
        return True

settings = Settings()
