import json,subprocess,sys
from nocap.cbb import data
import numpy as np
for s in (2012,2020,2027):
    v=[r['rating'] for r in json.loads((data.RAW/f"{s}-recruits.json").read_text())]; print(s,np.percentile(v,[0,10,25,50,75,90,100]))
sys.stdout.flush()
subprocess.run([sys.executable,'experiments/cbb.py'],check=True)
