from pathlib import Path
import sys, tempfile
sys.path.insert(0,str(Path(__file__).parent/'kernel'))
from hio4_core import open_db,initialize,load,save,history_heads,undo,discard_changes

with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'history.db'
    db=open_db(path)
    initialize(db,'base')
    def change(name):
        state=load(db)
        state['project']['name']=name
        return save(db,state,'rename',state['project']['revision'])
    def move(expected,redo=False):
        rev=load(db)['project']['revision']
        state=undo(db,rev,redo=redo)
        assert state['project']['name']==expected and state['project']['revision']==rev+1
    assert history_heads(db)=={'undo':None,'redo':None}
    change('A')
    change('B')
    move('A')
    move('base')
    db.close()
    db=open_db(path)
    move('A',True)
    move('B',True)
    move('A')
    change('branch')
    assert history_heads(db)['redo'] is None
    for rev,redo in [(0,False),(load(db)['project']['revision'],True)]:
        try:undo(db,rev,redo=redo)
        except ValueError:pass
        else:raise AssertionError('unexpected history write')
    assert load(db)['project']['name']=='branch'
    move('A')
    move('base')
    checkpoint=change('explicit save')['project']['revision']
    change('temporary 1')
    rev=change('temporary 2')['project']['revision']
    for actual,point in [(rev-1,checkpoint),(rev,-1),(rev,rev)]:
        try:discard_changes(db,actual,point)
        except ValueError:pass
        else:raise AssertionError('unsafe restore')
    assert load(db)['project']['name']=='temporary 2'
    discard_changes(db,rev,checkpoint)
    db.close()
    db=open_db(path)
    assert load(db)['project']['name']=='explicit save'
    move('temporary 2')
    move('explicit save',True)
    assert db.execute('pragma quick_check').fetchone()==('ok',)
    db.close()
print('PASS multi-step history, persistence, revision guard and branch')
