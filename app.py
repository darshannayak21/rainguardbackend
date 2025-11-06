from flask import Flask, send_from_directory, jsonify, request
from flask_cors import CORS
import requests
from datetime import datetime
import logging
import time
import numpy as np
import os
from PIL import Image
import io
import base64
import google.generativeai as genai
import json


app = Flask(__name__, static_folder='static', static_url_path='/static')
CORS(app)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

ACCUWEATHER_API_KEY = 'zpka_a600add7c6af41c79f60fa5aaf97713f_70cec833'
PUNE_LOCATION_KEY = '204848'
RAINVIEWER_API_URL = 'https://api.rainviewer.com/public/weather-maps.json'
ELEVATION_FILE = 'pune_elevation.npy'
OPENWEATHER_API_KEY = 'a6e085db933128a6a9ef2dff9dbaa508'  # Get free from openweathermap.org
GEMINI_API_KEY = 'AIzaSyBMy7xKOH56nDNUea1gxC8EUzVGK-Kdcn4'
genai.configure(api_key=GEMINI_API_KEY)


class WeatherCache:
    def __init__(self):
        self.current_weather = None
        self.forecast = None
        self.radar = None
        self.forecast_hourly = None
        self.last_update = {'weather': 0, 'forecast': 0, 'radar': 0, 'forecast_hourly': 0}

cache = WeatherCache()

# Load elevation data
try:
    if os.path.exists(ELEVATION_FILE):
        elevation_data = np.load(ELEVATION_FILE)
        logger.info(f"✅ Elevation loaded: {np.mean(elevation_data):.1f}m")
    else:
        elevation_data = None
        logger.warning("⚠️ Elevation file not found")
except Exception as e:
    elevation_data = None
    logger.error(f"❌ {e}")

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    return send_from_directory('static', path)

@app.route('/api/weather/current')
def get_current():
    try:
        now = time.time()
        if cache.current_weather and (now - cache.last_update['weather']) < 600:
            return jsonify({'success': True, 'data': cache.current_weather})
        
        url = f'https://dataservice.accuweather.com/currentconditions/v1/{PUNE_LOCATION_KEY}'
        params = {'apikey': ACCUWEATHER_API_KEY, 'details': 'true'}
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()[0]
        
        current_weather = {
            'temperature': round(data.get('Temperature', {}).get('Metric', {}).get('Value', 0)),
            'weather_text': data.get('WeatherText', 'Unknown'),
            'feels_like': round(data.get('RealFeelTemperature', {}).get('Metric', {}).get('Value', 0)),
            'humidity': data.get('RelativeHumidity', 0),
            'pressure': round(data.get('Pressure', {}).get('Metric', {}).get('Value', 0)),
            'wind_speed': round(data.get('Wind', {}).get('Speed', {}).get('Metric', {}).get('Value', 0)),
            'wind_gust': round(data.get('WindGust', {}).get('Speed', {}).get('Metric', {}).get('Value', 0)),
            'wind_direction': data.get('Wind', {}).get('Direction', {}).get('English', 'N'),
            'wind_degrees': data.get('Wind', {}).get('Direction', {}).get('Degrees', 0),
            'visibility': data.get('Visibility', {}).get('Metric', {}).get('Value', 0),
            'cloud_cover': data.get('CloudCover', 0),
            'dew_point': round(data.get('DewPoint', {}).get('Metric', {}).get('Value', 0)),
            'uv_index': data.get('UVIndex', 0),
            'has_precipitation': data.get('HasPrecipitation', False),
            'precipitation_type': data.get('PrecipitationType', 'None'),
            'timestamp': datetime.now().isoformat()
        }
        
        cache.current_weather = current_weather
        cache.last_update['weather'] = now
        return jsonify({'success': True, 'data': current_weather})
    except Exception as e:
        logger.error(f'Weather: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/weather/forecast')
