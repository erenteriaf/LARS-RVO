import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
import os
from unittest.mock import patch
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
import controller as c
import install as installer

CFG=dict(robot='robot2',mode='slam',lidar_serial='0001',mcu_serial='mcu',image='swan/slam:2.6.10',
         laser_yaw=3.14159,laser_z=0.1125,odom_topic='/robot2/odom',domain_id=0)
FOUND=[dict(dev='/dev/ttyUSB1',serial='0001',vendor='10c4',product='ea60',usb='/sys/usb/a'),
       dict(dev='/dev/ttyUSB0',serial='mcu',vendor='10c4',product='ea60',usb='/sys/usb/b')]

class PackageTests(unittest.TestCase):
    def test_driver_identical_to_hardware_tested_source(self):
        manifest=json.loads((BASE/'PROVENANCE.json').read_text())
        for name,digest in manifest['driver_sha256'].items():
            self.assertEqual(hashlib.sha256((BASE/'driver'/name).read_bytes()).hexdigest(),digest)
    def test_swapped_tty_numbers_still_selects_by_serial(self):
        d=copy.deepcopy(FOUND);d[0]['dev'],d[1]['dev']=d[1]['dev'],d[0]['dev']
        lidar,mcu=c.select_pair(d,'0001','mcu')
        self.assertEqual(lidar['dev'],'/dev/ttyUSB0');self.assertEqual(mcu['dev'],'/dev/ttyUSB1')
    def test_duplicate_serial_rejected(self):
        with self.assertRaises(ValueError): c.select_pair(FOUND+[FOUND[0]],'0001','mcu')
    def test_missing_mcu_rejected(self):
        with self.assertRaises(ValueError): c.select_pair(FOUND[:1],'0001','mcu')
    def test_same_device_rejected(self):
        with self.assertRaises(ValueError): c.select_pair(FOUND,'0001','0001')
    def test_shared_legacy_container_requires_explicit_allow_and_unused_port(self):
        container={'Name':'/rosdev','HostConfig':{'Devices':[], 'Privileged':True},'Mounts':[]}
        for allow,openers,expected in [([],[],['rosdev']),(['rosdev'],[],[]),(['rosdev'],['/proc/1/fd/3'],['rosdev'])]:
            with self.subTest(allow=allow,openers=openers), patch.object(c,'run',side_effect=[
                subprocess.CompletedProcess([],0,'id1',''),
                subprocess.CompletedProcess([],0,json.dumps([container]),'')]), \
                patch.object(c,'shared_container_openers',return_value=openers):
                self.assertEqual(c.conflicts('/dev/ttyUSB1',allow_shared=allow),expected)

    def test_namespace_and_geometries_validation(self):
        c.validate(CFG)
        for key,value in [('robot','../robot2'),('laser_yaw',float('nan')),('domain_id',233),
                          ('odom_topic','/odom; reboot'),('image','--privileged')]:
            with self.subTest(key=key),self.assertRaises(ValueError): c.validate(dict(CFG,**{key:value}))
    def test_container_only_maps_lidar_and_expected_namespace(self):
        a=c.command(CFG,'/dev/ttyUSB7')
        self.assertNotIn('--privileged',a)
        self.assertEqual(a.count('--device'),1)
        self.assertIn('/dev/ttyUSB7:/dev/rplidar:rwm',a)
        self.assertIn('ROBOT=robot2',a);self.assertIn('ODOM_TOPIC=/robot2/odom',a)
        self.assertIn('LASER_YAW=3.14159',a)
    def test_udev_exact_serial_not_all_cp210x(self):
        rule=installer.udev_rule('0001')
        self.assertIn('ATTRS{serial}=="0001"',rule)
        with self.assertRaises(ValueError): installer.udev_rule('0001"; RUN+=evil')
    def test_old_settings_are_data_not_shell(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'slam_setup').mkdir()
            (p/'slam_setup/slam.env').write_text('ROBOT=robot2\nLASER_YAW=3.14159\nODOM_TOPIC=/robot2/odom\nWS=$(touch /tmp/NEVER)\n')
            self.assertEqual(installer.legacy_values(p),dict(ROBOT='robot2',LASER_YAW='3.14159',ODOM_TOPIC='/robot2/odom'))
    def test_manifest_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'x').write_text('abc')
            (p/'SHA256SUMS').write_text(hashlib.sha256(b'abc').hexdigest()+'  x\n')
            installer.verify_manifest(p)
            (p/'x').write_text('changed')
            with self.assertRaises(ValueError): installer.verify_manifest(p)
    def test_manifest_rejects_escape_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'x').symlink_to('/etc/passwd')
            (p/'SHA256SUMS').write_text('0'*64+'  x\n')
            with self.assertRaises(ValueError): installer.verify_manifest(p)
    def test_install_failure_rolls_back_package_and_keeps_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            config=dict(CFG,image_id='sha256:test',owner='swarm02',version='1.0.2')
            owner=SimpleNamespace(pw_dir=str(p/'home'),pw_uid=os.getuid(),pw_gid=os.getgid())
            args=SimpleNamespace(check=False,replace_legacy=False,disable_gpsd=False,user='swarm02',no_start=False)
            failed=[False]
            def command(args,**kw):
                if args==['systemctl','start','swan-lidar.service'] and not failed[0]:
                    failed[0]=True
                    raise subprocess.CalledProcessError(1,args)
                return subprocess.CompletedProcess(args,1 if args[:2]==['docker','inspect'] else 0,'','')
            with patch.object(installer,'preflight',return_value=(config,owner,{},None)), \
                 patch.object(installer.os,'geteuid',return_value=0), \
                 patch.object(installer,'DEST',p/'opt'),patch.object(installer,'CONFIG',p/'etc/config.json'), \
                 patch.object(installer,'STATE',p/'state'),patch.object(installer,'UNIT',p/'unit'), \
                 patch.object(installer,'RULE',p/'rule'),patch.object(installer,'WRAPPER',p/'wrapper'), \
                 patch.object(installer,'devices',return_value=FOUND),patch.object(installer,'run',side_effect=command):
                with self.assertRaises(subprocess.CalledProcessError): installer.install(args)
            self.assertFalse((p/'opt').exists())
            self.assertFalse((p/'unit').exists())
            self.assertFalse((p/'etc/config.json').exists())
            backup=list((p/'state').glob('backup-*/installation.json'))
            self.assertEqual(len(backup),1)
            self.assertTrue(json.loads(backup[0].read_text())['restored'])

    def test_restore_respects_prior_services(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);b=p/'backup';b.mkdir()
            (b/'installation.json').write_text(json.dumps(dict(changed_services={
                'gpsd.service':{'enabled':'masked','active':'inactive'},
                'lidar-continuo.service':{'enabled':'enabled','active':'active'}},
                old_container={'running':True,'restart':'on-failure:3'})))
            fake=lambda args,**kw: subprocess.CompletedProcess(args,1,'','')
            with patch.object(installer,'DEST',p/'opt'),patch.object(installer,'CONFIG',p/'etc/config.json'), \
                 patch.object(installer,'UNIT',p/'unit'),patch.object(installer,'RULE',p/'rule'), \
                 patch.object(installer,'WRAPPER',p/'wrapper'),patch.object(installer,'run',side_effect=fake) as run:
                installer.restore(b)
            commands=[call[0][0] for call in run.call_args_list]
            self.assertNotIn(['systemctl','unmask','gpsd.service'],commands)
            self.assertIn(['systemctl','enable','lidar-continuo.service'],commands)
            self.assertIn(['docker','update','--restart=on-failure:3','slam'],commands)

if __name__=='__main__':unittest.main()
