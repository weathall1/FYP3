import json
import logging
import base64
import requests
from typing import Optional, Dict, Any
from openai import OpenAI
from core.settings import settings
from core.logging import logger

class AIService:
    def __init__(self):
        self.enabled = settings.ENABLE_AI and bool(settings.OPENROUTER_API_KEY)
        self.client = None
        if self.enabled:
            try:
                self.client = OpenAI(
                    base_url=settings.OPENROUTER_BASE_URL,
                    api_key=settings.OPENROUTER_API_KEY,
                )
                logger.info(f"OpenRouter AIService initialized (Text: {settings.TEXT_MODEL}, Vision: {settings.VISION_MODEL})")
            except Exception as e:
                logger.error(f"Failed to initialize OpenRouter client: {e}")
                self.enabled = False

    def chat_completion(self, prompt: str, system_prompt: str = "You are a traffic expert.", json_mode: bool = False) -> Optional[str]:
        if not self.enabled or not self.client: return None
        try:
            response_format = {"type": "json_object"} if json_mode else None
            # 強制要求模型不要使用之前的上下文
            full_system_prompt = system_prompt + " Respond strictly based on the current user input. Do not use example data or previous session context."
            response = self.client.chat.completions.create(
                model=settings.TEXT_MODEL,
                messages=[
                    {"role": "system", "content": full_system_prompt},
                    {"role": "user", "content": prompt},
                ],
                response_format=response_format,
                temperature=0.3
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"OpenRouter Text Error: {e}")
            return None

    def analyze_image(self, image_url: str, prompt: str) -> Optional[str]:
        """Analyze image via OpenRouter Vision models."""
        if not self.enabled or not self.client: return "AI service disabled."
        try:
            # Fetch image and encode to base64
            img_res = requests.get(image_url, timeout=10)
            base64_image = base64.b64encode(img_res.content).decode('utf-8')
            
            response = self.client.chat.completions.create(
                model=settings.VISION_MODEL,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}
                            },
                        ],
                    }
                ],
                max_tokens=300
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"OpenRouter Vision Error: {e}")
            return None

    def analyze_traffic_text(self, text: str) -> Dict[str, Any]:
        """Structured extraction using DeepSeek via OpenRouter (Bilingual)."""
        prompt = (
            "【任務】從下方的貼文內容中提取交通資訊。\n"
            "【嚴格禁令】禁止幻想！禁止輸出無關的地點。如果貼文中沒提到的欄位，請填空字串 \"\"。\n"
            "【嚴重程度】必須選一：Minor, Moderate, Severe, Critical。\n"
            "\n"
            "【必須遵循的 JSON 結構】\n"
            "{\n"
            "  \"location_cn\": \"具體路段\",\n"
            "  \"location_en\": \"Road Name\",\n"
            "  \"direction_cn\": \"方向\",\n"
            "  \"direction_en\": \"Direction\",\n"
            "  \"near_landmark_cn\": \"地標\",\n"
            "  \"near_landmark_en\": \"Landmark\",\n"
            "  \"content_cn\": \"繁體中文摘要\",\n"
            "  \"content_en\": \"English Summary\",\n"
            "  \"severity\": \"Minor/Moderate/Severe/Critical\",\n"
            "  \"time_hint\": \"HH:MM or \"\"\n"
            "}\n"
            "\n"
            f"【貼文內容】\n{text}"
        )
        result = self.chat_completion(prompt, json_mode=True)
        try:
            return json.loads(result) if result else {}
        except:
            return {}

    def select_camera(self, event_info: str, cameras_info: str) -> Dict[str, Any]:
        """Select best camera for an event using AI with spatial reasoning."""
        prompt = (
            "你是一位專業的交通監控調度員，專長是透過『三點定位』（地點、方向、地標）挑選最適合的監控鏡頭。\n\n"
            f"【事件資訊】：\n{event_info}\n\n"
            f"【候選攝影機清單】：\n{cameras_info}\n\n"
            "請根據以下邏輯選擇一個最適合的攝影機 ID：\n"
            "1. 方向優先：如果事件提到『往九龍』，請優先選擇 Description 中包含『往九龍』或『Kowloon Bound』的鏡頭。\n"
            "2. 地標匹配：優先選擇 Description 中包含事件提到之地標或交叉路口的鏡頭。\n"
            "3. 距離與空間：利用 Easting/Northing 與 Distance 判斷空間上的接近程度。\n\n"
            "輸出格式為純 JSON：\n"
            "{\"selected_id\": \"攝影機ID\", \"reason\": \"簡短說明選擇理由\"}"
        )
        result = self.chat_completion(prompt, json_mode=True)
        try:
            return json.loads(result) if result else {"selected_id": None, "reason": "AI Error"}
        except:
            return {"selected_id": None, "reason": "JSON Parse Error"}

ai_service = AIService()
