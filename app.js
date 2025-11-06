const CONFIG = {
    PUNE_LAT: 18.5204,
    PUNE_LNG: 73.8567,
    ZOOM: 11,
    API_BASE: 'http://localhost:5000'
};


let map;
let radarLayer = null;
let satelliteLayer = null;
let currentFrameIndex = 0;
let radarFrames = [];
let isPlaying = false;
let radarData = null;
let elevationPopup = null;
let elevationHeatmapLayer = null;
let heatmapVisible = false;
let floodZonesLayer = null;
let floodZonesData = null;
let floodZonesVisible = false;



// Initialize Map with Leaflet and RainViewer Radar
function initMap() {
    console.log('🗺️ Initializing map...');
    map = L.map('map', {
        center: [CONFIG.PUNE_LAT, CONFIG.PUNE_LNG],
        zoom: CONFIG.ZOOM,
        minZoom: 3,
        maxZoom: 18
    });


    // OpenStreetMap Base Layer
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '© OpenStreetMap',
        maxZoom: 19,
        minZoom: 3
    }).addTo(map);


    // Add Pune marker
    // Pune marker - REMOVED (commented out)
// L.marker([CONFIG.PUNE_LAT, CONFIG.PUNE_LNG])
//     .bindPopup('**Pune, Maharashtra**<br>18.5204°N, 73.8567°E')
//     .addTo(map)
//     .openPopup();



    // Initialize radar
    loadRadarData();


    // Setup controls
    setupControls();


    // Load weather data
    updateWeatherData();


    // Auto-refresh every 5 minutes for radar
    setInterval(loadRadarData, 300000);


    // Auto-refresh every 10 minutes for weather
    setInterval(updateWeatherData, 600000);


    // ===== ADD CLICK HANDLER FOR ELEVATION =====
    map.on('click', handleMapClick);


    // Update heatmap on map move/zoom
    map.on('moveend', updateElevationHeatmap);
    map.on('zoomend', updateElevationHeatmap);


    // Load forecast data
    loadForecastData();
    setupForecastToggle();
    setupForecastSlider();
    setupFloodZonesButton();
    loadFloodZonesData();


    console.log('✅ Map initialized - Click anywhere to get elevation!');
    setupRainfallButton();
    console.log('✅ Rainfall button setup complete');
}


// ===== HANDLE MAP CLICK - GET ELEVATION =====
async function handleMapClick(e) {
    const lat = e.latlng.lat;
    const lng = e.latlng.lng;
    
    console.log(`📍 Clicked at: ${lat.toFixed(4)}, ${lng.toFixed(4)}`);
    
    try {
        const response = await fetch(`${CONFIG.API_BASE}/api/elevation/at-point?lat=${lat}&lng=${lng}`);
        const result = await response.json();
        
        if (result.success) {
            const elevation = result.elevation;
            const popupContent = `
                <div style="font-weight: bold; color: #2c3e50;">
                    📍 <strong>Elevation</strong><br>
                    <span style="font-size: 24px; color: #e74c3c;">${elevation}m</span><br>
                    <span style="font-size: 12px; color: #7f8c8d;">
                        ${result.lat}°N<br>
                        ${result.lng}°E
                    </span>
                </div>
            `;
            
            // Remove old popup if exists
            if (elevationPopup) {
                map.removeLayer(elevationPopup);
            }
            
            // Create and show popup
            elevationPopup = L.popup()
                .setLatLng([lat, lng])
                .setContent(popupContent)
                .openOn(map);
            
            // Also add a temporary marker
            L.marker([lat, lng], {
                icon: L.icon({
                    iconUrl: 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0Ij48dGV4dD14PSI0IiB5PSIxOCIgZm9udC1zaXplPSIyMCIgZmlsbD0iI2U3NGMzYyI+wqA8L3RleHQ+PC9zdmc+',
                    iconSize: [24, 24],
                    popupAnchor: [0, -12]
                })
            })
            .addTo(map)
            .bindPopup(`Elevation: ${elevation}m`);
            
            console.log(`✅ Elevation: ${elevation}m`);
        } else {
            alert('❌ ' + (result.error || 'Could not get elevation'));
            console.error('Elevation error:', result.error);
        }
    } catch (error) {
        console.error('❌ Click handler error:', error);
        alert('Error getting elevation data');
    }
}


// ===== ELEVATION HEATMAP FUNCTIONS - BLUE TO RED GRADIENT =====

