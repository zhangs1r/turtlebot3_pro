#!/bin/bash
set -eo pipefail
cd "$HOME/tb3pro_validation_ws"
source checks/env.bash
export OPENBLAS_NUM_THREADS=1
python3 - <<'PY'
import os,signal,subprocess,sys,tempfile,pathlib,time
from pathlib import Path
if not Path('/dev/ttyUSB0').exists() or not any('10c4'==p.read_text().strip().lower() for p in Path('/sys/class/tty/ttyUSB0/device').resolve().parents for p in [p/'idVendor'] if p.exists()): raise SystemExit('Check lidar port')
if any(any(n in p.read_text().lower() for n in ['rplidar','realsense','robot_state_pub','turtlebot3_node','controller_mana','nav2_controller']) for p in Path('/proc').glob('[0-9]*/comm') if os.access(p,os.R_OK)): raise SystemExit('Existing drivers; aborting')
import rclpy
rclpy.init(); n=rclpy.create_node('pro_preflight'); rclpy.spin_once(n,timeout_sec=1.2)
if any(n.count_publishers(t) for t in ['/scan','/tf_static','/camera/color/image_raw','/cmd_vel']): raise SystemExit('ROS domain busy')
n.destroy_node(); rclpy.shutdown()
with tempfile.TemporaryFile(mode='w+') as log:
    proc=subprocess.Popen(['ros2','launch','turtlebot3_pro_bringup','sensors_only.launch.py','publish_description:=true'],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    try: subprocess.run([sys.executable,'checks/probe.py'],check=True,timeout=40)
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
            try: proc.wait(12)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGTERM); proc.wait(5)
        log.seek(0); text=log.read(); print('USB warnings',text.count('control_transfer returned error'),'unsupported launch warnings',text.count('is not supported.'),'driver clean exits',text.count('process has finished cleanly'))
PY
