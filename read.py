import pandas as pd

df = pd.read_csv("HK/1d/0700.HK.csv", parse_dates=["Datetime"], index_col="Datetime")
print(df.head())
print(df.columns)
# Expected: Index(['Open', 'High', 'Low', 'Close', 'Adj Close', 'Volume'])