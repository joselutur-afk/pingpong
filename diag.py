from db import conn
from model import dataset
import numpy as np
c = conn()
X, y, r = dataset(c)
names = ["elo", "hour_sin", "hour_cos", "div", "fat1", "fat2", "h2h", "form1", "form2"]
for i, n in enumerate(names):
    print(n, round(float(np.corrcoef(X[:, i], y)[0, 1]), 4))
print("jugadores con rating:", len(r))
