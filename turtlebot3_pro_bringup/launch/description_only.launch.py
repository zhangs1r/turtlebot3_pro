"""Publish the configured robot description, without drivers or motor commands.

RealSense owns its internal optical frames on hardware. Use sim_optical:=true
only when the Gazebo camera supplies the synthetic aligned projection.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    source = os.path.join(get_package_share_directory('turtlebot3_pro_description'),
                          'urdf', 'turtlebot3_burger_pro.urdf.xacro')
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='false'),
        DeclareLaunchArgument('sim_optical', default_value='false'),
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             name='pro_description', output='screen', parameters=[{
                 'use_sim_time': LaunchConfiguration('use_sim_time'),
                 'robot_description': ParameterValue(Command([
                     'xacro ', source, ' sim_optical:=', LaunchConfiguration('sim_optical')
                 ]), value_type=str)
             }])
    ])