async function updateElevationHeatmap() {
    if (!heatmapVisible) return;

    try {
        const bounds = map.getBounds();
        const lat_min = bounds.getSouth();
        const lat_max = bounds.getNorth();
        const lng_min = bounds.getWest();
        const lng_max = bounds.getEast();

        console.log('🎨 Updating elevation heatmap...');

        const response = await fetch(
            `${CONFIG.API_BASE}/api/elevation/heatmap?` +
            `lat_min=${lat_min}&lat_max=${lat_max}&lng_min=${lng_min}&lng_max=${lng_max}&width=512&height=512`
        );
        const result = await response.json();

        if (!result.success) {
            console.error('Heatmap error:', result.error);
            return;
        }

        // Remove old heatmap layer if exists
        if (elevationHeatmapLayer) {
            map.removeLayer(elevationHeatmapLayer);
        }

        // Create new image overlay
        elevationHeatmapLayer = L.imageOverlay(result.image, [
            [lat_min, lng_min],
            [lat_max, lng_max]
        ], {
            opacity: 0.7,
            className: 'elevation-heatmap'
        }).addTo(map);

        console.log(`✅ Heatmap updated: ${result.min_elevation}m (blue) to ${result.max_elevation}m (red)`);

    } catch (error) {
        console.error('Heatmap update error:', error);
    }
}


function toggleElevationHeatmap() {
    heatmapVisible = !heatmapVisible;
    const btn = document.getElementById('elevationHeatmapBtn');

    if (heatmapVisible) {
        console.log('🎨 Elevation heatmap ENABLED - Blue (low) to Red (high)');
        updateElevationHeatmap();
        
        // Change button style to active
        if (btn) {
            btn.style.background = '#00d4ff';
            btn.style.color = '#000';
            btn.style.fontWeight = 'bold';
        }
    } else {
        console.log('🎨 Elevation heatmap DISABLED');
        
        // Remove heatmap layer
        if (elevationHeatmapLayer) {
            map.removeLayer(elevationHeatmapLayer);
            elevationHeatmapLayer = null;
        }
        
        // Change button style back to inactive
        if (btn) {
            btn.style.background = 'rgba(255, 255, 255, 0.1)';
            btn.style.color = '#fff';
            btn.style.fontWeight = 'normal';
        }
    }
}


// Load RainViewer Radar Data
async function loadRadarData() {
    try {
        console.log('📡 Fetching radar data...');
        const response = await fetch(`${CONFIG.API_BASE}/api/radar/data`);
        const result = await response.json();
        if (result.success) {
            radarData = result.data;
            radarFrames = [...(radarData.past || []), ...(radarData.nowcast || [])];
            currentFrameIndex = Math.max(0, radarFrames.length - 1);
            console.log(`✅ Loaded ${radarFrames.length} radar frames (${radarData.past.length} past + ${radarData.nowcast.length} nowcast)`);
            updateRadarLayer();
            updateFrameInfo();
        }
    } catch (error) {
        console.error('❌ Radar loading error:', error);
    }
}


// UPDATE RADAR LAYER - COMPLETELY FIXED FOR ZOOM AND PERSISTENCE
function updateRadarLayer() {
    if (!radarFrames || radarFrames.length === 0) {
        console.warn('⚠️ No radar frames available');
        return;
    }


    const frame = radarFrames[currentFrameIndex];
    if (!frame || !frame.path) {
        console.warn('⚠️ Frame or path is invalid', frame);
        return;
    }


    // Remove old layer
    if (radarLayer) {
        map.removeLayer(radarLayer);
        radarLayer = null;
    }


    // CRITICAL FIX: Use proper RainViewer tile URL format
    const tileUrl = `https://tilecache.rainviewer.com${frame.path}/256/{z}/{x}/{y}/2/1_1.png`;
    console.log(`🎬 Rendering frame ${currentFrameIndex + 1}/${radarFrames.length}`);


    try {
        radarLayer = L.tileLayer(tileUrl, {
            attribution: '🌧️ Rain data © RainViewer | NOAA & 1000+ Radars',
            opacity: parseFloat(document.getElementById('opacitySlider')?.value || 70) / 100,
            zIndex: 200,
            maxZoom: 18,
            minZoom: 3,
            maxNativeZoom: 8,
            tileSize: 256,
            crossOrigin: 'anonymous',
            detectRetina: false,
            errorTileUrl: '',
            noWrap: true
        });


        radarLayer.addTo(map);
        console.log('✅ Radar layer added to map');
    } catch (error) {
        console.error('❌ Error creating radar layer:', error);
    }
}