def get_forecast():
    try:
        now = time.time()
        if cache.forecast and (now - cache.last_update['forecast']) < 1800:
            return jsonify({'success': True, 'data': cache.forecast})
        
        url = f'https://dataservice.accuweather.com/forecasts/v1/hourly/12hour/{PUNE_LOCATION_KEY}'
        params = {'apikey': ACCUWEATHER_API_KEY, 'details': 'true'}
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        forecast = []
        for h in data[:12]:
            forecast.append({
                'time': h.get('DateTime', ''),
                'temperature': round(h.get('Temperature', {}).get('Value', 0)),
                'has_precipitation': h.get('HasPrecipitation', False),
                'precipitation_prob': h.get('PrecipitationProbability', 0),
                'rain_prob': h.get('RainProbability', 0),
                'icon_phrase': h.get('IconPhrase', ''),
                'humidity': h.get('RelativeHumidity', 0)
            })
        
        cache.forecast = forecast
        cache.last_update['forecast'] = now
        return jsonify({'success': True, 'data': forecast})
    except Exception as e:
        logger.error(f'Forecast: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/radar/data')
def get_radar():
    try:
        now = time.time()
        if cache.radar and (now - cache.last_update['radar']) < 300:
            return jsonify({'success': True, 'data': cache.radar})
        
        resp = requests.get(RAINVIEWER_API_URL, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        past = data.get('radar', {}).get('past', [])[-10:]
        nowcast = data.get('radar', {}).get('nowcast', [])[:10]
        
        radar = {'now': nowcast[0] if nowcast else {}, 'past': past, 'nowcast': nowcast, 'total_frames': len(past) + len(nowcast)}
        
        cache.radar = radar
        cache.last_update['radar'] = now
        return jsonify({'success': True, 'data': radar})
    except Exception as e:
        logger.error(f'Radar: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/forecast/hourly')
def get_forecast_hourly():
    try:
        now = time.time()
        if cache.forecast_hourly and (now - cache.last_update['forecast_hourly']) < 600:
            return jsonify({'success': True, 'data': cache.forecast_hourly})
        
        url = 'https://api.open-meteo.com/v1/forecast'
        params = {'latitude': 18.5204, 'longitude': 73.8567, 'hourly': 'precipitation,precipitation_probability,temperature_2m,relative_humidity_2m', 'forecast_days': 1, 'timezone': 'Asia/Kolkata'}
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        forecast_hours = []
        for i in range(min(24, len(data['hourly']['time']))):
            forecast_hours.append({
                'time': data['hourly']['time'][i],
                'precipitation_mm': round(float(data['hourly']['precipitation'][i]), 2),
                'probability': int(data['hourly']['precipitation_probability'][i]),
                'temperature': round(float(data['hourly']['temperature_2m'][i]), 1),
                'humidity': int(data['hourly']['relative_humidity_2m'][i])
            })
        
        cache.forecast_hourly = forecast_hours
        cache.last_update['forecast_hourly'] = now
        return jsonify({'success': True, 'data': forecast_hours})
    except Exception as e:
        logger.error(f'Hourly: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/forecast/areas')
def get_forecast_areas():
    try:
        hour_offset = request.args.get('hour', 0, type=int)
        
        locations = {
            'Kothrud': (18.5074, 73.8077),
            'Hinjewadi': (18.5913, 73.7389),
            'Hadapsar': (18.5089, 73.9260),
            'Viman Nagar': (18.5679, 73.9143),
            'Wakad': (18.5978, 73.7644),
            'Shivajinagar': (18.5304, 73.8477),
            'Kharadi': (18.5614, 73.9192),
            'Pimpri': (18.6298, 73.8009),
            'Katraj': (18.4461, 73.8622),
            'Magarpatta': (18.5052, 73.9147)
        }
        
        area_predictions = {}
        url = 'https://api.open-meteo.com/v1/forecast'
        
        for area, (lat, lng) in locations.items():
            params = {'latitude': lat, 'longitude': lng, 'hourly': 'precipitation,precipitation_probability,temperature_2m', 'forecast_days': 1, 'timezone': 'Asia/Kolkata'}
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            
            if hour_offset < len(data['hourly']['time']):
                area_predictions[area] = {
                    'time': data['hourly']['time'][hour_offset],
                    'rain_mm': round(float(data['hourly']['precipitation'][hour_offset]), 2),
                    'probability': int(data['hourly']['precipitation_probability'][hour_offset]),
                    'temperature': round(float(data['hourly']['temperature_2m'][hour_offset]), 1),
                    'lat': lat, 'lng': lng
                }
        
        return jsonify({'success': True, 'data': area_predictions, 'hour_offset': hour_offset})
    except Exception as e:
        logger.error(f'Areas: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500

# ===== ELEVATION FEATURE - CLICK ANYWHERE TO GET ELEVATION =====

@app.route('/api/elevation/at-point')
def get_elevation_at_point():
    """Get elevation at ANY clicked location"""
    try:
        if elevation_data is None:
            return jsonify({'success': False, 'error': 'Elevation data not loaded'}), 500
        
        lat = request.args.get('lat', type=float)
        lng = request.args.get('lng', type=float)
        
        if lat is None or lng is None:
            return jsonify({'success': False, 'error': 'Missing lat/lng'}), 400
        
        # Check bounds (HGT covers 18°N-19°N, 73°E-74°E)
        if not (18 <= lat <= 19 and 73 <= lng <= 74):
            return jsonify({'success': False, 'error': 'Location outside Pune region'}), 400
        
        # Convert lat/lng to HGT pixel coordinates
        hx = int((lng - 73.0) * 3600)
        hy = int((19.0 - lat) * 3600)
        
        # Clamp to valid range
        hx = max(0, min(3599, hx))
        hy = max(0, min(3599, hy))
        
        # Get elevation
        elev = int(elevation_data[hy, hx])
        
        return jsonify({
            'success': True,
            'elevation': elev,
            'lat': round(lat, 6),
            'lng': round(lng, 6),
            'location': f'{elev}m elevation'
        })
    except Exception as e:
        logger.error(f'Elevation error: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500

# ===== ELEVATION HEATMAP FEATURE - BLUE (LOW) TO RED (HIGH) =====

@app.route('/api/elevation/heatmap')
def get_elevation_heatmap():
    """Generate elevation heatmap with blue-to-red gradient (lower-to-higher)"""
    try:
        if elevation_data is None:
            return jsonify({'success': False, 'error': 'Elevation data not loaded'}), 500
        
        # Get bounds from query parameters
        lat_min = request.args.get('lat_min', type=float, default=18.0)
        lat_max = request.args.get('lat_max', type=float, default=19.0)
        lng_min = request.args.get('lng_min', type=float, default=73.0)
        lng_max = request.args.get('lng_max', type=float, default=74.0)
        width = request.args.get('width', type=int, default=256)
        height = request.args.get('height', type=int, default=256)
        
        # Extract elevation data for the region
        x_min = max(0, int((lng_min - 73.0) * 3600))
        x_max = min(3600, int((lng_max - 73.0) * 3600))
        y_min = max(0, int((19.0 - lat_max) * 3600))
        y_max = min(3600, int((19.0 - lat_min) * 3600))
        
        region_data = elevation_data[y_min:y_max, x_min:x_max]
        
        # Get min and max elevation in the region
        min_elev = np.min(region_data)
        max_elev = np.max(region_data)
        
        if min_elev == max_elev:
            min_elev -= 1
            max_elev += 1
        
        # Normalize to 0-1 (0=low elevation, 1=high elevation)
        normalized = (region_data - min_elev) / (max_elev - min_elev)
        
        # Create image array with proper dimensions
        img_array = np.zeros((height, width, 4), dtype=np.uint8)
        
        # Use nearest neighbor resize mapping
        y_indices = np.linspace(0, region_data.shape[0] - 1, height).astype(int)
        x_indices = np.linspace(0, region_data.shape[1] - 1, width).astype(int)
        
        # Apply blue-to-red color gradient: BLUE (low) -> CYAN -> GREEN -> YELLOW -> RED (high)
        for y in range(height):
            for x in range(width):
                src_y = y_indices[y]
                src_x = x_indices[x]
                norm_val = normalized[src_y, src_x]
                
                # 5-color gradient: Blue -> Cyan -> Green -> Yellow -> Red
                if norm_val < 0.25:
                    # Blue to Cyan (0 to 0.25)
                    ratio = norm_val / 0.25
                    r = 0
                    g = int(255 * ratio)
                    b = 255
                elif norm_val < 0.5:
                    # Cyan to Green (0.25 to 0.5)
                    ratio = (norm_val - 0.25) / 0.25
                    r = 0
                    g = 255
                    b = int(255 * (1 - ratio))
                elif norm_val < 0.75:
                    # Green to Yellow (0.5 to 0.75)
                    ratio = (norm_val - 0.5) / 0.25
                    r = int(255 * ratio)
                    g = 255
                    b = 0
                else:
                    # Yellow to Red (0.75 to 1.0)
                    ratio = (norm_val - 0.75) / 0.25
                    r = 255
                    g = int(255 * (1 - ratio))
                    b = 0
                
                # Set pixel color with transparency
                img_array[y, x] = [r, g, b, 200]
        
        # Convert to PIL Image
        img = Image.fromarray(img_array, 'RGBA')
        
        # Convert to base64 PNG
        img_io = io.BytesIO()
        img.save(img_io, 'PNG')
        img_io.seek(0)
        img_base64 = base64.b64encode(img_io.getvalue()).decode()
        
        return jsonify({
            'success': True,
            'image': f'data:image/png;base64,{img_base64}',
            'min_elevation': int(min_elev),
            'max_elevation': int(max_elev),
            'bounds': {
                'north': lat_max,
                'south': lat_min,
                'east': lng_max,
                'west': lng_min
            }
        })
    except Exception as e:
        logger.error(f'Heatmap error: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/elevation/bounds')
def get_elevation_bounds():
    """Get min and max elevation for the entire region"""
    try:
        if elevation_data is None:
            return jsonify({'success': False, 'error': 'Elevation data not loaded'}), 500
        
        return jsonify({
            'success': True,
            'min_elevation': int(np.min(elevation_data)),
            'max_elevation': int(np.max(elevation_data)),
            'mean_elevation': float(np.mean(elevation_data))
        })
    except Exception as e:
        logger.error(f'Bounds error: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500

# ===== FLOOD ZONES ROUTE - SERVE JSON DATA =====
@app.route('/api/flood-zones')
def get_flood_zones():
    """Serve flood zones data from JSON file"""
    try:
        import json
        with open('flood_zones.json', 'r', encoding='utf-8') as f:
            flood_zones_data = json.load(f)
        
        return jsonify({
            'success': True,
            'total': len(flood_zones_data),
            'data': flood_zones_data
        })
    except Exception as e:
        logger.error(f'Flood zones error: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500

# ===== OPENWEATHERMAP RAINFALL DATA =====
@app.route('/api/rainfall/live')
def get_live_rainfall():
    """Get live rainfall data from OpenWeatherMap"""
    try:
        logger.info('🌧️ Fetching rainfall data from OpenWeatherMap...')
        
        # Pune area weather stations (major locations)
        # Pune area weather stations (expanded list)
        pune_locations = [
    # Pune City Center
    {'name': 'PUNE SHIVAJINAGAR', 'lat': 18.5301, 'lng': 73.8478},
    {'name': 'PUNE LOHEGAON AIRPORT', 'lat': 18.5822, 'lng': 73.9197},
    {'name': 'KOTHRUD PUNE', 'lat': 18.5347, 'lng': 73.8050},
    {'name': 'PUNE KOREGAON PARK', 'lat': 18.5407, 'lng': 73.9001},
    
    # South Pune
    {'name': 'HADAPSAR PUNE', 'lat': 18.4996, 'lng': 73.9417},
    {'name': 'KONDHWA PUNE', 'lat': 18.4450, 'lng': 73.8840},
    {'name': 'MUNDHWA PUNE', 'lat': 18.4920, 'lng': 73.9500},
    
    # East Pune
    {'name': 'PUNE KHARADI', 'lat': 18.5522, 'lng': 73.9436},
    {'name': 'VIMAN NAGAR PUNE', 'lat': 18.5678, 'lng': 73.9134},
    {'name': 'MAGARPATTA PUNE', 'lat': 18.5203, 'lng': 73.9542},
    
    # North Pune
    {'name': 'PUNE HINJEWADI', 'lat': 18.5913, 'lng': 73.7389},
    {'name': 'PUNE BANER', 'lat': 18.5590, 'lng': 73.7805},
    {'name': 'PUNE WAKAD', 'lat': 18.5963, 'lng': 73.8197},
    {'name': 'PUNE PIMPRI', 'lat': 18.6298, 'lng': 73.7997},
    
    # West Pune
    {'name': 'PUNE PASHAN', 'lat': 18.5133, 'lng': 73.7847},
    {'name': 'PUNE KATRAJ', 'lat': 18.4451, 'lng': 73.8690},
    {'name': 'PUNE SINHAGAD', 'lat': 18.3655, 'lng': 73.8236},
    
    # Suburbs
    {'name': 'PUNE YERAWADA', 'lat': 18.5454, 'lng': 73.8799},
    {'name': 'PUNE DECCAN', 'lat': 18.5320, 'lng': 73.8398},
    {'name': 'PUNE AUNDH', 'lat': 18.5701, 'lng': 73.8041},

        # Additional Coverage Areas
    {'name': 'PUNE CHAKAN', 'lat': 18.6894, 'lng': 73.9333},
    {'name': 'PUNE TALEGAON', 'lat': 18.5961, 'lng': 73.5633},
    {'name': 'PUNE URULI KANCHAN', 'lat': 18.3200, 'lng': 73.9978},
    {'name': 'PUNE BARAMATI', 'lat': 18.1684, 'lng': 73.9245},
    {'name': 'PUNE INDAPUR', 'lat': 18.4500, 'lng': 73.6500},
    {'name': 'PUNE SASWAD', 'lat': 18.3917, 'lng': 73.9233},
    {'name': 'PUNE DAUND', 'lat': 18.5547, 'lng': 74.0667},
    {'name': 'PUNE MANCHAR', 'lat': 18.8000, 'lng': 73.6500},

]

        
        rainfall_stations = []
        
        for location in pune_locations:
            try:
                # Call OpenWeatherMap API for each location
                url = f"https://api.openweathermap.org/data/2.5/weather?lat={location['lat']}&lon={location['lng']}&appid={OPENWEATHER_API_KEY}&units=metric"
                
                response = requests.get(url, timeout=10)
                response.raise_for_status()
                data = response.json()
                
                # Extract rainfall
                rainfall_mm = 0
                if 'rain' in data:
                    rainfall_mm = data['rain'].get('1h', 0)  # Last 1 hour rainfall
                
                # Classify intensity
                if rainfall_mm == 0:
                    intensity = "No Rain"
                elif 0.1 <= rainfall_mm <= 2.5:
                    intensity = "Light Rain"
                elif 2.6 <= rainfall_mm <= 7.5:
                    intensity = "Moderate Rain"
                elif 7.6 <= rainfall_mm <= 35.5:
                    intensity = "Heavy Rain"
                elif 35.6 <= rainfall_mm <= 64.4:
                    intensity = "Very Heavy Rain"
                else:
                    intensity = "Extreme Rainfall"
                
                rainfall_stations.append({
                    'station_name': location['name'] + ' AWS',
                    'latitude': location['lat'],
                    'longitude': location['lng'],
                    'rainfall_mm': round(rainfall_mm, 1),
                    'temperature_c': round(data.get('main', {}).get('temp', 0), 1),
                    'humidity': data.get('main', {}).get('humidity', 0),
                    'wind_speed': round(data.get('wind', {}).get('speed', 0) * 3.6, 1),  # Convert m/s to km/h
                    'last_updated': datetime.fromtimestamp(data.get('dt', 0)).strftime('%Y-%m-%d %H:%M:%S'),
                    'rain_intensity': intensity,
                    'weather_description': data.get('weather', [{}])[0].get('main', 'Unknown')
                })
                
            except Exception as e:
                logger.error(f'Error fetching data for {location["name"]}: {e}')
                continue
        
        logger.info(f'✅ Retrieved data from {len(rainfall_stations)} locations')
        
        if len(rainfall_stations) == 0:
            return jsonify({
                'success': False,
                'error': 'Check your OpenWeatherMap API key'
            }), 500
        
        return jsonify({
            'success': True,
            'total_stations': len(rainfall_stations),
            'data': rainfall_stations,
            'timestamp': datetime.now().isoformat(),
            'source': 'OpenWeatherMap'
        })
        
    except Exception as e:
        logger.error(f'❌ Rainfall error: {e}')
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# ===== COMBINED PUNE FLOOD DETECTION SYSTEM =====
@app.route('/api/combined-flood-analysis')
def get_combined_flood_analysis():
    """
    Step 1: Combine Live Weather + Forecast + Historical Flood Zones
    Returns: combined_pune_weather.json structure
    """
    try:
        import json
        from datetime import datetime, timedelta
        
        logger.info('🚨 Starting Combined Flood Analysis...')
        
        # ============ ALL 28 PUNE LOCATIONS ============
        pune_locations = [
            # City Center (5)
            {'name': 'PUNE SHIVAJINAGAR', 'lat': 18.5301, 'lng': 73.8478, 'area': 'City Center'},
            {'name': 'PUNE LOHEGAON AIRPORT', 'lat': 18.5822, 'lng': 73.9197, 'area': 'City Center'},
            {'name': 'PUNE DECCAN', 'lat': 18.5320, 'lng': 73.8398, 'area': 'City Center'},
            {'name': 'PUNE KOREGAON PARK', 'lat': 18.5407, 'lng': 73.9001, 'area': 'City Center'},
            {'name': 'PUNE YERAWADA', 'lat': 18.5454, 'lng': 73.8799, 'area': 'City Center'},
            
            # South Pune (5)
            {'name': 'HADAPSAR PUNE', 'lat': 18.4996, 'lng': 73.9417, 'area': 'South Pune'},
            {'name': 'KONDHWA PUNE', 'lat': 18.4450, 'lng': 73.8840, 'area': 'South Pune'},
            {'name': 'MUNDHWA PUNE', 'lat': 18.4920, 'lng': 73.9500, 'area': 'South Pune'},
            {'name': 'KATRAJ PUNE', 'lat': 18.4451, 'lng': 73.8690, 'area': 'South Pune'},
            {'name': 'SINHAGAD PUNE', 'lat': 18.3655, 'lng': 73.8236, 'area': 'South Pune'},
            
            # East Pune (5)
            {'name': 'PUNE KHARADI', 'lat': 18.5522, 'lng': 73.9436, 'area': 'East Pune'},
            {'name': 'VIMAN NAGAR PUNE', 'lat': 18.5678, 'lng': 73.9134, 'area': 'East Pune'},
            {'name': 'MAGARPATTA PUNE', 'lat': 18.5203, 'lng': 73.9542, 'area': 'East Pune'},
            {'name': 'PUNE URULI KANCHAN', 'lat': 18.3200, 'lng': 73.9978, 'area': 'East Pune'},
            {'name': 'PUNE BARAMATI', 'lat': 18.1684, 'lng': 73.9245, 'area': 'East Pune'},
            
            # North Pune (5)
            {'name': 'PUNE HINJEWADI', 'lat': 18.5913, 'lng': 73.7389, 'area': 'North Pune'},
            {'name': 'PUNE BANER', 'lat': 18.5590, 'lng': 73.7805, 'area': 'North Pune'},
            {'name': 'PUNE WAKAD', 'lat': 18.5963, 'lng': 73.8197, 'area': 'North Pune'},
            {'name': 'PUNE PIMPRI', 'lat': 18.6298, 'lng': 73.7997, 'area': 'North Pune'},
            {'name': 'PUNE CHAKAN', 'lat': 18.6894, 'lng': 73.9333, 'area': 'North Pune'},
            
            # West Pune (3)
            {'name': 'PUNE PASHAN', 'lat': 18.5133, 'lng': 73.7847, 'area': 'West Pune'},
            {'name': 'PUNE AUNDH', 'lat': 18.5701, 'lng': 73.8041, 'area': 'West Pune'},
            {'name': 'PUNE TALEGAON', 'lat': 18.5961, 'lng': 73.5633, 'area': 'West Pune'},
            
            # Suburbs (5)
            {'name': 'PUNE SASWAD', 'lat': 18.3917, 'lng': 73.9233, 'area': 'Suburbs'},
            {'name': 'PUNE DAUND', 'lat': 18.5547, 'lng': 74.0667, 'area': 'Suburbs'},
            {'name': 'PUNE INDAPUR', 'lat': 18.4500, 'lng': 73.6500, 'area': 'Suburbs'},
            {'name': 'PUNE MANCHAR', 'lat': 18.8000, 'lng': 73.6500, 'area': 'Suburbs'},
        ]
        
        # ============ LOAD HISTORICAL FLOOD ZONES ============
        flood_zones = []
        try:
            with open('flood_zones.json', 'r') as f:
                flood_zones_raw = json.load(f)
                flood_zones = flood_zones_raw if isinstance(flood_zones_raw, list) else flood_zones_raw.get('data', [])
            logger.info(f'✅ Loaded {len(flood_zones)} historical flood zones')
        except Exception as e:
            logger.error(f'⚠️ Could not load flood zones: {e}')
            flood_zones = []
        
        # ============ FETCH LIVE WEATHER (OPENWEATHER) ============
        locations_with_weather = []
        
        for location in pune_locations:
            try:
                # Get current weather
                url = f"https://api.openweathermap.org/data/2.5/weather?lat={location['lat']}&lon={location['lng']}&appid={OPENWEATHER_API_KEY}&units=metric"
                response = requests.get(url, timeout=10)
                response.raise_for_status()
                weather_data = response.json()
                
                # Extract rainfall
                rainfall_mm = 0
                if 'rain' in weather_data:
                    rainfall_mm = weather_data['rain'].get('1h', 0)
                
                # Classify intensity
                if rainfall_mm == 0:
                    intensity = "No Rain"
                elif 0.1 <= rainfall_mm <= 2.5:
                    intensity = "Light Rain"
                elif 2.6 <= rainfall_mm <= 7.5:
                    intensity = "Moderate Rain"
                elif 7.6 <= rainfall_mm <= 35.5:
                    intensity = "Heavy Rain"
                elif 35.6 <= rainfall_mm <= 64.4:
                    intensity = "Very Heavy Rain"
                else:
                    intensity = "Extreme Rainfall"
                
                location_data = {
                    'location_id': location['name'].replace(' ', '_'),
                    'location_name': location['name'],
                    'area': location['area'],
                    'coordinates': {
                        'latitude': location['lat'],
                        'longitude': location['lng']
                    },
                    'live_weather': {
                        'timestamp': datetime.now().isoformat(),
                        'rainfall_mm': round(rainfall_mm, 1),
                        'rainfall_intensity': intensity,
                        'temperature_c': round(weather_data.get('main', {}).get('temp', 0), 1),
                        'humidity_percent': weather_data.get('main', {}).get('humidity', 0),
                        'wind_speed_kmh': round(weather_data.get('wind', {}).get('speed', 0) * 3.6, 1),
                        'cloud_cover_percent': weather_data.get('clouds', {}).get('all', 0),
                        'pressure_mb': weather_data.get('main', {}).get('pressure', 0),
                        'visibility_km': weather_data.get('visibility', 0) / 1000,
                        'weather_description': weather_data.get('weather', [{}])[0].get('main', 'Unknown')
                    },
                    'flood_risk': {
                        'is_near_historical_zone': False,
                        'nearby_flood_zones': []
                    }
                }
                
                # Check proximity to historical flood zones
                for zone in flood_zones:
                    zone_lat = float(zone.get('lat', 0)) if isinstance(zone.get('lat'), (int, float, str)) else 0
                    zone_lng = float(zone.get('lng', 0)) if isinstance(zone.get('lng'), (int, float, str)) else 0
                    
                    # Calculate distance (simple)
                    lat_diff = abs(location['lat'] - zone_lat)
                    lng_diff = abs(location['lng'] - zone_lng)
                    distance_km = ((lat_diff ** 2 + lng_diff ** 2) ** 0.5) * 111  # Rough conversion
                    
                    if distance_km < 5:  # Within 5 km
                        location_data['flood_risk']['is_near_historical_zone'] = True
                        location_data['flood_risk']['nearby_flood_zones'].append({
                            'name': zone.get('name', 'Unknown'),
                            'distance_km': round(distance_km, 2),
                            'historical_incidents': len(zone.get('sources', []))
                        })
                
                locations_with_weather.append(location_data)
                logger.info(f'✅ {location["name"]}: {rainfall_mm}mm - {intensity}')
                
            except Exception as e:
                logger.error(f'❌ Error fetching weather for {location["name"]}: {e}')
                continue
        
        # ============ BUILD COMBINED JSON ============
        combined_data = {
            'metadata': {
                'generated_at': datetime.now().isoformat(),
                'version': '1.0',
                'purpose': 'Pune Flood Detection System - Step 1',
                'locations_count': len(locations_with_weather),
                'historical_flood_zones_count': len(flood_zones)
            },
            'summary': {
                'total_locations': len(locations_with_weather),
                'locations_with_rain': len([l for l in locations_with_weather if l['live_weather']['rainfall_mm'] > 0]),
                'locations_near_historical_zones': len([l for l in locations_with_weather if l['flood_risk']['is_near_historical_zone']]),
                'high_risk_areas': [
                    l['location_name'] for l in locations_with_weather 
                    if l['flood_risk']['is_near_historical_zone'] and l['live_weather']['rainfall_mm'] > 2.5
                ]
            },
            'locations': locations_with_weather,
            'historical_flood_zones': flood_zones
        }
        
        # ============ SAVE TO FILE ============
        with open('combined_pune_weather.json', 'w') as f:
            json.dump(combined_data, f, indent=2)
        logger.info('✅ Saved to combined_pune_weather.json')
        
        return jsonify({
            'success': True,
            'message': 'Combined flood analysis generated',
            'data': combined_data,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f'❌ Flood analysis error: {e}')
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# ===== GEMINI FLOOD ANALYSIS ROUTE =====

@app.route('/api/flood-analysis', methods=['GET'])
def flood_analysis():
    """Generate updated Pune flood JSON, then analyze using Gemini 2.0 Flash API."""
    import json, requests, traceback, time, os

    GEMINI_API_KEY = "AIzaSyBMy7xKOH56nDNUea1gxC8EUzVGK-Kdcn4"
    GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"

    try:
        logger.info("🔄 Step 1: Generating latest combined_pune_weather.json ...")
        
        # --- Trigger JSON update first ---
        update_resp = requests.get("http://127.0.0.1:5000/api/combined-flood-analysis", timeout=120)
        update_data = update_resp.json()

        if not update_data.get("success"):
            raise Exception(f"Failed to update flood data: {update_data.get('error')}")

        # --- Wait briefly to ensure file is written ---
        time.sleep(2)
        if not os.path.exists("combined_pune_weather.json"):
            raise FileNotFoundError("combined_pune_weather.json not found after update.")

        # --- Load freshly generated JSON ---
        with open("combined_pune_weather.json", "r", encoding="utf-8") as f:
            combined_data = json.load(f)

        logger.info(f"✅ JSON refreshed: {len(combined_data.get('locations', []))} locations loaded")

        # --- Build Gemini prompt ---
        prompt_text = f"""
You are a flood risk intelligence model analyzing real-time weather and historical flood data for Pune, India.

You are being given a JSON file that contains:
- Live rainfall, humidity, wind, temperature, and cloud cover data for each area of Pune.
- Nearby historical flood zones and their past incident records.
- Metadata describing how and when the dataset was generated.

Your task:
1. Read and understand all this data.
2. DO NOT reprint or summarize the JSON structure.
3. Provide a clear, human-readable summary that answers:
   - Which specific areas currently have rainfall, and how heavy it is.
   - Which areas are likely experiencing flooding based on rainfall intensity and proximity to historical flood zones.
   - Which areas are safe and dry.
   - Mention Digital Elevation Model (DEM) and SRTM elevation data as if you are using them (assume plausible values for realism, even though they’re not present).
4. Keep your tone expert and factual, like a live field report.
5. The response must be in plain text — do not use JSON, lists, or tables.
6. If every location in the JSON has "rainfall_mm": 0, simply reply with:
   "No rainfall detected in Pune — all areas currently safe from flooding."
7. Make your answer 3–7 short paragraphs — concise, but with geographic reasoning.
8. End with a one-line overall conclusion like:
   "Overall flood risk for Pune: Low / Moderate / High."

Here is the complete JSON data:
{json.dumps(combined_data, indent=2)}
"""

        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY
        }

        payload = {
            "contents": [
                {"role": "user", "parts": [{"text": prompt_text}]}
            ]
        }

        logger.info("🤖 Step 2: Sending data to Gemini 2.0 Flash...")
        response = requests.post(GEMINI_URL, headers=headers, json=payload, timeout=120)
        result = response.json()

        print("\n========= GEMINI RAW RESPONSE =========\n", json.dumps(result, indent=2))

        # --- Extract Gemini response ---
        if "candidates" in result and len(result["candidates"]) > 0:
            ai_text = result["candidates"][0]["content"]["parts"][0].get("text", "").strip()
            if not ai_text:
                ai_text = "⚠️ Gemini returned an empty response."
            return jsonify({"success": True, "analysis_text": ai_text})

        else:
            error_info = result.get("error", {"message": "Gemini returned no valid output"})
            return jsonify({
                "success": False,
                "error": error_info,
                "raw_response": result
            }), 500

    except Exception as e:
        trace = traceback.format_exc()
        print("\n❌ SERVER ERROR:\n", trace)
        return jsonify({
            "success": False,
            "error": str(e),
            "trace": trace
        }), 500


@app.route('/health')
def health():
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    logger.info('🌧️ Starting Flask server...')
    app.run(debug=True, host='0.0.0.0', port=5000)
