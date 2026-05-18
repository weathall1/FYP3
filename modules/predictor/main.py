import os
from pathlib import Path
import sys

from modules.predictor.data_parser import parse_xml
from modules.predictor.preprocessor import clean_time
from modules.predictor.model_utils import load_model, predict_time
from modules.predictor.predictor import FullPredictor
from core.settings import settings
from core.logging import logger

sys.modules['__main__'].FullPredictor = FullPredictor

def main():
    logger.info("=" * 80)
    logger.info("   HONG KONG TRAFFIC CLEARANCE TIME PREDICTION")
    logger.info("=" * 80)
    logger.info(f"XML File : {settings.LATEST_XML_PATH}")
    logger.info(f"Model    : {settings.MODEL_PATH}")
    logger.info("-" * 80)

    df = parse_xml(str(settings.LATEST_XML_PATH))
    if df.empty:
        logger.warning("No valid messages parsed from XML.")
        return

    df = clean_time(df)
    logger.info(f"Total messages parsed : {len(df)}")
    logger.info(f"Start incidents       : {df['is_start'].sum()}\n")

    # If MODEL_PATH is relative, it might need to be resolved against BASE_DIR
    model_path = settings.MODEL_PATH
    if not os.path.isabs(model_path):
        model_path = os.path.join(settings.BASE_DIR, model_path)

    model = load_model(str(model_path))
    if model is None:
        logger.error("Failed to load model.")
        return

    status, results = predict_time(model, df)

    if status == 1 and results:
        logger.info("=" * 80)
        logger.info("PREDICTION RESULTS")
        logger.info("=" * 80)
        for i, res in enumerate(results, 1):
            logger.info(f"\n{i}. Incident #{res['incident_number']}")
            logger.info(f"   Location          : {res['location']}")
            logger.info(f"   Type              : {res['incident_type'].replace('_', ' ').title()}")
            logger.info(f"   Traffic Density   : {res['traffic_density']}")
            logger.info(f"   Severity          : {res['severity']}")
            logger.info(f"   Reported          : {res['reporting_time'].strftime('%Y-%m-%d %H:%M:%S')}")
            logger.info(f"   Predicted Duration: {res['predicted_duration_minutes']:.1f} minutes")
            logger.info(f"   Expected Clear    : {res['predicted_clearance_time'].strftime('%Y-%m-%d %H:%M:%S')}")
            logger.info("-" * 70)
    else:
        logger.info("No start incidents to predict.")


if __name__ == "__main__":
    main()