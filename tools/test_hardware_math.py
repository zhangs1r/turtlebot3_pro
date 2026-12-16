"""Offline regression for sensor readers, no driver or DDS start."""
import ast
import math
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
import numpy as np

ROOT = Path(__file__).parent

def function(name, filename, context):
    tree = ast.parse((ROOT / 'hardware' / filename).read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.Module(body=[fn], type_ignores=[]), filename, 'exec'), context)
    return context[name]

class HardwareMath(unittest.TestCase):
    def test_forward_scan(self):
        sector = function('sector','front_range.py',{'math':math})
        msg = NS(angle_min=-3.1241,angle_increment=.0034829,range_min=.15,
                 range_max=16,ranges=[float('inf')]*1800)
        j = round(-msg.angle_min / msg.angle_increment)
        msg.ranges[j] = .57
        self.assertEqual(sector(msg)[:2],(.57,[.57]))
        msg.ranges[j] = float('nan')
        self.assertEqual(sector(msg)[:2],(None,[]))
        msg.angle_increment=0
        self.assertIsNone(sector(msg))

    def test_ground_plane_recovery(self):
        ground=function('ground','probe.py',{'np':np,'math':math})
        k=np.array([391.2774658,0,323.8670044,0,391.2774658,239.7205048,0,0,1])
        r,p=np.radians([.18,.41])
        n=np.array([math.cos(p)*math.sin(r),math.cos(p)*math.cos(r),math.sin(p)])
        v,u=np.mgrid[:480,:640]
        denom=n[0]*(u-k[2])/k[0]+n[1]*(v-k[5])/k[4]+n[2]
        z=np.divide(.1738,denom,out=np.zeros_like(denom),where=denom>.01)
        z=np.where((z>.30)&(z<1.6),np.round(z*1000),0).astype(np.uint16)
        q=ground(z,k)
        self.assertIsNotNone(q)
        np.testing.assert_allclose(q[:3],[173.8,.41,.18],atol=.06)
        self.assertIsNone(ground(np.zeros((480,640),np.uint16),k))

if __name__=='__main__': unittest.main(verbosity=2)
