"""
Flood Zones CSV to GeoJSON Converter
Converts flood_spots.csv to flood_zones.geojson for map visualization
Also stores data for ML training
"""

import json
import csv
import os
from datetime import datetime
from pathlib import Path

class FloodZonesConverter:
    """Convert flood zones CSV data to GeoJSON format"""

    def __init__(self, csv_path='static/floot_spots.csv'):
        self.csv_path = csv_path
        self.geojson_path = 'flood_zones.geojson'
        self.json_path = 'flood_zones.json'
        self.data_dir = 'data'
        
    def ensure_data_directory(self):
        """Create data directory if it doesn't exist"""
        Path(self.data_dir).mkdir(exist_ok=True)
        print(f"✅ Data directory ready: {self.data_dir}")
        
    def parse_csv_data(self):
        """Parse CSV file and extract flood zone data"""
        flood_zones = []
        
        try:
            with open(self.csv_path, 'r', encoding='utf-8') as f:
                # Skip header if it exists
                first_line = f.readline().strip()
                
                # Check if first line is JSON (our custom format)
                if first_line.startswith('['):
                    f.seek(0)
                    content = f.read()
                    flood_zones = json.loads(content)
                else:
                    # CSV format fallback
                    f.seek(0)
                    reader = csv.DictReader(f)
                    for idx, row in enumerate(reader, 1):
                        zone = {
                            'id': int(row.get('id', idx)),
                            'name': row.get('name', '').strip(),
                            'lat': float(row.get('lat', 0)),
                            'lng': float(row.get('lng', 0)),
                            'note': row.get('note', '').strip(),
                            'sources': [s.strip() for s in row.get('sources', '').split(',')]
                        }
                        flood_zones.append(zone)
            
            print(f"✅ Parsed {len(flood_zones)} flood zones from CSV")
            return flood_zones
            
        except Exception as e:
            print(f"❌ Error parsing CSV: {e}")
            return []
    
    def to_geojson(self, flood_zones):
        """Convert flood zones to GeoJSON format"""
        features = []
        
        for zone in flood_zones:
            feature = {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [zone['lng'], zone['lat']]
                },
                "properties": {
                    "id": zone['id'],
                    "name": zone['name'],
                    "note": zone['note'],
                    "sources": ", ".join(zone['sources']),
                    "latitude": zone['lat'],
                    "longitude": zone['lng']
                }
            }
            features.append(feature)
        
        geojson = {
            "type": "FeatureCollection",
            "features": features,
            "metadata": {
                "total_zones": len(features),
                "region": "Pune, Maharashtra",
                "generated_at": datetime.now().isoformat(),
                "coordinate_system": "WGS84"
            }
        }
        
        return geojson
    
    def save_geojson(self, geojson):
        """Save GeoJSON to file"""
        try:
            with open(self.geojson_path, 'w', encoding='utf-8') as f:
                json.dump(geojson, f, indent=2, ensure_ascii=False)
            print(f"✅ GeoJSON saved: {self.geojson_path}")
            return True
        except Exception as e:
            print(f"❌ Error saving GeoJSON: {e}")
            return False
    
    def save_json(self, flood_zones):
        """Save raw JSON for ML training"""
        try:
            with open(self.json_path, 'w', encoding='utf-8') as f:
                json.dump(flood_zones, f, indent=2, ensure_ascii=False)
            print(f"✅ JSON saved for ML: {self.json_path}")
            return True
        except Exception as e:
            print(f"❌ Error saving JSON: {e}")
            return False
    
    def convert(self):
        """Main conversion pipeline"""
        print("\n🌊 Starting Flood Zones Conversion...")
        print("=" * 50)
        
        # Step 1: Create data directory
        self.ensure_data_directory()
        
        # Step 2: Parse CSV
        flood_zones = self.parse_csv_data()
        if not flood_zones:
            print("❌ No data to convert")
            return False
        
        # Step 3: Convert to GeoJSON
        geojson = self.to_geojson(flood_zones)
        
        # Step 4: Save files
        success_geojson = self.save_geojson(geojson)
        success_json = self.save_json(flood_zones)
        
        if success_geojson and success_json:
            print("=" * 50)
            print("✅ Conversion Complete!")
            print(f"📊 Total flood zones: {len(flood_zones)}")
            print(f"📁 Files created:")
            print(f"   - {self.geojson_path} (Map visualization)")
            print(f"   - {self.json_path} (ML training data)")
            return True
        else:
            print("❌ Conversion failed")
            return False


def main():
    """Run the converter"""
    converter = FloodZonesConverter()
    converter.convert()


if __name__ == '__main__':
    main()
