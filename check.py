"""Fast local tests with synthetic input, no game or npm dependencies."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

root=Path(__file__).resolve().parent/'ModelManager'
with tempfile.TemporaryDirectory(prefix='hio4-check-') as data:
    env=dict(os.environ,HIO4_MANAGER_DATA=data,HIO4_STUDIO_DATA=data)
    for test in ('test_reality_knowledge','test_project_layers','test_model_first',
                 'test_project_outputs','test_027f3','test_project_resources','test_rifle_preview',
                 'test_source_country','test_project_history','test_joint_review','test_explicit_inheritance'):
        print('Testing',test,flush=True)
        subprocess.run([sys.executable,'-B','-X','utf8',test+'.py'],cwd=root,env=env,check=True)
print('PASS developer checks')
