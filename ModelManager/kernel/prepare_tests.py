"""Create a development-only isolated three-project workspace, once."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
from uuid import uuid5, NAMESPACE_URL

CASES=(('01_UTT_Patch','01 · UTT 补丁','utt'),
       ('02_GEO_Standalone','02 · GEO 独立 Mod','vanilla'),
       ('03_UTT_GEO_Patch','03 · UTT + GEO 补丁','utt'))
TEST_ROOT=(Path(os.environ['APPDATA'])/'HIO4 Model Manager Pro/data' if os.environ.get('APPDATA')
           else Path(__file__).resolve().parents[1]/'data')/'projects/test'
HOME=TEST_ROOT/'ReleaseTests'


def key(name):
    return str(uuid5(NAMESPACE_URL,'mmp/pro/manual/'+name))


def output_folder(db,default):
    for case,_,_ in CASES:
        if db==HOME/'data'/'projects'/key(case)/'project.sqlite':
            return HOME/case/'Export'
    return default


def prepare(home):
    from hio4_core import initialize,open_db
    home.mkdir(parents=True,exist_ok=True)
    data=home/'data'
    if data.exists():
        if not (data/'project-tabs.json').is_file() or not all((data/'projects'/key(c)/'project.sqlite').is_file() for c,_,_ in CASES):
            raise ValueError('测试数据已经存在但不完整，请先核对，未覆盖任何项目')
        return
    with TemporaryDirectory(dir=home) as temp:
        staged=Path(temp)/'data'
        items=[]
        for case,name,kind in CASES:
            folder=home/case
            for sub in ('Export','Results'):(folder/sub).mkdir(parents=True,exist_ok=True)
            path=staged/'projects'/key(case)/'project.sqlite'
            path.parent.mkdir(parents=True)
            with closing(open_db(path)) as db:
                initialize(db,name,str(folder/'Export'),host_kind=kind)
            items.append(dict(id=key(case),name=name))
        tabs=dict(fresh=[],items=items,open=[x['id'] for x in items],active=items[0]['id'])
        (staged/'project-tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,indent=2),'utf8')
        staged.rename(data)


if __name__=='__main__':
    prepare(HOME)
    print(HOME)
