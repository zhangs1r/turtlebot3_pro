#!/usr/bin/env python3
"""Render the simulation URDF and update Gazebo Classic geometry from Xacro.
Default is a no-write consistency check. Run with ROS Humble sourced.
"""
import argparse
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET

import xacro
import yaml

ROOT = Path(__file__).resolve().parents[1]
URDF = ROOT / 'turtlebot3_pro_description/urdf/turtlebot3_burger_pro.urdf'
SOURCE = URDF.with_suffix('.urdf.xacro')
SDF = ROOT / 'turtlebot3_pro_gazebo/models/turtlebot3_burger_pro/model.sdf'


def values(seq):
    return ' '.join(f'{float(x):.12g}' for x in seq)


def numbers(text):
    return list(map(float, text.split()))


def set_text(root, name, value):
    elem = root.find(name)
    if elem is None:
        raise ValueError('missing ' + name)
    elem.text = str(value)


def pose(elem, xyz, rpy=(0, 0, 0)):
    node = elem.find('pose')
    if node is None:
        node = ET.Element('pose')
        elem.insert(0, node)
    node.text = values([*xyz, *rpy])


def sensor_visuals(link, description, robot):
    """Recreate every cosmetic part in link coordinates, not just visual[0]."""
    for old in link.findall('visual'):
        link.remove(old)
    for src in description.findall('visual'):
        dst = ET.Element('visual', name=src.get('name'))
        link.insert(list(link).index(link.find('sensor')), dst)
        ref = src.find('origin')
        pose(dst, numbers(ref.get('xyz')), numbers(ref.get('rpy')))
        shape = src.find('geometry')[0]
        obj = ET.SubElement(ET.SubElement(dst, 'geometry'), shape.tag)
        for key, val in shape.attrib.items():
            ET.SubElement(obj, key).text = values(numbers(val))
        label = src.find('material').get('name')
        rgba = robot.find(f"material[@name='{label}']/color").get('rgba')
        mat = ET.SubElement(dst, 'material')
        for key in ('ambient', 'diffuse'):
            ET.SubElement(mat, key).text = rgba
        ET.SubElement(mat, 'specular').text = '0.22 0.25 0.27 1'


PASSPORT = ROOT / 'docs/pro-atlas.html'


def passport(model, config):
    # Keep a single offline document. Only the live snapshot is generated;
    # historical observations and the renderer live outside this block.
    data = {'geometry': config, 'links': {}}
    for link in model.findall('link'):
        name = link.get('name')
        entry = {'pose': numbers(link.findtext('pose', '0 0 0 0 0 0')),
                 'mass': float(link.findtext('inertial/mass', '0')), 'parts': []}
        data['links'][name] = entry
        for tag in ('collision', 'visual'):
            for obj in link.findall(tag):
                shape = obj.find('geometry')[0]
                if shape.tag == 'mesh':  # Illustrate chassis without embedding third-party STLs.
                    continue
                dims = {key.tag: (lambda v: v[0] if len(v) == 1 else v)(numbers(key.text)) for key in shape}
                part = [obj.get('name'), numbers(obj.findtext('pose')), shape.tag, dims,
                        numbers(obj.findtext('material/diffuse', '0.3 0.4 0.5 1'))]
                if tag == 'collision':
                    entry['collision'] = part
                else:
                    entry['parts'].append(part)
    data['drive'] = {k: float(model.findtext(f"plugin[@name='turtlebot3_diff_drive']/{k}"))
                     for k in ('wheel_separation', 'wheel_diameter')}
    start = '<script id="snapshot" type="application/json">'
    head, tail = PASSPORT.read_text().split(start)
    _, tail = tail.split('</script>', 1)
    blob = json.dumps(data, sort_keys=True, ensure_ascii=True, indent=2).replace('<', r'\u003c')
    return head + start + '\n' + blob + '\n</script>' + tail


