"""Synthetic preview checks extracted from test_scene.py."""
import sys, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent/'kernel'))

class RiflePreview(unittest.TestCase):
    def test_visible_attachments_follow_pose(self):
        from hio4_source_scan import parse
        from hio4_mesh_preview import attachment_parts
        from scene_transform import IDENTITY
        from unittest.mock import Mock
        nodes=parse("""
            attach = { name = "rifle2" Left_Hand_node = "left" }
            attach = { name = "rifle1" Right_Hand_node = "weapon" }
            attach = { name = "rifle3" mid_back_node = "back" }
            attach = { name = "rifle4" Root_node_2 = "root" }
        """)
        graph=Mock()
        graph.effective.side_effect=lambda kind,n: (dict(nodes=parse('pdxmesh = "gun" scale = 0.5'))
            if kind=='entity' else dict(nodes=parse('file = "gun.mesh"'),relative='gfx/items.gfx'))
        graph.file.return_value=dict(path='gun.mesh',relative='gfx/guns/gun.mesh')
        joints=['Right_Hand_node','Left_Hand_node','mid_back_node','Root_node_2']
        def decode(*args,**kwargs):return [dict(positions=[2.,0.,0.],normals=[1.,0.,0.])]
        with patch('hio4_mesh_preview.read_pdx_tree'),patch('hio4_mesh_preview.decode_mesh',side_effect=decode):
            for visible,expected in zip(joints,['weapon','left','back','root']):
                points={'bone/'+j:dict(pa=j,posed=(IDENTITY,(2.,3.,4.),float(j==visible))) for j in joints}
                warnings=[]
                parts=attachment_parts(graph,nodes+nodes,points,warnings)
                self.assertFalse(warnings)
                self.assertEqual([p['attachment'] for p in parts],[expected])
                self.assertEqual(parts[0]['_texture_source'],'gfx/guns/gun.mesh')
                self.assertEqual(parts[0]['positions'],[3.,3.,-4.])
            points['locator/belt']={}
            other=parse('attach={name=pouch belt=bag}')
            parts=attachment_parts(graph,nodes+other,points,warnings)
            self.assertEqual([p['attachment'] for p in parts],['root','bag'])
            self.assertEqual(attachment_parts(graph,other,points,warnings,parents=('bag',)),[])
            self.assertIn('循环',warnings[-1])
            self.assertEqual(attachment_parts(graph,other+parse('attach={name=pouch belt=x}'),points,warnings),[])
            self.assertIn('不唯一',warnings[-1])
            self.assertEqual(attachment_parts(graph,other,{},warnings),[])
            self.assertIn('缺少挂点',warnings[-1])

    def test_nested_attachment_transform_and_texture_origin(self):
        from hio4_mesh_preview import attachment_parts
        from hio4_source_scan import parse
        from unittest.mock import Mock
        graph=Mock()
        def entity(kind,name):
            if kind=='pdxmesh':return dict(nodes=parse('file="'+name+'.mesh"'),relative='gfx/root.gfx')
            code='pdxmesh='+name
            if name=='bag':code+=' scale=2 attach={name=clip hook=tool}'
            return dict(nodes=parse(code))
        graph.effective.side_effect=entity
        graph.file.side_effect=lambda name,_:dict(path=name,relative='gfx/'+name)
        tree=dict(children=[dict(name='locator',children=[dict(name='hook',props=dict(p=[3,0,0]))])])
        def decode(*args,**kw):return [dict(positions=[1.,0.,0.],normals=[])]
        warnings=[]
        with patch('hio4_mesh_preview.read_pdx_tree',return_value=tree),patch('hio4_mesh_preview.decode_mesh',side_effect=decode):
            result=attachment_parts(graph,parse('attach={belt=bag}'),{'locator/belt':dict(p=[4,0,0])},warnings)
        self.assertFalse(warnings)
        self.assertEqual([(p['_texture_source'],p['positions'][0]) for p in result],
                         [('gfx/bag.mesh',6.),('gfx/tool.mesh',12.)])

    def test_empty_submesh_preserves_slot_indices(self):
        from hio4_mesh_preview import decode_mesh
        empty=dict(name='mesh',props={},children=[])
        visible=dict(name='mesh',props=dict(p=[0.,0.,0.],tri=[0,0,0]),children=[])
        tree=dict(children=[dict(name='object',children=[dict(name='body',children=[empty,visible])])])
        self.assertEqual([p['index'] for p in decode_mesh('',tree=tree)],[1])
        visible['props']['tri']=[0,1,2]
        with self.assertRaisesRegex(ValueError,'索引'):decode_mesh('',tree=tree)

    def test_nested_clip_by_id_and_clone(self):
        from tempfile import TemporaryDirectory
        from hio4_preview_graph import PreviewGraph
        from infantry_pose import declared_idle
        from hio4_source_scan import parse
        with TemporaryDirectory() as tmp,patch('hio4_preview_graph.CACHE',Path(tmp)/'cache'):
            root=Path(tmp)
            folder=root/'gfx/models/units/clips/soldier'
            folder.mkdir(parents=True)
            (folder/'pose.asset').write_text('animation={name=base file="a.anim"} animation={name=real clone=base}')
            clip=folder/'a.anim'
            clip.write_bytes(b'@@b@')
            graph=PreviewGraph(root)
            body=parse('state={name=idle animation=rare chance=1} state={name=idle animation=ready chance=10}')
            mesh=parse('animation={id=ready type=real}')
            actual=declared_idle(root/'gfx/other/body.mesh',nodes=mesh,graph=graph,entity=body)
            self.assertEqual(actual,clip)
            self.assertIn(clip,{Path(p) for p in graph.used})

    def test_preview_weight_limits(self):
        from infantry_pose import skin,infantry
        from scene_transform import IDENTITY,ZERO
        self.assertTrue(infantry(['back_mid_head','LeftHand','RightHand']))
        skin_data={'ix':[0,-1,-1,-1],'w':[.91,0.,0.,0.]}
        args=({'children':[dict(name='skin',props=skin_data)]},[1.,0.,0.],[],{0:(IDENTITY,ZERO,1.)})
        with self.assertRaises(ValueError):skin(*args)
        self.assertEqual(skin(*args,normalize=True)[0],[1.,0.,0.])
        skin_data['w'][1]=-8e-9
        self.assertEqual(skin(*args,normalize=True)[0],[1.,0.,0.])
        with self.assertRaises(ValueError):skin(*args)
        for bad in [-1.,-1e-5,1.01,float('nan')]:
            skin_data['w'][0]=bad
            with self.assertRaises(ValueError):skin(*args,normalize=True)

if __name__=='__main__':unittest.main()
