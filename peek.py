import subprocess,sys
r=subprocess.run([sys.executable,'scripts/basketball.py','nba'],stdout=subprocess.PIPE,text=True); print(r.stdout)
if r.returncode: sys.exit(1)
subprocess.run("tar cz nocap/models/nba-*  | base64 -w 3000 | sed 's/^/PACK/'",shell=True,check=True)
