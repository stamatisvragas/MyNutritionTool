import pandas as pd
import os

print("Working dir:", os.getcwd())
print("foods.xlsx exists:", os.path.exists('foods.xlsx'))
print("File size:", os.path.getsize('foods.xlsx'), "bytes")
print()

df = pd.read_excel('foods.xlsx', header=2)
print(f"Rows read: {len(df)}")
print(f"Cols read: {len(df.columns)}")
print(f"First 3 cols: {list(df.columns[:3])}")
print(f"First food: {df.iloc[0]['Τρόφιμο']}")
print(f"Last food: {df.iloc[-1]['Τρόφιμο']}")
print()

df_clean = df.dropna(subset=['Τρόφιμο'])
print(f"After dropna(Τρόφιμο): {len(df_clean)} rows")