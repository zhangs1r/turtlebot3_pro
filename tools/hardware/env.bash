source /opt/ros/humble/setup.bash || return 1
source "$HOME/turtlebot3_ws/install/setup.bash" || return 1
source "$HOME/tb3pro_validation_ws/install/local_setup.bash" || return 1
export ROS_DOMAIN_ID=74 ROS_LOCALHOST_ONLY=1
unset ROS_DISCOVERY_SERVER
for p in turtlebot3_pro_description turtlebot3_pro_bringup; do
  if [[ $(ros2 pkg prefix "$p") != "$HOME/tb3pro_validation_ws/install/$p" ]]; then echo "Wrong overlay: $p" >&2; return 1; fi
done
