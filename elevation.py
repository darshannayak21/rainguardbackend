import numpy as np
import os

class ElevationProcessor:
    def __init__(self, file_path):
        """Load elevation data from .npy file (pre-converted from HGT)"""
        
        if file_path.endswith('.npy'):
            # Load from numpy file (fast!)
            self.elevation_data = np.load(file_path)
            print(f"✅ Loaded NPY file: {file_path}")
        elif file_path.endswith('.hgt'):
            # Load directly from HGT
            self.elevation_data = self._load_hgt(file_path)
            print(f"✅ Loaded HGT file: {file_path}")
        else:
            raise ValueError(f"Unsupported file format: {file_path}")
        
        if self.elevation_data is not None:
            self.mean_elevation = float(np.mean(self.elevation_data))
            print(f"   Mean elevation: {self.mean_elevation:.1f}m")
        else:
            self.mean_elevation = 550
    
    def _load_hgt(self, hgt_file):
        """Load HGT file directly"""
        import struct
        try:
            with open(hgt_file, 'rb') as f:
                data = f.read()
            
            num_samples = 3601
            values = struct.unpack(f'>{num_samples*num_samples}h', data)
            return np.array(values).reshape((num_samples, num_samples))
        except Exception as e:
            print(f"❌ Error loading HGT: {e}")
            return None
    
    def get_elevation_at_coord(self, lat, lng):
        """Get elevation at specific lat/lng"""
        if self.elevation_data is None:
            return None
        
        # N18E073.hgt covers: 18°N-19°N, 73°E-74°E
        x = int((lng - 73) * 3600)
        y = int((19 - lat) * 3600)
        
        if 0 <= x < 3601 and 0 <= y < 3601:
            return int(self.elevation_data[y, x])
        return None
    
    def get_elevation_percentile(self, lat, lng):
        """Get elevation percentile (0-100)"""
        elev = self.get_elevation_at_coord(lat, lng)
        if elev is None:
            return 50
        
        percentile = (np.sum(self.elevation_data < elev) / self.elevation_data.size) * 100
        return percentile
    
    def calculate_slope(self, lat, lng):
        """Calculate slope around point"""
        try:
            center = self.get_elevation_at_coord(lat, lng)
            north = self.get_elevation_at_coord(lat + 0.0003, lng)
            east = self.get_elevation_at_coord(lat, lng + 0.0003)
            
            if any(e is None for e in [center, north, east]):
                return None
            
            import math
            slope_deg = math.degrees(
                math.atan((abs(north - center) + abs(east - center)) / 2 / 30)
            )
            return slope_deg
        except:
            return None


class FloodRiskCalculator:
    def __init__(self, elevation_processor):
        self.elev = elevation_processor
        
        # Flood risk thresholds
        self.low_elev_percentile_threshold = 20
        self.absolute_low_elev_threshold = self.elev.mean_elevation - 15
        self.flat_slope_threshold = 3
        self.moderate_rain_threshold = 10
        self.heavy_rain_threshold = 25
    
    def assess_flood_risk(self, lat, lng, current_rain_mm_hr=0):
        """Calculate flood risk score (0-100)"""
        try:
            elev = self.elev.get_elevation_at_coord(lat, lng)
            if elev is None:
                return {'risk_level': 'unknown', 'score': 0, 'color': '#808080'}
            
            elev_percentile = self.elev.get_elevation_percentile(lat, lng)
            slope = self.elev.calculate_slope(lat, lng)
            
            # Calculate risks
            elev_risk = 0
            if elev_percentile < self.low_elev_percentile_threshold:
                elev_risk = 30
            elif elev < self.absolute_low_elev_threshold:
                elev_risk = 25
            
            slope_risk = 0
            if slope and slope < self.flat_slope_threshold:
                slope_risk = 25
            
            rain_risk = 0
            if current_rain_mm_hr > self.heavy_rain_threshold:
                rain_risk = 30
            elif current_rain_mm_hr > self.moderate_rain_threshold:
                rain_risk = 15
            
            total_risk = min(100, elev_risk + slope_risk + rain_risk)
            
            # Determine level
            if total_risk >= 70:
                risk_level = 'VERY HIGH'
                color = '#ff0000'
            elif total_risk >= 50:
                risk_level = 'HIGH'
                color = '#ff9900'
            elif total_risk >= 30:
                risk_level = 'MODERATE'
                color = '#ffff00'
            else:
                risk_level = 'LOW'
                color = '#00ff00'
            
            return {
                'risk_level': risk_level,
                'score': total_risk,
                'color': color,
                'elevation': elev,
                'elev_percentile': elev_percentile,
                'slope': slope,
                'rain_mm_hr': current_rain_mm_hr
            }
        except Exception as e:
            print(f"Error: {e}")
            return {'risk_level': 'unknown', 'score': 0, 'color': '#808080'}
