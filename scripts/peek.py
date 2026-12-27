import subprocess,sys
subprocess.run([sys.executable,'experiments/cbb.py'],check=True)
subprocess.run([sys.executable,'experiments/cbb.py','--on','cbb-team-ratings'],check=True)
