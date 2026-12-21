#!/usr/bin/env python3
import sys
import select
import termios
import tty
import rospy
from geometry_msgs.msg import Twist

MSG = """
Yumuşak Araç Kontrolü (robotaksi_ideal)
---------------------------------------
  W / S : Hızlan / Yavaşla (Geri)
  A / D : Sola / Sağa dön
  X     : Direksiyonu düzle
  Space : Acil dur (hız ve dönüş = 0)
  Q     : Çıkış
"""

def get_key(settings, timeout=0.1):
    tty.setraw(sys.stdin.fileno())
    rlist, _, _ = select.select([sys.stdin], [], [], timeout)
    key = sys.stdin.read(1) if rlist else ''
    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
    return key

if __name__ == '__main__':
    settings = termios.tcgetattr(sys.stdin)
    rospy.init_node('arac_sur', anonymous=True)
    pub = rospy.Publisher('/cmd_vel', Twist, queue_size=5)

    lin = 0.0
    ang = 0.0
    max_lin = 4.0
    max_ang = 1.0
    step_lin = 0.4
    step_ang = 0.15

    print(MSG)
    try:
        rate = rospy.Rate(10)
        while not rospy.is_shutdown():
            k = get_key(settings, 0.1).lower()
            if k == 'w':
                lin = min(max_lin, lin + step_lin)
            elif k == 's':
                lin = max(-2.0, lin - step_lin)
            elif k == 'a':
                ang = min(max_ang, ang + step_ang)
            elif k == 'd':
                ang = max(-max_ang, ang - step_ang)
            elif k == 'x':
                ang = 0.0
            elif k == ' ':
                lin = 0.0
                ang = 0.0
            elif k == 'q' or k == '\x03':
                break

            t = Twist()
            t.linear.x = lin
            t.angular.z = ang
            pub.publish(t)
            sys.stdout.write(f"\rHız: {lin:+.2f} m/s | Dönüş: {ang:+.2f} rad/s   ")
            sys.stdout.flush()
            rate.sleep()
    finally:
        pub.publish(Twist())
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
        print("\nDurduruldu.")