// Update Weather Display from AccuWeather
async function updateWeatherData() {
    try {
        // Current Weather
        const currentResp = await fetch(`${CONFIG.API_BASE}/api/weather/current`);
        const currentData = await currentResp.json();
        if (currentData.success) {
            const w = currentData.data;
            document.getElementById('currentTemp').textContent = w.temperature;
            document.getElementById('currentDesc').textContent = w.weather_text;
            document.getElementById('humidity').textContent = w.humidity + '%';
            document.getElementById('windSpeed').textContent = w.wind_speed + ' km/h';
            document.getElementById('windSpeedFull').textContent = w.wind_speed + ' km/h';
            document.getElementById('windGust').textContent = w.wind_gust + ' km/h';
            document.getElementById('windDir').textContent = w.wind_direction + ' (' + w.wind_degrees + '°)';
            document.getElementById('pressure').textContent = w.pressure + ' mb';
            document.getElementById('visibility').textContent = w.visibility + ' km';
            document.getElementById('dewPoint').textContent = w.dew_point + '°C';
            document.getElementById('cloudCover').textContent = w.cloud_cover + '%';
            document.getElementById('precipType').textContent = w.precipitation_type || 'None';
            document.getElementById('status').textContent = '✓ Connected';
            document.getElementById('lastUpdate').textContent = 'Updated: ' + new Date().toLocaleTimeString('en-IN');
            calculateAndDisplayIntensity(w);
        }


        // Forecast
        const forecastResp = await fetch(`${CONFIG.API_BASE}/api/weather/forecast`);
        const forecastData = await forecastResp.json();
        if (forecastData.success) {
            updateForecastDisplay(forecastData.data);
        }
    } catch (error) {
        console.error('❌ Weather update error:', error);
        document.getElementById('status').textContent = '✗ Error loading data';
    }
}


// Calculate Rain Intensity and Display with Colors
function calculateAndDisplayIntensity(weatherData) {
    let intensityLevel = '🟢 None';
    let intensityColor = '#00ff00';
    let intensityValue = '';


    const cloudCover = weatherData.cloud_cover || 0;
    const humidity = weatherData.humidity || 0;
    const hasPrecipitation = weatherData.has_precipitation || false;


    if (!hasPrecipitation && cloudCover < 30) {
        intensityLevel = '🟢 No Rain';
        intensityColor = '#00ff00';
        intensityValue = `Cloud: ${cloudCover}% | Humidity: ${humidity}%`;
    } else if (cloudCover <= 50 || (hasPrecipitation && humidity <= 70)) {
        intensityLevel = '🔵 Light Rain';
        intensityColor = '#0066ff';
        intensityValue = `Cloud: ${cloudCover}% | Humidity: ${humidity}%`;
    } else if (cloudCover <= 80 || (hasPrecipitation && humidity <= 85)) {
        intensityLevel = '🟠 Moderate Rain';
        intensityColor = '#ff9900';
        intensityValue = `Cloud: ${cloudCover}% | Humidity: ${humidity}%`;
    } else {
        intensityLevel = '🔴 Heavy Rain';
        intensityColor = '#ff0000';
        intensityValue = `Cloud: ${cloudCover}% | Humidity: ${humidity}%`;
    }


    const intensityElement = document.getElementById('intensityLevel');
    if (intensityElement) {
        intensityElement.textContent = intensityLevel;
        intensityElement.style.color = intensityColor;
        intensityElement.style.fontWeight = 'bold';
        intensityElement.style.fontSize = '16px';
    }


    const intensityValueElement = document.getElementById('intensityValue');
    if (intensityValueElement) {
        intensityValueElement.textContent = intensityValue;
    }


    console.log(`🌧️ Intensity: ${intensityLevel}`);
}


// Display Hourly Forecast
function updateForecastDisplay(forecast) {
    const grid = document.getElementById('forecastGrid');
    if (!grid) return;
    grid.innerHTML = '';
    forecast.slice(0, 12).forEach(hour => {
        const time = new Date(hour.time);
        const icon = hour.has_precipitation ? '🌧️' : '☁️';
        const item = document.createElement('div');
        item.className = 'forecast-item';
        item.innerHTML = `
            <div>${time.toLocaleTimeString('en-IN', {hour: '2-digit', minute: '2-digit'})}</div>
            <div>${icon}</div>
            <div>${hour.temperature}°</div>
            <div>${hour.rain_prob}%</div>
        `;
        grid.appendChild(item);
    });
}


// Update Frame Information
function updateFrameInfo() {
    const frameInfo = document.getElementById('frameInfo');
    if (frameInfo) {
        frameInfo.textContent = `Frame: ${currentFrameIndex + 1}/${radarFrames.length}`;
    }
}


