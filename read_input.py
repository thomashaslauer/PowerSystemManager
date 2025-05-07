import pandas as pd
import matplotlib.pyplot as plt
var=pd.read_excel('spreadsheets/demand_nodes.ods')
gen_pv=pd.read_excel('spreadsheets/PV_profile_nodes.ods')
gen_water= pd.read_excel('spreadsheets/water_profile_nodes.ods')
gen_wind= pd.read_excel('spreadsheets/wind_profile_nodes.ods')
print(var)
print(var.iloc[1,1])
plt.plot(gen_wind['timestamp'], gen_wind['W'])
plt.show()