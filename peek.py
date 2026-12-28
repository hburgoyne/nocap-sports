import subprocess,sys
r=subprocess.run([sys.executable,'experiments/basketball.py','nba'],stdout=subprocess.PIPE,text=True)
for l in r.stdout.splitlines(): print('::notice::'+l)
sys.exit(r.returncode)
