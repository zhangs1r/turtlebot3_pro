#!/usr/bin/env python3
"""Headless static-scene test, isolated ROS and Gazebo, no velocity publisher."""
import os
from pathlib import Path
import signal
import socket
import subprocess
import tempfile
import time
from xml.etree import ElementTree as ET

import numpy as np
from ament_index_python.packages import get_package_share_directory as share


def setup():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    os.environ.update(ROS_DOMAIN_ID='87', ROS_LOCALHOST_ONLY='1',
                      GAZEBO_MASTER_URI=f'http://127.0.0.1:{port}', GAZEBO_IP='127.0.0.1',
                      GAZEBO_MODEL_DATABASE_URI='', LIBGL_ALWAYS_SOFTWARE='1',
                      RMW_IMPLEMENTATION='rmw_cyclonedds_cpp',
                      GAZEBO_MODEL_PATH=share('turtlebot3_gazebo')+'/models')
    os.environ.pop('ROS_DISCOVERY_SERVER',None)
    # Small UDP fragments work with the default WSL loopback socket buffer.
    # Local process environment only, no host-wide sysctl changes.
    os.environ['CYCLONEDDS_URI'] = ('<CycloneDDS><Domain><General>'
        '<MaxMessageSize>1400B</MaxMessageSize><FragmentSize>1280B</FragmentSize>'
        '</General></Domain></CycloneDDS>')


def world_file(root):
    sdf = Path(share('turtlebot3_pro_gazebo'))/'models/turtlebot3_burger_pro/model.sdf'
    robot = ET.parse(sdf).getroot().find('model')
    # Keep sensors and joint state feedback, never load a drive plugin.
    for plugin in robot.findall('plugin'):
        if plugin.get('filename') != 'libgazebo_ros_joint_state_publisher.so':
            robot.remove(plugin)
    scene=ET.fromstring('<sdf version="1.6"><world name="profile_check"/></sdf>')
    world=scene.find('world')
    world.append(robot)
    for name,x,y,z,a,b,h in [('floor',0,0,-.05,5,5,.1),('far',1.525,0,.5,.05,3,1),
                            ('low',.625,0,.05,.05,.20,.10),('tall',.625,.29,.175,.05,.20,.35)]:
        m=ET.SubElement(world,'model',name=name)
        ET.SubElement(m,'static').text='true'
        ET.SubElement(m,'pose').text=f'{x} {y} {z} 0 0 0'
        link=ET.SubElement(m,'link',name='body')
        for kind in ('collision','visual'):
            obj=ET.SubElement(link,kind,name=kind)
            ET.SubElement(ET.SubElement(ET.SubElement(obj,'geometry'),'box'),'size').text=f'{a} {b} {h}'
    path=root/'profile.world'
    ET.ElementTree(scene).write(path)
    return path


def main():
    if not __debug__:
        raise RuntimeError('Run without Python optimization to enable validation')
    setup()
    import rclpy
    from rclpy.qos import qos_profile_sensor_data as qos
    from sensor_msgs.msg import Image, LaserScan, CameraInfo
    rclpy.init()
    node=rclpy.create_node('pro_static_validation')
    from rosgraph_msgs.msg import Clock
    clock=[]
    node.create_subscription(Clock,'/clock',lambda m:clock.append(m.clock.sec),qos)
    received={}
    def subscribe(topic):
        def add(msg): received[topic]=msg
        return add
    for suffix,kind in [('scan',LaserScan),('camera/color/image_raw',Image),
                        ('camera/aligned_depth_to_color/image_raw',Image),
                        ('camera/aligned_depth_to_color/camera_info',CameraInfo)]:
        node.create_subscription(kind,'/'+suffix,subscribe(suffix),10)
    with tempfile.TemporaryDirectory(prefix='tb3-sim-') as d:
        proc=subprocess.Popen(['gzserver','-s','libgazebo_ros_init.so',str(world_file(Path(d)))],
                              start_new_session=True)
        try:
            end=time.monotonic()+30
            while time.monotonic()<end and proc.poll() is None:
                rclpy.spin_once(node,timeout_sec=.2)
                if len(received)==4 and all(m.header.stamp.sec>=1 for m in received.values()): break
            assert proc.poll() is None, 'gzserver exited before validation'
            assert len(received) == 4 and all(m.header.stamp.sec >= 1 for m in received.values()), (
                'Missing or early sensor messages', {k: v.header.stamp.sec for k, v in received.items()})
            for topic in received:
                assert node.count_publishers('/' + topic) == 1, f'Ambiguous publisher: {topic}'
            scan = received['scan']
            color = received['camera/color/image_raw']
            depth = received['camera/aligned_depth_to_color/image_raw']
            ci = received['camera/aligned_depth_to_color/camera_info']
            assert scan.header.frame_id == 'base_scan' and len(scan.ranges) == 1600
            assert np.allclose([scan.range_min, scan.range_max], [.2, 12])
            assert all(m.header.frame_id == 'camera_depth_optical_frame' for m in (color, depth, ci))
            assert all((m.width, m.height) == (640, 480) for m in (color, depth, ci))
            assert depth.encoding == '32FC1' and depth.step == depth.width * 4
            assert color.encoding in ('rgb8', 'bgr8') and color.step == color.width * 3
            assert len(color.data) == color.step * color.height
            assert 590 < ci.k[0] < 625
            def ray(angle):
                i=round((angle-scan.angle_min)/scan.angle_increment)
                return float(np.median(scan.ranges[i-5:i+6]))
            z=np.frombuffer(depth.data,dtype=np.float32).reshape(depth.height,depth.width)
            front=float(np.nanmedian(z[235:245,315:325]))
            low=float(np.nanmedian(z[323:333,315:325]))
            print(f'base_scan: {len(scan.ranges)} rays, {scan.range_min:.2f}..{scan.range_max:.2f} m')
            print(f'Lidar: wall {ray(0):.4f} m, tall panel at 0.43 rad {ray(.43):.4f} m')
            print(f'{depth.header.frame_id}: {depth.width}x{depth.height}, {color.encoding}, '
                  f'{depth.encoding}, fx {ci.k[0]:.3f} px')
            print(f'Depth: wall {front:.4f} m, low panel {low:.4f} m')
            assert 1.45 < ray(0) < 1.62 and .60 < ray(.43) < .78
            assert 1.38<front<1.53 and .51<low<.60
            print('PASS: low panel depth, high panel and far wall range')
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGINT)
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL);proc.wait()
            node.destroy_node();rclpy.shutdown()


if __name__=='__main__': main()
