import os
import pandas as pd

def variable_cost(fuel_cost, slope_var_cost, om_var_cost):
    cost = fuel_cost * slope_var_cost + om_var_cost     #calculates the variable cost of a (caloric) power plant
    return cost

def load_spreadsheets(folder_path):
    dataframes = {}
    for file in os.listdir(folder_path):
        if file.endswith(".xlsx") or file.endswith(".xls") or file.endswith(".ods"):
            full_path = os.path.join(folder_path, file)
            df_name = os.path.splitext(file)[0]
            dataframes[df_name] = pd.read_excel(full_path)
    return dataframes

def get_dict(df, row):
    row_dict = {i: val for i, val in enumerate(df.iloc[row])}
    return row_dict
