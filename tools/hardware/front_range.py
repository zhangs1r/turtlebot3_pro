#!/usr/bin/env python3
import sys,math,time,statistics as st,os
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan

def sector(m):
    if not m.angle_increment or not m.ranges: return None
    j=round(-m.angle_min/m.angle_increment)
    if not 0<=j<len(m.ranges): return None
    def valid(d):return math.isfinite(d) and m.range_min<=d<=m.range_max
    a=[v for i,v in enumerate(m.ranges) if abs(m.angle_min+i*m.angle_increment)<=math.radians(1)]
    good=[v for v in a if valid(v)]
    return m.ranges[j] if valid(m.ranges[j]) else None, good,len(a)
def show(d):return '无效' if d is None else '%.3f m'%d

def main():
    if len(sys.argv)>2:raise SystemExit('用法: front_range.py [板距米]')
    d=float(sys.argv[1]) if len(sys.argv)==2 else None
    if d is not None and not .25<=d<=3:raise SystemExit('请用米输入，例如 0.50')
    if os.getenv('ROS_DOMAIN_ID')!='74' or os.getenv('ROS_LOCALHOST_ONLY')!='1':raise SystemExit('请先加载 checks/env.bash')
    rclpy.init(args=[]);n=rclpy.create_node('tb3_front_range_reader');t0=time.monotonic();start=None;last=t0;printed=0;stamp=None;front=[];med=[];counts=[0,0,0,0];frames=0
    def cb(m):
        nonlocal start,last,printed,frames,stamp
        if m.header.frame_id.lstrip('/')!='base_scan':raise RuntimeError('unexpected frame '+m.header.frame_id)
        if n.count_publishers('/scan')>1:raise RuntimeError('重复 /scan 发布者')
        if stamp==m.header.stamp:return
        stamp=m.header.stamp;now=time.monotonic();last=now
        if start is None:start=now
        if now-start<.5:return
        result=sector(m)
        if result is None:raise RuntimeError('无正前方角度')
        c,g,k=result;frames+=1;counts[0]+=k;counts[1]+=len(g)
        if c is not None:front.append(c)
        md=st.median(g) if g else None
        if g:med.append(md)
        if d is not None:
            counts[2]+=sum(abs(x-d)<=.05 for x in g);counts[3]+=sum(x>d+.20 for x in g)
        if now-printed>.4:
            print('正前0°',show(c),' | ±1° 中位',show(md),' | 有效 %d/%d'%(len(g),k),flush=True);printed=now
    n.create_subscription(LaserScan,'/scan',cb,qos_profile_sensor_data)
    try:
        while rclpy.ok():
            rclpy.spin_once(n,timeout_sec=.2);now=time.monotonic()
            if now-last>8:raise SystemExit('未收到新 /scan，请检查终端 A、域或串口')
            if d is not None and start is not None and now-start>=4.5:
                total,good,hits,far=counts
                if not total or frames<20:raise SystemExit('数据不足，重测')
                pct=100*hits/total;bg=100*far/total
                print('汇总 %d帧 | 正前0°中位 %s | ±1°中位 %s | 打板 %.1f%% | 远背景 %.1f%% | 无效 %.1f%% | %s'%(frames,show(st.median(front) if front else None),show(st.median(med) if med else None),pct,bg,100*(1-good/total),'打板' if pct>=80 else '背景' if bg>=80 else '混合/待查'));break
    except (KeyboardInterrupt,rclpy.executors.ExternalShutdownException):pass
    finally:
        n.destroy_node()
        if rclpy.ok():rclpy.shutdown()
if __name__=='__main__':main()