// Setup Map Controls
function setupControls() {
    // Opacity slider
    const opacitySlider = document.getElementById('opacitySlider');
    if (opacitySlider) {
        opacitySlider.addEventListener('input', (e) => {
            const opacity = e.target.value / 100;
            document.getElementById('opacityValue').textContent = e.target.value + '%';
            if (radarLayer) {
                radarLayer.setOpacity(opacity);
            }
        });
    }


    // Rain toggle
    const toggleRain = document.getElementById('toggleRain');
    if (toggleRain) {
        toggleRain.addEventListener('change', (e) => {
            if (e.target.checked) {
                if (radarLayer) {
                    map.addLayer(radarLayer);
                } else {
                    updateRadarLayer();
                }
            } else if (radarLayer) {
                map.removeLayer(radarLayer);
            }
        });
    }


    // Satellite toggle
    const toggleSatellite = document.getElementById('toggleSatellite');
    if (toggleSatellite) {
        toggleSatellite.addEventListener('change', (e) => {
            if (e.target.checked) {
                if (!satelliteLayer) {
                    satelliteLayer = L.tileLayer(
                        'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
                        {
                            attribution: 'Esri',
                            zIndex: 100,
                            maxZoom: 18,
                            minZoom: 3,
                            crossOrigin: 'anonymous'
                        }
                    );
                }
                map.addLayer(satelliteLayer);
            } else if (satelliteLayer) {
                map.removeLayer(satelliteLayer);
            }
        });
    }


    // Play button
    const playBtn = document.getElementById('playBtn');
    if (playBtn) {
        playBtn.addEventListener('click', () => {
            isPlaying = !isPlaying;
            playBtn.textContent = isPlaying ? '⏸️ Pause' : '▶️ Play';
            if (isPlaying) {
                playAnimation();
            }
        });
    }


    // Previous frame
    const prevBtn = document.getElementById('prevBtn');
    if (prevBtn) {
        prevBtn.addEventListener('click', () => {
            isPlaying = false;
            if (playBtn) playBtn.textContent = '▶️ Play';
            currentFrameIndex = Math.max(0, currentFrameIndex - 1);
            updateRadarLayer();
            updateFrameInfo();
        });
    }


    // Next frame
    const nextBtn = document.getElementById('nextBtn');
    if (nextBtn) {
        nextBtn.addEventListener('click', () => {
            isPlaying = false;
            if (playBtn) playBtn.textContent = '▶️ Play';
            currentFrameIndex = Math.min(radarFrames.length - 1, currentFrameIndex + 1);
            updateRadarLayer();
            updateFrameInfo();
        });
    }


    // Elevation heatmap button
    const elevationHeatmapBtn = document.getElementById('elevationHeatmapBtn');
    if (elevationHeatmapBtn) {
        elevationHeatmapBtn.addEventListener('click', toggleElevationHeatmap);
    }
}


// Animation Loop
function playAnimation() {
    if (!isPlaying || radarFrames.length === 0) return;
    currentFrameIndex = (currentFrameIndex + 1) % radarFrames.length;
    updateRadarLayer();
    updateFrameInfo();
    setTimeout(playAnimation, 500);
}


// ===== FORECAST VARIABLES =====
let forecastData = null;
let currentForecastHour = 0;


// ===== LOAD FORECAST DATA =====
async function loadForecastData() {
    try {
        console.log('📡 Loading 24-hour forecast...');
        const response = await fetch(`${CONFIG.API_BASE}/api/forecast/hourly`);
        const result = await response.json();
        if (result.success) {
            forecastData = result.data;
            console.log(`✅ Forecast loaded: ${forecastData.length} hours`);
            const slider = document.getElementById('forecastSlider');
            if (slider) {
                slider.max = forecastData.length - 1;
            }
        }
    } catch (error) {
        console.error('❌ Forecast error:', error);
    }
}


// ===== TOGGLE FORECAST PANEL =====
function setupForecastToggle() {
    const toggleBtn = document.getElementById('toggleForecast');
    const controls = document.getElementById('forecastControls');
    const closeBtn = document.getElementById('closeForecast');
    if (!toggleBtn || !controls || !closeBtn) {
        console.warn('⚠️ Forecast elements not found');
        return;
    }
    toggleBtn.addEventListener('click', function() {
        if (controls.style.display === 'none') {
            controls.style.display = 'block';
            loadForecastData();
        } else {
            controls.style.display = 'none';
        }
    });
    closeBtn.addEventListener('click', function() {
        controls.style.display = 'none';
    });
}


