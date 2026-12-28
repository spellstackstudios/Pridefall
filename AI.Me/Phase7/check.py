from pathlib import Path
import subprocess,sys,tempfile

root=Path(__file__).resolve().parents[1]
tests=['test_agent_limits.py','test_desktop_routing.py','test_phase1.py','test_integration.py',
       'test_phase2.py','test_guide.py','test_phase3.py','test_tasks.py','test_phase4.py',
       'test_phase5.py','test_phase6.py','test_phase7.py','test_phase8.py']
code="""from plugins import memory
import sys,runpy
from pathlib import Path
memory.DB=Path(sys.argv[2])
sys.argv=sys.argv[1:2]
runpy.run_path(sys.argv[0],run_name='__main__')
"""
for name in (sys.argv[1:] or tests):
    if name not in tests:
        raise ValueError(name)
    with tempfile.TemporaryDirectory() as folder:
        result=subprocess.run([sys.executable,'-B','-X','utf8','-c',code,name,str(Path(folder)/'memory.sqlite3')],
                              cwd=root,capture_output=True,encoding='utf8',errors='replace')
        if result.returncode or 'Exception in thread' in result.stderr:
            print(name,result.stdout[-1400:],result.stderr[-1100:],flush=True)
            sys.exit(1)
        print(name,result.stdout.strip().splitlines()[-1],flush=True)
