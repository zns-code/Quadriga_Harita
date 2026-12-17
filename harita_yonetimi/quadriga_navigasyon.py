#!/usr/bin/env python3
import rospy
import json
import math
from nav_msgs.msg import Odometry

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
    R = 6371000.0
    x = math.radians(lon - ref_lon) * R * math.cos(math.radians(ref_lat))
    y = math.radians(lat - ref_lat) * R
    return x, y

class QuadrigaNavigasyon:
    def __init__(self):
        rospy.init_node('quadriga_navigasyon_node', anonymous=True)
        
        # GeoJSON dosyasını oku ve hedefleri (x, y) olarak sakla
        noktalar = geojson_oku("ornek_parkur.geojson")
        ref_ad, ref_lat, ref_lon = noktalar[0]
        
        self.hedefler = []
        for ad, lat, lon in noktalar[1:]:  # Başlangıç noktasını atla
            hx, hy = gps_to_xy(lat, lon, ref_lat, ref_lon)
            self.hedefler.append((ad, hx, hy))
            
        self.su_anki_hedef_index = 0
        rospy.loginfo("Quadriga Navigasyon baslatildi! Toplam hedef sayisi: %d", len(self.hedefler))
        
        # Aracın /odom (konum) verisini dinle
        rospy.Subscriber('/odom', Odometry, self.odom_callback)

    def odom_callback(self, msg):
        if self.su_anki_hedef_index >= len(self.hedefler):
            rospy.loginfo_throttle(2.0, "Tum gorevler ve park tamamlandi!")
            return

        arac_x = msg.pose.pose.position.x
        arac_y = msg.pose.pose.position.y

        hedef_ad, hedef_x, hedef_y = self.hedefler[self.su_anki_hedef_index]
        
        # Öklid mesafesi (Pisagor) ile hedefe kalan uzaklığı hesapla
        mesafe = math.sqrt((hedef_x - arac_x)**2 + (hedef_y - arac_y)**2)

        # Saniyede 1 kez ekrana yazdır
        rospy.loginfo_throttle(1.0, "Arac: (%.2f, %.2f) | Hedef: %s | Kalan Mesafe: %.2f m",
                               arac_x, arac_y, hedef_ad, mesafe)

if __name__ == '__main__':
    try:
        QuadrigaNavigasyon()
        rospy.spin()
    except rospy.ROSInterruptException:
        pass
