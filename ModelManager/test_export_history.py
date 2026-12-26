"""Offline export history tests, including launcher refresh in a disposable home."""
import sys
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent/'kernel'))
import export_history as history
import local_mod
import mod_export
import plugin_export


class History(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.data=self.root/'data'
        self.base=self.root/'exports'
        self.base.mkdir()
        self.home=self.root/'game/mod'
        self.home.mkdir(parents=True)
        mock=patch.object(local_mod,'mod_folder',return_value=self.home)
        mock.start()
        self.addCleanup(mock.stop)
        self.project=dict(project_uid='history-A')
        self.key=local_mod.identity(self.project)
        self.state=dict(project=self.project,models=[])

    def publish(self,n,nested=False):
        with TemporaryDirectory(dir=self.base) as scratch:
            fresh=Path(scratch)/'done'
            folder=fresh/'UTT_USA_027' if nested else fresh
            mod=folder/'mod'/self.key
            mod.mkdir(parents=True)
            text=f'name="同一作品"\nversion="{n}"\n'
            (mod/'descriptor.mod').write_text(text,'utf8')
            mod.with_suffix('.mod').write_text(text+f'path="mod/{self.key}"\n','utf8')
            (mod/'test.mesh').write_bytes(b'x'*history.CHUNK+f'updated-{n}'.encode())
            (fresh/'equipment.txt').write_text(str(n))
            (fresh/'bindings.json').write_text('[]')
            (fresh/'空目录').mkdir()
            if n==2:(fresh/'only-second').touch()
            result=dict(path=str(fresh))
            if nested:result['patch']=dict(directory=str(folder))
            mod_export._publish(self.state,self.base,Path(scratch),self.key,result,history_data=self.data)
            local_mod.remember(self.data,self.project,result)
            return Path(result['path'])

    def view(self):
        return local_mod.manage(self.project,self.base,self.data,{})

    def rows(self):
        return history.summary(self.data,self.view())['rows']

    def act(self,operation,n,**extra):
        status=self.view()
        args=dict(operation=operation,number=n,path=status['path'],key=self.key,head=self.rows()[0]['id'])
        return history.update(self.state,self.data,status,{**args,**extra})

    def test_incremental_prune_lock_and_restore(self):
        dest=self.publish(1)
        local_mod.manage(self.project,self.base,self.data,dict(self.view(),operation='register'))
        self.act('lock',1)
        for n in range(2,7):self.assertEqual(self.publish(n),dest)
        self.assertEqual([r['id'] for r in self.rows()],[6,5,4,3,1])
        summary=history.summary(self.data,self.view())
        self.assertLess(summary['stored'],history.CHUNK+4096)
        with closing(sqlite3.connect(history.database(self.data,self.key,dest))) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM blocks WHERE length(payload)=?',(history.CHUNK,)).fetchone(),(1,))
            self.assertIsNone(db.execute('SELECT 1 FROM blocks WHERE payload=?',(b'updated-2',)).fetchone())
        self.assertEqual(self.act('restore',1),[])
        self.assertEqual([r['id'] for r in self.rows()],[7,6,5,4,1])
        self.assertEqual(self.rows()[0]['restored'],1)
        self.assertEqual((dest/'equipment.txt').read_text(),'1')
        self.assertTrue((dest/'空目录').is_dir())
        self.assertIn('version="1"',(self.home/(self.key+'.mod')).read_text('utf8'))
        self.assertEqual(self.view()['registeredPath'],str(dest))
        self.act('restore',6)
        self.assertEqual((dest/'equipment.txt').read_text(),'6')
        self.act('unlock',1)
        self.assertEqual([r['id'] for r in self.rows()],[8,7,6,5])
        self.assertEqual(list(self.base.iterdir()),[dest])

    def test_upgrade_auto_snapshot_and_first_write_failure(self):
        dest=self.publish(1)
        self.data=self.root/'upgraded'
        with patch.object(history,'capture',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):self.publish(2)
        self.assertEqual(self.rows()[0]['id'],0)
        self.assertEqual(self.publish(2),dest)
        self.assertEqual([r['version'] for r in self.rows()],['2','1'])
        self.act('restore',1)
        self.assertEqual((dest/'equipment.txt').read_text(),'1')

    def test_commit_failure_after_swap(self):
        dest=self.publish(1)
        real=sqlite3.connect
        class Failure(sqlite3.Connection):
            def commit(self):raise sqlite3.OperationalError('commit failed')
        with patch.object(sqlite3,'connect',side_effect=lambda *a,**kw:real(*a,**kw,factory=Failure)):
            with self.assertRaises(sqlite3.OperationalError):self.publish(2)
        self.assertEqual([r['id'] for r in self.rows()],[1])
        self.assertEqual((dest/'equipment.txt').read_text(),'1')
        self.assertEqual([dest],list(self.base.iterdir()))

    def test_nested_layout_and_old_request(self):
        dest=self.publish(1,True)
        self.publish(2,True)
        for args in [dict(head=1),dict(key='other'),dict(path=str(self.root))]:
            with self.assertRaises(ValueError):self.act('restore',1,**args)
        self.assertTrue((dest/'only-second').is_file())
        self.act('lock',1)
        self.act('restore',1)
        self.assertFalse((dest/'only-second').exists())
        self.assertEqual(self.view()['path'],str(dest/'UTT_USA_027'))
        self.assertTrue(self.rows()[-1]['locked'])

    def test_corrupt_backup_and_failed_publish(self):
        dest=self.publish(1)
        self.publish(2)
        real=plugin_export.finish_export
        def fail(src,target):
            if target==dest and src.name!='previous':raise PermissionError('busy')
            real(src,target)
        with patch.object(plugin_export,'finish_export',side_effect=fail):
            with self.assertRaises(PermissionError):self.publish(3)
            with self.assertRaises(PermissionError):self.act('restore',1)
        with closing(sqlite3.connect(history.database(self.data,self.key,dest))) as db:
            db.execute('UPDATE blocks SET payload=? WHERE payload=?',(b'bad',b'updated-1'))
            db.commit()
        with self.assertRaisesRegex(ValueError,'校验失败'):self.act('restore',1)
        self.assertEqual((dest/'equipment.txt').read_text(),'2')
        self.assertEqual([r['id'] for r in self.rows()],[2,1])
        self.assertEqual(list(self.base.iterdir()),[dest])

    def test_existing_export_and_separate_root(self):
        dest=self.publish(1)
        # Simulate upgrading from a version with no history database.
        self.data=self.root/'new-data'
        self.assertEqual(self.rows()[0]['id'],0)
        self.act('lock',0)
        self.publish(2)
        self.assertTrue(self.rows()[1]['locked'])
        self.base=self.root/'custom'
        self.base.mkdir()
        self.publish(3)
        self.assertEqual(len(self.rows()),1)
        self.assertEqual((dest/'equipment.txt').read_text(),'2')


if __name__=='__main__':unittest.main()
