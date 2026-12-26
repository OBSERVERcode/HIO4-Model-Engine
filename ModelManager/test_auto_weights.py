"""Offline checks of the live preview, manager export, and priorities read by F4."""
from pathlib import Path
import json
import re
import subprocess
import sys
from copy import deepcopy

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'kernel'))
from auto_weights import family_weights,assign_recipients
from cross_export import automatic_header
from hio4_core import validate,new_uid,calculate_numbers
from mod_export import export_mod


def compare():
    fixtures=[]
    for sizes in ([2,2,2],[10]*10,[11,2],[1]*11,[100],[101]):
        rows={f'{i:02}/{v:02}':dict(family_uid=str(i),is_base=v==0,first_service_year=1981)
              for i,n in enumerate(sizes) for v in range(n)}
        fixtures.append([rows,''])
    assert list(score(*fixtures[0]).values())==['1980.'+s for s in ('99','98','89','88','79','78')]
    for case in fixtures[1:-1]:
        values=list(score(*case).values())
        assert values==[f'1980.{99-index:02}' for index in range(len(values))]
    rows=deepcopy(fixtures[0][0])
    rows['00/00'].update(first_service_year=1961,preferred_default=True)
    rows['02/01']['first_service_year']=1990
    fixtures.extend([[rows,''],[rows,'00/01'],[dict(reversed(list(rows.items()))),'00/01']])
    assert score(rows,'')['00/00']=='1990.99'
    assert score(rows,'00/01')['00/01']=='1990.99'
    assert score(*fixtures[-1])==score(*fixtures[-2])
    script="""import {autoWeights} from './src/autoWeights.ts';
    import {readFileSync} from 'node:fs';
    const fixtures=JSON.parse(readFileSync(0,'utf8'));
    console.log(JSON.stringify(fixtures.map(([rows,pin])=>{
      const x=autoWeights(Object.keys(rows),new Map(Object.entries(rows)),1980,pin);
      return x.overflow||Array.from(x.weights);
    })));"""
    data=subprocess.check_output(['node','--experimental-strip-types','--input-type=module','-e',script],
                                 input=json.dumps(fixtures),text=True,cwd=ROOT)
    for case,ts in zip(fixtures,json.loads(data),strict=True):
        try:actual=score(*case)
        except ValueError as e:
            assert ts==1980 and '100' in str(e) and len(case[0])==101
        else:assert [list(p) for p in actual.items()]==ts
    # Different rosters require separate scores for the same shared model.
    palette=fixtures[0][0]
    pending=[(dict(uid='00/00',equipment='X'),dict(countries='A')),
             (dict(uid='01/00',equipment='X'),dict(countries='A B'))]
    split=list(assign_recipients(pending,palette,lambda r:r['countries'].split(),lambda t,e:''))
    assert [(r['countries'],c['weight']) for c,r in split]==[('A','1980.99'),('A','1980.89'),('B','1980.99')]
    header='原生池={装备=foo weight=2 模型权重=20 icons_weight=1 限制={ weight=4 } 模型=a_entity}'
    clean=automatic_header(header)
    assert 'weight=4' in clean and 'a_entity' in clean and '20' not in clean and 'weight=2' not in clean and 'icons_weight' not in clean


def score(rows,pin):
    return family_weights(rows,{k:v['first_service_year'] for k,v in rows.items()},pin)


if __name__=='__main__':
    compare()
    print('PASS UI/kernel weight parity')
