#!/usr/bin/env python3
"""Offline geometry regression. No DDS, hardware or simulator process."""
import math
from pathlib import Path
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as E

import numpy as np
from scipy.spatial.transform import Rotation
import xacro
import yaml

import sync_pro as sync


class GeometryTest(unittest.TestCase):
    def setUp(self):
        generated = sync.render()
        self.u = E.fromstring(generated[sync.URDF])
        self.s = E.fromstring(generated[sync.SDF]).find('model')
        self.transforms = {'base_footprint': np.eye(4)}
        for j in self.u.findall('joint'):
            o = j.find('origin')
            m = np.eye(4)
            m[:3, :3] = Rotation.from_euler('xyz', sync.numbers(o.get('rpy','0 0 0'))).as_matrix()
            m[:3, 3] = sync.numbers(o.get('xyz'))
            self.transforms[j.find('child').get('link')] = self.transforms[j.find('parent').get('link')] @ m

    def test_generated_files_are_current(self):
        for path, text in sync.render().items():
            self.assertEqual(path.read_text(), text, str(path))

    def test_model_link_poses_match_urdf(self):
        for link in self.s.findall('link'):
            if link.get('name') == 'base_footprint':
                continue
            vals = sync.numbers(link.findtext('pose'))
            t = self.transforms[link.get('name')]
            np.testing.assert_allclose(vals[:3], t[:3, 3], atol=1e-11)
            np.testing.assert_allclose(Rotation.from_euler('xyz',vals[3:]).as_matrix(),t[:3,:3],atol=1e-11)
            body = self.u.find(f"link[@name='{link.get('name')}']")
            for tag in ('visual', 'collision', 'inertial'):
                dest,src = link.find(tag),body.find(tag)
                if dest is None or src is None:
                    continue
                got = sync.numbers(dest.findtext('pose'))
                origin = src.find('origin')
                want = sync.numbers(origin.get('xyz')) + sync.numbers(origin.get('rpy','0 0 0'))
                np.testing.assert_allclose(got,want,atol=1e-11)

    def test_optical_axes_and_position(self):
        t = self.transforms['camera_depth_optical_frame']
        expected = self.transforms['camera_link'].copy()
        point = sync.numbers(self.s.find("link[@name='camera_link']/sensor/pose").text)
        np.testing.assert_allclose(t[:3,3],expected[:3,3]+expected[:3,:3]@point[:3],atol=1e-11)
        # optical +Z -> robot forward, +X -> robot right, +Y -> robot down
        np.testing.assert_allclose(expected[:3,:3].T@t[:3,:3],[[0,0,1],[-1,0,0],[0,-1,0]],atol=1e-11)

    def test_hardware_frames_not_duplicated(self):
        root=E.fromstring(xacro.process_file(str(sync.SOURCE),mappings={'namespace':'test/'}).toxml())
        self.assertIsNotNone(root.find("link[@name='test/base_scan']"))
        self.assertIsNone(root.find("link[@name='test/camera_depth_optical_frame']"))

    def test_sensor_envelope_and_projection(self):
        cfg=yaml.safe_load(sync.SOURCE.with_name('pro_geometry.yaml').read_text())
        lid=cfg['lidar']
        body=self.u.find("link[@name='base_scan']/collision")
        top=self.transforms['base_scan'][2,3]+float(body.find('origin').get('xyz').split()[2])+float(body.find('geometry/cylinder').get('length'))/2
        self.assertAlmostEqual(top,lid['shell_top_z'])
        camera=self.s.find("link[@name='camera_link']/sensor/camera")
        h=float(camera.findtext('horizontal_fov'))
        vertical=2*math.atan(math.tan(h/2)*cfg['camera']['height']/cfg['camera']['width'])
        self.assertAlmostEqual(math.degrees(vertical),cfg['camera']['vfov_deg'],places=8)
        c=self.u.find("link[@name='camera_link']/collision")
        front=self.transforms['camera_link'][0,3]+float(c.find('origin').get('xyz').split()[0])+float(c.find('geometry/box').get('size').split()[0])/2
        self.assertAlmostEqual(front-lid['x'],cfg['camera']['front_from_lidar_x'])

    def test_calibration_and_cosmetic_parts(self):
        for name, height, degrees in [('base_scan', .206, [0, 0, 0]),
                                      ('camera_link', .1738, [.18, .41, 0])]:
            tf = self.transforms[name]
            self.assertAlmostEqual(tf[2, 3], height)
            np.testing.assert_allclose(tf[:3, :3], Rotation.from_euler(
                'xyz', degrees, degrees=True).as_matrix(), atol=1e-10)
            u = self.u.find(f"link[@name='{name}']")
            s = self.s.find(f"link[@name='{name}']")
            self.assertEqual(len(s.findall('collision')), 1)
            self.assertEqual(len(s.findall('sensor')), 1)
            self.assertGreaterEqual(len(u.findall('visual')), 8)
            self.assertEqual(len(s.findall('visual')), len(u.findall('visual')))
            for v in u.findall('visual'):
                tag = v.get('name')
                matches = s.findall(f"visual[@name='{tag}']")
                self.assertEqual(len(matches), 1)
                dst = matches[0]
                o = v.find('origin')
                np.testing.assert_allclose(sync.numbers(dst.findtext('pose')),
                    sync.numbers(o.get('xyz')) + sync.numbers(o.get('rpy')), atol=1e-10)
                shape = v.find('geometry')[0]
                for key, val in shape.attrib.items():
                    np.testing.assert_allclose(sync.numbers(dst.findtext(
                        f'geometry/{shape.tag}/{key}')), sync.numbers(val), atol=1e-10)
                color = v.find('material').get('name')
                rgba = self.u.find(f"material[@name='{color}']/color").get('rgba')
                self.assertEqual(dst.findtext('material/diffuse'), rgba)

    def test_inertias_and_ground_contact(self):
        for link in self.s.findall('link'):
            i=link.find('inertial/inertia')
            if i is None:
                continue
            def val(k): return float(i.findtext(k,'0'))
            matrix=np.array([[val('ixx'),val('ixy'),val('ixz')],[val('ixy'),val('iyy'),val('iyz')],[val('ixz'),val('iyz'),val('izz')]])
            eig=np.linalg.eigvalsh(matrix)
            self.assertGreater(eig[0],0)
            self.assertLessEqual(eig[-1],sum(eig[:2])+1e-10)
        for name in ('wheel_left_link','wheel_right_link'):
            r=float(self.u.find(f"link[@name='{name}']/collision/geometry/cylinder").get('radius'))
            self.assertAlmostEqual(self.transforms[name][2,3],r)


if __name__ == '__main__':
    unittest.main(verbosity=2)
