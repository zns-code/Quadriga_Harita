import json
import math

def geojson_oku(dosya_yolu):
    with open(dosya_yolu, 'r', encoding='utf-8') as f:
        data = json.load(f)

    noktalar = []
    for feature in data['features']:
        ad = feature['properties'].get('name', 'Isimsiz')
        lon, lat = feature['geometry']['coordinates']
        noktalar.append((ad, lat, lon))
    return noktalar

def gps_to_xy(lat, lon, ref_lat, ref_lon):
    R = 6371000  # Dunya yaricapi (metre)
    x = math.radians(lon - ref_lon) * R * math.cos(math.radians(ref_lat))
    y = math.radians(lat - ref_lat) * R
    return x, y

if __name__ == "__main__":
    noktalar = geojson_oku("ornek_parkur.geojson")
    ref_ad, ref_lat, ref_lon = noktalar[0]

    print(f"Referans Nokta: {ref_ad} (x=0.0m, y=0.0m)\n")
    for ad, lat, lon in noktalar:
        x, y = gps_to_xy(lat, lon, ref_lat, ref_lon)
        print(f"{ad}: x = {x:.2f} metre, y = {y:.2f} metre")
