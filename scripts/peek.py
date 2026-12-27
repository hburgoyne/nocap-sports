import subprocess,sys
r=subprocess.run([sys.executable,'scripts/backtest_cbb.py'],check=True,capture_output=True,text=True); print(r.stdout)
subprocess.run("tar cz nocap/models/cbb-*  | base64 -w 3000 | sed 's/^/PACK/'",shell=True,check=True)