// ===== FORECAST TIME SLIDER =====
function setupForecastSlider() {
    const slider = document.getElementById('forecastSlider');
    if (!slider) return;
    slider.addEventListener('input', async function(e) {
        currentForecastHour = parseInt(e.target.value);
        if (!forecastData || forecastData.length === 0) {
            console.warn('⚠️ Forecast data not loaded');
            return;
        }
        const hourData = forecastData[currentForecastHour];
        const forecastDate = new Date(hourData.time);
        document.getElementById('forecastTime').textContent = forecastDate.toLocaleString('en-IN', {month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'});
        document.getElementById('forecastHours').textContent = `+${currentForecastHour}h`;
        document.getElementById('avgRain').textContent = hourData.precipitation_mm + ' mm';
        document.getElementById('avgProb').textContent = hourData.probability + '%';
        document.getElementById('avgTemp').textContent = hourData.temperature + '°C';
        await loadForecastForAreas(currentForecastHour);
        console.log(`⏰ Forecast: ${forecastDate}`);
    });
}


// ===== LOAD FORECAST FOR SPECIFIC AREAS =====
async function loadForecastForAreas(hourOffset) {
    try {
        const response = await fetch(`${CONFIG.API_BASE}/api/forecast/areas?hour=${hourOffset}`);
        const result = await response.json();
        if (result.success) {
            displayAreasForecast(result.data);
        }
    } catch (error) {
        console.error('❌ Areas forecast error:', error);
    }
}


// ===== DISPLAY AREAS FORECAST =====
function displayAreasForecast(areaPredictions) {
    const list = document.getElementById('areasList');
    if (!list) return;
    list.innerHTML = '';
    const sorted = Object.entries(areaPredictions).sort((a, b) => b[1].rain_mm - a[1].rain_mm);
    sorted.forEach(([area, data]) => {
        let rainIcon = '🟢';
        if (data.rain_mm > 2) rainIcon = '🔵';
        if (data.rain_mm > 5) rainIcon = '🟠';
        if (data.rain_mm > 10) rainIcon = '🔴';
        const item = document.createElement('div');
        item.className = 'area-forecast-item';
        item.innerHTML = `${rainIcon} ${area}<br><small>${data.rain_mm}mm (${data.probability}%) | ${data.temperature}°C</small>`;
        list.appendChild(item);
    });
}


// Start Application
document.addEventListener('DOMContentLoaded', initMap);
console.log('🚀 Pune Weather Radar App Loaded');
// ===== HANDLE MAP CLICK - GET ELEVATION =====
async function handleMapClick(e) {
    const lat = e.latlng.lat;
    const lng = e.latlng.lng;
    
    try {
        const response = await fetch(`${CONFIG.API_BASE}/api/elevation/at-point?lat=${lat}&lng=${lng}`);
        const result = await response.json();
        
        if (result.success) {
            const elev = result.elevation;
            let riskLevel = '✅ Safe';
            let riskColor = '#00ff00';
            
            if (elev <= 545) {
                riskLevel = '🔴 CRITICAL';
                riskColor = '#ff0000';
            } else if (elev <= 550) {
                riskLevel = '🔴 High Risk';
                riskColor = '#ff3333';
            } else if (elev <= 560) {
                riskLevel = '🟠 Medium Risk';
                riskColor = '#ffaa00';
            }
            
            const popup = L.popup()
                .setLatLng([lat, lng])
                .setContent(`
                    <div style="text-align: center; min-width: 180px;">
                        <strong style="color: ${riskColor}; font-size: 18px;">${elev}m</strong><br>
                        <small style="color: #888;">${lat.toFixed(4)}°, ${lng.toFixed(4)}°</small><br>
                        <span style="color: ${riskColor}; font-weight: bold;">${riskLevel}</span>
                    </div>
                `)
                .openOn(map);
            
            if (elevationPopup) map.removeLayer(elevationPopup);
            elevationPopup = popup;
            
            console.log(`📍 ${elev}m - ${riskLevel}`);
        }
    } catch (error) {
        console.error('Elevation error:', error);
    }
}
// ============= FLOOD VISUALIZATION =============
let floodLayer = null;

async function showFloodRoads() {
    try {
        document.getElementById('floodMsg').textContent = '⏳ Loading...';
        
        const response = await fetch('http://localhost:5000/api/flood/roads-near-water');
        const result = await response.json();
        
        if (!result.success) throw new Error(result.error);
        
        // Remove old layer
        if (floodLayer) map.removeLayer(floodLayer);
        
        // Create new layer
        floodLayer = L.layerGroup();
        
        // Add each road as RED line
        result.data.features.forEach(feature => {
            L.geoJSON(feature, {
                style: {
                    color: '#FF0000',      // RED COLOR
                    weight: 4,             // THICK LINE
                    opacity: 0.8
                },
                onEachFeature: (feat, layer) => {
                    const popup = `<b>${feat.properties.name}</b><br>Distance: ${feat.properties.distance}m`;
                    layer.bindPopup(popup);
                }
            }).addTo(floodLayer);
        });
        
        // Add to map
        floodLayer.addTo(map);
        
        document.getElementById('floodMsg').textContent = `✅ ${result.data.features.length} RED roads shown`;
        console.log('✅ Flood roads displayed in RED');
        
    } catch (error) {
        console.error('Error:', error);
        document.getElementById('floodMsg').textContent = '❌ Error: ' + error.message;
    }
}

// Attach button
document.addEventListener('DOMContentLoaded', () => {
    const btn = document.getElementById('floodBtn');
    if (btn) {
        btn.addEventListener('click', showFloodRoads);
    }
});
// ===== FLOOD ZONES FUNCTIONS =====
// ===== FLOOD ZONES - LOAD DATA =====
async function loadFloodZonesData() {
    try {
        console.log('🌊 Loading flood zones data...');
        const response = await fetch(`${CONFIG.API_BASE}/api/flood-zones`);
        const result = await response.json();

        if (result.success) {
            floodZonesData = result.data;
            console.log(`✅ Loaded ${result.total} flood zones from API`);
        }
    } catch (error) {
        console.error('❌ Error loading flood zones:', error);
    }
}

// ===== FLOOD ZONES - DISPLAY ON MAP =====
function displayFloodZones() {
    if (!floodZonesData || floodZonesData.length === 0) {
        console.warn('⚠️ No flood zones data to display');
        return;
    }

    console.log('📍 Adding flood zones to map...');
    
    if (floodZonesLayer) {
        map.removeLayer(floodZonesLayer);
    }

    floodZonesLayer = L.featureGroup();

    floodZonesData.forEach(zone => {
        // Create translucent circle around zone
        const circle = L.circle([zone.lat, zone.lng], {
            radius: 500,
            color: '#ff4444',
            fillColor: '#ff6b6b',
            fillOpacity: 0.3,
            weight: 2,
            dashArray: '5, 5'
        });

        // Create popup content
        const popupContent = `
            <div style="font-family: Arial; color: #333; min-width: 250px; max-width: 300px;">
                <h4 style="margin: 8px 0; color: #ff4444; border-bottom: 2px solid #ff4444; padding-bottom: 8px;">⚠️ ${zone.name}</h4>
                <p style="margin: 5px 0; font-size: 13px;"><strong>Details:</strong><br/>${zone.note}</p>
                <p style="margin: 5px 0; font-size: 12px;"><strong>Coordinates:</strong><br/>${zone.lat.toFixed(6)}°N, ${zone.lng.toFixed(6)}°E</p>
                <p style="margin: 5px 0; font-size: 12px;"><strong>Sources:</strong><br/><em>${zone.sources.join(', ')}</em></p>
            </div>
        `;

        circle.bindPopup(popupContent, { maxWidth: 320 });
        
        // Hover effects
        circle.on('mouseover', function() {
            this.setStyle({ fillOpacity: 0.5, weight: 3, color: '#ff0000' });
        });
        circle.on('mouseout', function() {
            this.setStyle({ fillOpacity: 0.3, weight: 2, color: '#ff4444' });
        });

        floodZonesLayer.addLayer(circle);

        // Add warning marker
        const marker = L.marker([zone.lat, zone.lng], {
            icon: L.divIcon({
                className: 'flood-marker',
                html: '<div style="background: #ff4444; color: white; border-radius: 50%; width: 30px; height: 30px; display: flex; align-items: center; justify-content: center; border: 3px solid white; font-size: 16px; box-shadow: 0 3px 8px rgba(255,68,68,0.8);">⚠️</div>',
                iconSize: [30, 30],
                iconAnchor: [15, 15]
            })
        });
        marker.bindPopup(popupContent);
        floodZonesLayer.addLayer(marker);
    });

    floodZonesLayer.addTo(map);
    floodZonesVisible = true;
    console.log(`✅ Displayed ${floodZonesData.length} flood zones with circles`);
}

// ===== FLOOD ZONES - HIDE FROM MAP =====
function hideFloodZones() {
    if (floodZonesLayer) {
        map.removeLayer(floodZonesLayer);
    }
    floodZonesVisible = false;
    console.log('✅ Flood zones hidden');
}

// ===== FLOOD ZONES - TOGGLE ON/OFF =====
function toggleFloodZones() {
    if (!floodZonesData) {
        console.log('⏳ Data not loaded yet, loading...');
        loadFloodZonesData().then(() => {
            displayFloodZones();
        });
        return;
    }

    if (floodZonesVisible) {
        hideFloodZones();
    } else {
        displayFloodZones();
    }
}

// ===== FLOOD ZONES - SETUP BUTTON =====
function setupFloodZonesButton() {
    const btn = document.getElementById('floodZonesToggle');
    if (btn) {
        btn.addEventListener('change', function() {
            console.log('🌊 Flood zones toggle clicked');
            toggleFloodZones();
        });
        console.log('✅ Flood zones button ready - Event listener attached');
    } else {
        console.error('❌ ERROR: Checkbox "floodZonesToggle" not found in HTML!');
    }
}
// ===== RAINFALL INFO FUNCTIONS =====

// ===== RAINFALL INFO FUNCTIONS - FIXED =====

function setupRainfallButton() {
    const btn = document.getElementById('viewRainfallBtn');
    const modal = document.getElementById('rainfallModal');
    const closeBtn = document.querySelector('.rainfall-close');
    
    console.log('🌧️ Setting up rainfall button...');
    
    if (!btn) {
        console.error('❌ ERROR: Button #viewRainfallBtn not found in HTML!');
        return;
    }
    if (!modal) {
        console.error('❌ ERROR: Modal #rainfallModal not found in HTML!');
        return;
    }
    
    // Click button to show modal
    btn.addEventListener('click', function(e) {
        e.preventDefault();
        e.stopPropagation();
        console.log('🌧️ Rainfall button clicked');
        showRainfallModal();
    });
    
    // Close button
    if (closeBtn) {
        closeBtn.addEventListener('click', function(e) {
            e.preventDefault();
            console.log('✅ Close clicked');
            closeRainfallModal();
        });
    }
    
    // Close on outside click
    window.addEventListener('click', function(event) {
        if (event.target === modal) {
            closeRainfallModal();
        }
    });
    
    console.log('✅ Rainfall button ready - Event listeners attached');
}

function showRainfallModal() {
    const modal = document.getElementById('rainfallModal');
    const loading = document.getElementById('rainfallLoading');
    const content = document.getElementById('rainfallContent');
    
    if (!modal || !loading || !content) {
        console.error('❌ Modal elements not found');
        return;
    }
    
    console.log('📋 Showing rainfall modal...');
    
    // Show modal
    modal.style.display = 'flex';
    loading.style.display = 'flex';
    content.style.display = 'none';
    
    // Fetch live rainfall data
    fetchRainfallData();
}

async function fetchRainfallData() {
    try {
        console.log('🔄 Fetching rainfall data from IMD...');
        
        const response = await fetch(`${CONFIG.API_BASE}/api/rainfall/live`, {
            method: 'GET',
            headers: { 'Content-Type': 'application/json' }
        });
        
        console.log('Response status:', response.status);
        const result = await response.json();
        console.log('Response data:', result);
        
        const loading = document.getElementById('rainfallLoading');
        const content = document.getElementById('rainfallContent');
        
        if (!result.success) {
            console.error('❌ API returned error:', result.error);
            content.innerHTML = '<p style="color: #ff9500; text-align: center; padding: 40px;">⚠️ ' + (result.error || 'Failed to load rainfall data') + '</p>';
            loading.style.display = 'none';
            content.style.display = 'block';
            return;
        }
        
        if (!result.data || result.data.length === 0) {
            console.warn('⚠️ No AWS stations found');
            content.innerHTML = '<p style="color: #ff9500; text-align: center; padding: 40px;">⚠️ No AWS stations found in Pune region</p>';
            loading.style.display = 'none';
            content.style.display = 'block';
            return;
        }
        
        console.log(`✅ Found ${result.data.length} stations`);
        displayRainfallData(result.data, result.timestamp);
        
    } catch (error) {
        console.error('❌ Fetch error:', error);
        const content = document.getElementById('rainfallContent');
        const loading = document.getElementById('rainfallLoading');
        content.innerHTML = '<p style="color: #ff4444; text-align: center; padding: 40px;">❌ ' + error.message + '</p>';
        loading.style.display = 'none';
        content.style.display = 'block';
    }
}

function displayRainfallData(stations, timestamp) {
    const loading = document.getElementById('rainfallLoading');
    const content = document.getElementById('rainfallContent');
    
    // Sort by rainfall
    stations.sort((a, b) => b.rainfall_mm - a.rainfall_mm);
    
    let html = `
        <div class="rainfall-summary">
            <p><strong>📊 Total Stations:</strong> ${stations.length}</p>
            <p><strong>🕒 Last Updated:</strong> ${new Date(timestamp).toLocaleString()}</p>
        </div>
        <div class="rainfall-stations">
    `;
    
    stations.forEach((station, index) => {
        let intensityColor = '#4CAF50';
        if (station.rainfall_mm > 0.1) intensityColor = '#2196F3';
        if (station.rainfall_mm > 2.5) intensityColor = '#FF9800';
        if (station.rainfall_mm > 7.5) intensityColor = '#F44336';
        if (station.rainfall_mm > 35.5) intensityColor = '#9C27B0';
        if (station.rainfall_mm > 64.4) intensityColor = '#000000';
        
        html += `
            <div class="rainfall-station-card">
                <div class="station-header">
                    <h4>${station.station_name}</h4>
                    <span class="station-number">#${index + 1}</span>
                </div>
                <div class="station-details">
                    <div class="detail-row">
                        <span class="detail-label">📍 Location:</span>
                        <span class="detail-value">${station.latitude.toFixed(4)}°N, ${station.longitude.toFixed(4)}°E</span>
                    </div>
                    <div class="detail-row highlight">
                        <span class="detail-label">💧 Rainfall:</span>
                        <span class="detail-value"><strong>${station.rainfall_mm.toFixed(1)} mm</strong></span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">⚡ Intensity:</span>
                        <span class="detail-value intensity" style="color: ${intensityColor}; font-weight: bold;">
                            ${station.rain_intensity}
                        </span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">🌡️ Temperature:</span>
                        <span class="detail-value">${station.temperature_c.toFixed(1)}°C</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">🕒 Updated:</span>
                        <span class="detail-value">${station.last_updated}</span>
                    </div>
                </div>
            </div>
        `;
    });
    
    html += '</div>';
    
    content.innerHTML = html;
    loading.style.display = 'none';
    content.style.display = 'block';
    
    console.log('✅ Rainfall data displayed');
}

function closeRainfallModal() {
    const modal = document.getElementById('rainfallModal');
    if (modal) {
        modal.style.display = 'none';
        console.log('✅ Modal closed');
    }
}
// ===== FLOODED ZONES ANALYSIS =====

function setupFloodedZonesAnalysisButton() {
    const btn = document.getElementById('floodedZonesAnalysisBtn');
    if (btn) {
        btn.addEventListener('click', generateFloodAnalysis);
        console.log('✅ Flooded zones analysis button ready');
    }
}

// ===== FLOODED ZONES ANALYSIS =====

function setupFloodedZonesAnalysisButton() {
    const btn = document.getElementById('floodedZonesAnalysisBtn');
    if (btn) {
        btn.addEventListener('click', generateFloodAnalysis);
        console.log('✅ Flooded zones analysis button ready');
    }
}

async function generateFloodAnalysis() {
    try {
        console.log('🚨 Generating combined flood analysis...');
        
        const response = await fetch(`${CONFIG.API_BASE}/api/combined-flood-analysis`);
        const result = await response.json();
        
        if (!result.success) {
            alert('❌ Error: ' + result.error);
            return;
        }
        
        console.log('✅ Analysis complete:', result.data);
        
        // Show summary
        const summary = result.data.summary;
        alert(`
🚨 FLOOD ANALYSIS REPORT 🚨

📍 Total Locations: ${summary.total_locations}
🌧️ Raining Now: ${summary.locations_with_rain}
⚠️ Near Historical Flood Zones: ${summary.locations_near_historical_zones}
🔴 HIGH RISK AREAS: ${summary.high_risk_areas.length > 0 ? summary.high_risk_areas.join(', ') : 'None'}

✅ Full data saved to: combined_pune_weather.json
        `);
        
        // Log detailed data
        console.log('📊 Full Analysis:', result.data);
        
    } catch (error) {
        console.error('❌ Error:', error);
        alert('❌ Failed to generate analysis');
    }
}

// Call this in initMap()
setupFloodedZonesAnalysisButton();

async function analyzeFloodZones() {
  const popup = document.getElementById('gemini-popup');
  const body = document.getElementById('popup-body');
  popup.classList.add('open');
  body.innerText = "Analyzing flood data...";

  try {
    const response = await fetch('/api/flood-analysis');
    const data = await response.json();
    if (data.success) {
  body.innerText = data.analysis_text;
} else {
  console.error("Flood Analysis Error:", data);
  const errMsg =
    typeof data.error === "object"
      ? JSON.stringify(data.error, null, 2)
      : data.error || "Unknown server error";
  body.innerText = "Error:\n" + errMsg;
}

  } catch (err) {
    body.innerText = "Request failed: " + err.message;
  }
}

function closePopup() {
  document.getElementById('gemini-popup').classList.remove('open');
}

document.getElementById('floodedZonesAnalysisBtn')
  .addEventListener('click', analyzeFloodZones);
