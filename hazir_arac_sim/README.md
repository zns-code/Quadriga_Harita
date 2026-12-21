# hazir_arac_sim

ROS Noetic ve Gazebo 11 tabanli Robotaksi parkur simulasyon paketi.

## Gereksinimler
- Ubuntu + ROS Noetic (ros_noetic mamba/conda ortami)
- Gazebo 11

## Calistirma
mamba activate ros_noetic
source ~/catkin_ws/devel/setup.bash
roslaunch hazir_arac_sim world.launch

## Headless Mod ve RTF Olcumu
roslaunch hazir_arac_sim world.launch gui:=false
# 2. terminalde:
gz stats -p

## Dunya Dosyasini Yeniden Uretme
python3 scripts/generate_world.py

## Trafik Isigi Topic Kontrolu
rostopic list | grep traffic_lights
rostopic echo /traffic_lights/tl_main/state