def render():
    config = yaml.safe_load(SOURCE.with_name('pro_geometry.yaml').read_text())
    def finite(value):
        if isinstance(value, dict):
            return all(finite(v) for v in value.values())
        if isinstance(value, list):
            return all(finite(v) for v in value)
        return isinstance(value, (int, float)) and math.isfinite(value)
    if not finite(config):
        raise ValueError('geometry values must be finite numbers')
    cam, laser = config['camera'], config['lidar']
    for value in (laser['samples'], cam['width'], cam['height']):
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError('samples and dimensions must be integers')
    for item in [cam, laser]:
        if len(item['rpy']) != 3 or not all(math.isfinite(x) for x in item['rpy']):
            raise ValueError('expected three finite angles')
    if not (0 < laser['range_min'] < laser['range_max'] and laser['samples'] >= 2
            and 0 < cam['near'] < cam['far'] and 0 < cam['vfov_deg'] < 180
            and min(cam['width'], cam['height'], cam['hz'], laser['hz'], laser['radius'],
                    laser['shell_height'], *cam['size']) > 0):
        raise ValueError('invalid sensor geometry')
    doc = xacro.process_file(str(SOURCE), mappings={'sim_optical': 'true'})
    urdf = doc.toprettyxml(indent='  ')
    u = ET.fromstring(urdf)
    s = ET.parse(SDF, ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))).getroot()
    model = s.find('model')
    joints = {j.find('child').get('link'):j for j in u.findall('joint')}
    base = numbers(joints['base_link'].find('origin').get('xyz'))
    # SDF 1.6: link pose is in model frame; joint pose relative to child.
    for link in model.findall('link'):
        name = link.get('name')
        if name == 'base_footprint':
            continue
        origin = joints[name].find('origin')
        xyz = numbers(origin.get('xyz'))
        if name != 'base_link':
            if joints[name].find('parent').get('link') != 'base_link':
                raise ValueError('unexpected parent for ' + name)
            xyz = [x+b for x,b in zip(xyz,base)]
        pose(link, xyz, numbers(origin.get('rpy')))
        joint = next(j for j in model.findall('joint') if j.findtext('child') == name)
        pose(joint, (0,0,0))
        description = u.find(f"link[@name='{name}']")
        if name in ('base_scan', 'camera_link'):
            sensor_visuals(link, description, u)
        for kind in ('collision', 'visual', 'inertial'):
            if kind == 'visual' and name in ('base_scan', 'camera_link'):
                continue
            dest, src = link.find(kind), description.find(kind)
            if dest is None or src is None:
                continue
            ref = src.find('origin')
            pose(dest, numbers(ref.get('xyz')), numbers(ref.get('rpy','0 0 0')))
            if kind == 'inertial':
                set_text(dest,'mass',src.find('mass').get('value'))
                for k,v in src.find('inertia').attrib.items():
                    set_text(dest,'inertia/'+k,v)
                continue
            shape = src.find('geometry')[0]
            if shape.tag == 'mesh':
                continue
            for k,v in shape.attrib.items():
                set_text(dest,'geometry/'+shape.tag+'/'+k,values(numbers(v)))
        if name == 'base_scan':
            ray = link.find('sensor')
            pose(ray, (0,0,0))
            set_text(ray,'update_rate',laser['hz'])
            set_text(ray,'ray/scan/horizontal/samples',laser['samples'])
            set_text(ray,'ray/scan/horizontal/max_angle',f"{math.pi-2*math.pi/laser['samples']:.12g}")
            set_text(ray,'ray/scan/horizontal/min_angle',f'{-math.pi:.12g}')
            for side in ('min','max'):
                set_text(ray,'ray/range/'+side,laser['range_'+side])
        if name == 'camera_link':
            sensor = link.find('sensor')
            pose(sensor, cam['optical_xyz'])  # Gazebo looks along +X; optical TF rotates axes only
            set_text(sensor,'update_rate',cam['hz'])
            for dim in ('width','height'):
                set_text(sensor,'camera/image/'+dim,cam[dim])
            for side in ('near','far'):
                set_text(sensor,'camera/clip/'+side,cam[side])
            hfov = 2*math.atan(math.tan(math.radians(cam['vfov_deg'])/2)*cam['width']/cam['height'])
            set_text(sensor,'camera/horizontal_fov',f'{hfov:.12g}')
            set_text(sensor,'plugin/min_depth',cam['near'])
            set_text(sensor,'plugin/max_depth',cam['far'])
    wheel = u.find("link[@name='wheel_left_link']/collision/geometry/cylinder")
    drive = model.find("plugin[@name='turtlebot3_diff_drive']")
    set_text(drive,'wheel_diameter',2*float(wheel.get('radius')))
    ys = [numbers(joints['wheel_'+side+'_link'].find('origin').get('xyz'))[1] for side in ('left','right')]
    set_text(drive,'wheel_separation',ys[0]-ys[1])
    ET.indent(s, space='  ')
    return {PASSPORT: passport(model, config), URDF:urdf, SDF:'<?xml version="1.0" ?>\n'+ET.tostring(s,encoding='unicode')+'\n'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    changed = False
    for path, text in render().items():
        if path.read_text() != text:
            changed = True
            print('update' if args.write else 'stale',path)
            if args.write:
                path.write_text(text)
    if changed and not args.write:
        raise SystemExit('Run python3 tools/sync_pro.py --write')
    print('Pro geometry synchronized')
