import logging
from geopy.distance import great_circle
from core.logging import logger

def find_nearby_cameras(event_coords, cameras, max_nearby_distance_km):
    """
    精確尋找指定座標範圍內的 CCTV 鏡頭。
    使用 Haversine (Great Circle) 公式計算。
    """
    logger.info(f"正在搜尋座標 {event_coords} 附近 {max_nearby_distance_km} km 的鏡頭...")
    if not cameras:
        logger.warning("沒有可用的鏡頭清單")
        return []
    
    nearby = []
    for cam in cameras:
        try:
            cam_coords = (float(cam['lat']), float(cam['lon']))
            # 使用 geopy 計算大圓距離
            distance = great_circle(event_coords, cam_coords).km
            if distance <= max_nearby_distance_km:
                nearby.append({**cam, 'distance_km': distance})
        except (KeyError, ValueError, TypeError) as e:
            continue
            
    # 按距離排序，由近到遠
    nearby.sort(key=lambda x: x['distance_km'])
    
    if nearby:
        logger.info(f"成功找到 {len(nearby)} 個符合條件的鏡頭")
    else:
        logger.warning(f"在 {max_nearby_distance_km} km 範圍內找不到任何鏡頭")
        
    return nearby
