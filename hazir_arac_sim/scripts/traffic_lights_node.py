#!/usr/bin/env python3
import rospy
from gazebo_msgs.msg import ModelState
from gazebo_msgs.srv import SetModelState
from std_msgs.msg import String

GREEN_S = 15.0
YELLOW_S = 3.0
RED_S = 18.0
CYCLE_S = GREEN_S + YELLOW_S + RED_S  # 36.0 s

GROUPS = {
    "tl_main": {
        "center": (54.0, 38.0),
        "has_secondary": True,
    },
    "tl_crosswalk": {
        "center": (72.0, 38.0),
        "has_secondary": False,
    },
    "tl_north": {
        "center": (54.0, 86.0),
        "has_secondary": True,
    },
}

COLORS = ("red", "yellow", "green")


def compute_states(elapsed):
    t = elapsed % CYCLE_S
    if t < GREEN_S:
        return "GREEN", "RED"
    if t < GREEN_S + YELLOW_S:
        return "YELLOW", "RED"
    if t < GREEN_S + YELLOW_S + GREEN_S:
        return "RED", "GREEN"
    return "RED", "YELLOW"


def make_state(model_name, x, y, z):
    ms = ModelState()
    ms.model_name = model_name
    ms.reference_frame = "world"
    ms.pose.position.x = x
    ms.pose.position.y = y
    ms.pose.position.z = z
    ms.pose.orientation.w = 1.0
    return ms


def apply_visuals(set_srv, primary_state, secondary_state):
    p_active = primary_state.lower()
    s_active = secondary_state.lower()
    for tl_id, info in GROUPS.items():
        cx, cy = info["center"]
        for c in COLORS:
            z = 0.0 if c == p_active else -20.0
            try:
                set_srv(make_state(f"tl_{tl_id}_primary_{c}", cx, cy, z))
            except rospy.ServiceException as exc:
                rospy.logwarn_throttle(5.0, f"set_model_state hatasi ({tl_id} primary): {exc}")
        if info["has_secondary"]:
            for c in COLORS:
                z = 0.0 if c == s_active else -20.0
                try:
                    set_srv(make_state(f"tl_{tl_id}_secondary_{c}", cx, cy, z))
                except rospy.ServiceException as exc:
                    rospy.logwarn_throttle(5.0, f"set_model_state hatasi ({tl_id} secondary): {exc}")


def main():
    rospy.init_node("traffic_lights_node", anonymous=False)

    pubs = {
        tl_id: rospy.Publisher(f"/traffic_lights/{tl_id}/state", String, queue_size=10, latch=True)
        for tl_id in GROUPS
    }

    rospy.loginfo("Gazebo /gazebo/set_model_state servisi bekleniyor...")
    set_srv = None
    while not rospy.is_shutdown():
        try:
            rospy.wait_for_service("/gazebo/set_model_state", timeout=2.0)
            set_srv = rospy.ServiceProxy("/gazebo/set_model_state", SetModelState)
            break
        except rospy.ROSException:
            continue

    if rospy.is_shutdown() or set_srv is None:
        return

    # Sim saatinin 0'dan buyuk olmasini bekle
    while not rospy.is_shutdown() and rospy.get_time() <= 0.0:
        rospy.sleep(0.05)

    start_t = rospy.get_time()
    last_pair = (None, None)
    last_pub = -1.0
    rate = rospy.Rate(10)

    rospy.loginfo("Trafik isiklari baslatildi (G=15s, Y=3s, R=18s).")
    while not rospy.is_shutdown():
        elapsed = rospy.get_time() - start_t
        p_st, s_st = compute_states(elapsed)

        if (p_st, s_st) != last_pair:
            apply_visuals(set_srv, p_st, s_st)
            last_pair = (p_st, s_st)
            rospy.loginfo(f"Faz degisti (t={elapsed:.1f}s): primary={p_st}, secondary={s_st}")
            for pub in pubs.values():
                pub.publish(String(data=p_st))
            last_pub = elapsed
        elif elapsed - last_pub >= 1.0:
            for pub in pubs.values():
                pub.publish(String(data=p_st))
            last_pub = elapsed

        rate.sleep()


if __name__ == "__main__":
    main()
