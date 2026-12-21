"""Synthetic preview checks extracted from test_scene.py."""
import sys, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent/'kernel'))

class RiflePreview(unittest.TestCase):
    def test_right_hand_only(self):
        from hio4_source_scan import parse
        from hio4_mesh_preview import held_weapon,weapon_parts
        from scene_transform import IDENTITY
        from unittest.mock import Mock
        nodes=parse("""
            attach = { name = "rifle2" Left_Hand_node = "left" }
            attach = { name = "rifle1" Right_Hand_node = "weapon" }
            attach = { name = "rifle3" mid_back_node = "back" }
            attach = { name = "rifle4" Root_node_2 = "root" }
        """)
        self.assertEqual(held_weapon(nodes),('rifle1','Right_Hand_node','weapon'))
        self.assertIsNone(held_weapon(nodes[:1]))
        with self.assertRaises(ValueError):
            held_weapon(nodes+parse('attach = { name = "rifle1" Right_Hand_node = "other" }'))
        with self.assertRaises(ValueError):
            weapon_parts(None,nodes,{})
        graph=Mock()
        graph.effective.side_effect=[dict(nodes=parse('pdxmesh = "gun" scale = 0.5')),
                                     dict(nodes=parse('file = "gun.mesh"'),relative='gfx/items.gfx')]
        graph.file.return_value=dict(path='gun.mesh',relative='gfx/guns/gun.mesh')
        points={'bone/Right_Hand_node':dict(pa='Right_Hand_node',posed=(IDENTITY,(2.,3.,4.),1.))}
        with patch('hio4_mesh_preview.decode_mesh',return_value=[dict(positions=[2.,0.,0.],normals=[1.,0.,0.])]):
            parts,context=weapon_parts(graph,nodes,points)
        self.assertEqual(context,'gfx/guns/gun.mesh')
        self.assertEqual(parts[0]['positions'],[3.,3.,-4.])
        self.assertEqual(parts[0]['attachment'],'weapon')

    def test_preview_weight_limits(self):
        from infantry_pose import skin,infantry
        from scene_transform import IDENTITY,ZERO
        self.assertTrue(infantry(['back_mid_head','LeftHand','RightHand']))
        skin_data={'ix':[0,-1,-1,-1],'w':[.91,0.,0.,0.]}
        args=({'children':[dict(name='skin',props=skin_data)]},[1.,0.,0.],[],{0:(IDENTITY,ZERO,1.)})
        with self.assertRaises(ValueError):skin(*args)
        self.assertEqual(skin(*args,normalize=True)[0],[1.,0.,0.])
        for bad in [-1.,1.01,float('nan')]:
            skin_data['w'][0]=bad
            with self.assertRaises(ValueError):skin(*args,normalize=True)

if __name__=='__main__':unittest.main()
