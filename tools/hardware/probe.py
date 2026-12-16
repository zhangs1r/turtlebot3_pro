"""Read only: verify live streams or measure target hit rate. No image storage."""
import os,sys,time,math,collections
import numpy as np
import rclpy, tf2_ros
from rclpy.qos import qos_profile_sensor_data as qos
from sensor_msgs.msg import CameraInfo,Image,LaserScan
assert os.environ.get('ROS_LOCALHOST_ONLY')=='1' and os.environ.get('ROS_DOMAIN_ID')=='74'
board=float(sys.argv[1]) if len(sys.argv)>1 else None
rclpy.init(); node=rclpy.create_node('pro_readonly_probe')
buf=tf2_ros.Buffer(); listener=tf2_ros.TransformListener(buf,node)
streams={'/scan':LaserScan}
for part,img in [('depth','image_rect_raw'),('color','image_raw'),('aligned_depth_to_color','image_raw')]:
    streams['/camera/'+part+'/camera_info']=CameraInfo
    streams['/camera/'+part+'/'+img]=Image
if board is not None: streams={'/scan':LaserScan}
msgs={}; times=collections.defaultdict(list); wall=collections.defaultdict(list); samples=[]; hits=[]
def receive(t,m):
    msgs[t]=m
    wall[t].append(time.monotonic())
    times[t].append(m.header.stamp.sec+1e-9*m.header.stamp.nanosec)
    if board is not None:
        a=np.asarray(m.ranges); mask=np.abs(m.angle_min+np.arange(len(a))*m.angle_increment)<=math.radians(1)
        if not mask.any(): raise ValueError('missing forward sector')
        a=a[mask]; valid=np.isfinite(a)&(a>=m.range_min)&(a<=m.range_max)
        hits.append((np.mean(valid&(abs(a-board)<.05)),np.mean(valid&(a>board+.2))))
    if t=='/camera/depth/image_rect_raw' and len(times[t])%20==10 and len(samples)<12 and m.encoding=='16UC1':
        samples.append(np.frombuffer(m.data,dtype='>u2' if m.is_bigendian else '<u2').reshape(m.height,m.step//2)[:,:m.width].copy())
for t,k in streams.items(): node.create_subscription(k,t,lambda m,t=t:receive(t,m),qos)
def ground(z,k):
    v,u=np.mgrid[300:478:5,60:580:6]; d=z[v,u]*.001; valid=(d>.30)&(d<1.6)
    x=(u-k[2])/k[0]*d; y=(v-k[5])/k[4]*d
    pts=np.column_stack((x[valid],y[valid],d[valid])); n=len(pts)
    if n<350: return None
    rng=np.random.default_rng(733); a,b,c=pts[rng.integers(n,size=(3,100))]; norms=np.cross(a-b,a-c)
    norms/=np.maximum(np.linalg.norm(norms,axis=1,keepdims=True),1e-10); norms*=np.where(norms[:,1:2]<0,-1,1)
    h=(a*norms).sum(1); good=(h>.07)&(h<.32)&(norms[:,1]>.9)
    if not np.any(good): return None
    err=abs(pts@norms[good].T-h[good]); mask=err[:,np.argmax((err<.009).sum(0))]<.009
    for _ in range(3):
        p=pts[mask]
        if len(p)<max(.45*n,320) or np.ptp(p[:,0])<.3 or np.ptp(p[:,2])<.30: return None
        mean=p.mean(0); normal=np.linalg.svd(p-mean,full_matrices=False)[2][-1]; normal*=np.sign(normal[1]); h=mean@normal
        residual=abs(pts@normal-h); mask=residual<.009
    if normal[1]<.9 or not .07<h<.32 or np.sum(mask)<320: return None
    return np.array([h*1000,math.degrees(math.asin(normal[2])),math.degrees(math.atan2(normal[0],normal[1])),np.mean(mask),1000*np.median(residual[mask])])
try:
    end=time.monotonic()+30; started=None
    while time.monotonic()<end:
        rclpy.spin_once(node,timeout_sec=.15)
        if len(msgs)==len(streams):
            if started is None: started=time.monotonic()
            if time.monotonic()-started>(4 if board is not None else 16): break
    if len(msgs)!=len(streams): raise RuntimeError('Missing: '+str(set(streams)-set(msgs)))
    if started is None: raise RuntimeError('no streams')
    bad=[]
    for t in streams:
        ts=np.array(times[t]); arr=np.array(wall[t]); warm=arr>started+(0.5 if board is not None else 3); dt=np.diff(ts[warm]); pub=node.count_publishers(t)
        print(t,'total',len(ts),'all nonpositive count',sum(np.diff(ts)<=0),'all max_gap',round(max(np.diff(ts),default=0),3),'warm nonpositive count',sum(dt<=0),'first nonpositive idx',np.where(np.diff(ts)<=0)[0][:6])
        if pub!=1 or len(dt)<8: raise RuntimeError((t,pub,len(ts),'no sustained data'))
        if not np.all(dt>0) or dt.max()>.30: bad.append(t)
        m=msgs[t]; print(t,m.header.frame_id,len(ts),'Hz %.2f max_gap %.3f'%(1/dt.mean(),dt.max()))
        if isinstance(m,Image):
            assert (m.width,m.height)==(640,480) and len(m.data)==m.step*m.height
            print(' ',m.encoding)
        if isinstance(m,CameraInfo): print(' K',list(m.k),'D',list(m.d))
    m=msgs['/scan']; print('scan:',len(m.ranges),m.range_min,m.range_max,'finite:',np.isfinite(m.ranges).sum())
    if board is not None:
        print('forward ±1 deg, target %.3f m ±50 mm; median target/farther proportions'%board,np.median(hits,axis=0),'fraction of scans with majority on target:',np.mean(np.array(hits)[:,0]>.5)); sys.exit(0)
    for frame in ('base_scan','camera_link','camera_depth_optical_frame','camera_color_optical_frame'):
        tr=buf.lookup_transform('base_footprint',frame,rclpy.time.Time()).transform
        print('TF model',frame,np.round([tr.translation.x,tr.translation.y,tr.translation.z],6))
    for part,img in [('depth','image_rect_raw'),('color','image_raw'),('aligned_depth_to_color','image_raw')]:
        t='/camera/'+part+'/'; ci=msgs[t+'camera_info']; im=msgs[t+img]; assert ci.header.frame_id==im.header.frame_id and ci.width==im.width and ci.height==im.height
    estimates=[q for z in samples if (q:=ground(z,msgs['/camera/depth/camera_info'].k)) is not None]
    print('floor candidates',len(estimates),'/',len(samples),'height_mm down_deg side_deg inlier_fraction median_resid_mm')
    if len(estimates)>=5: print('p10/median/p90',np.round(np.percentile(estimates,[10,50,90],axis=0),3))
    else: print('Insufficient flat floor; no estimate')
    if bad: raise RuntimeError(('unstable after warmup',bad))
finally:
    node.destroy_node();rclpy.shutdown()
