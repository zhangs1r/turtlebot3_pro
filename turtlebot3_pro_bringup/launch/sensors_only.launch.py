"""Optional sensor capture entry point. No OpenCR node, navigation or cmd bridge.

Does not start a second robot_state_publisher by default. If no base TF provider
is running, use publish_description:=true. Never combine two base_scan parents.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration as LC, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def include(package, filename, arguments, enabled):
    # Resolve optional drivers only when their include action is enabled.
    path = PathJoinSubstitution([FindPackageShare(package), 'launch', filename])
    return IncludeLaunchDescription(PythonLaunchDescriptionSource(path),
                                    launch_arguments=arguments.items(), condition=IfCondition(enabled))


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('start_camera', default_value='true'),
        DeclareLaunchArgument('start_lidar', default_value='true'),
        DeclareLaunchArgument('publish_description', default_value='false'),
        DeclareLaunchArgument('lidar_serial_port', default_value='/dev/ttyUSB0'),
        DeclareLaunchArgument('lidar_serial_baudrate', default_value='256000'),
        DeclareLaunchArgument('lidar_scan_mode', default_value='Sensitivity'),
        DeclareLaunchArgument('depth_profile', default_value='640,480,15'),
        DeclareLaunchArgument('color_profile', default_value='640,480,15'),
        include('turtlebot3_pro_bringup', 'description_only.launch.py', {
            'use_sim_time':'false', 'sim_optical':'false'
        }, LC('publish_description')),
        include('rplidar_ros', 'rplidar_a2m12_launch.py', {
            'channel_type':'serial', 'serial_port':LC('lidar_serial_port'),
            'serial_baudrate':LC('lidar_serial_baudrate'), 'scan_mode':LC('lidar_scan_mode'),
            'frame_id':'base_scan', 'inverted':'false', 'angle_compensate':'true'
        }, LC('start_lidar')),
        include('realsense2_camera', 'rs_launch.py', {
            'camera_name':'camera', 'camera_namespace':'',
            'enable_color':'true', 'enable_depth':'true',
            'depth_module.depth_profile':LC('depth_profile'),
            'rgb_camera.color_profile':LC('color_profile'),
            'publish_tf':'true', 'align_depth.enable':'true',
            'temporal_filter.enable':'false', 'hole_filling_filter.enable':'false',
            'pointcloud.enable':'false', 'initial_reset':'false',
            'enable_accel':'false', 'enable_gyro':'false'
        }, LC('start_camera'))
    ])
