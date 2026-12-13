"""Reproducible analysis for the Task 2 retail sales storytelling project."""
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parent
df=pd.read_csv(ROOT/"data/retail_sales_sample.csv",parse_dates=["Order Date"])
print("Rows and columns:",df.shape)
print("Missing values:\n",df.isna().sum())
print("Duplicate rows:",df.duplicated().sum())
df=df.drop_duplicates().dropna(subset=["Order Date","Sales","Profit"]).copy()
df["Profit Margin"]=df["Profit"].div(df["Sales"].replace(0,pd.NA)).fillna(0)
df["Year"]=df["Order Date"].dt.year
print("\nKEY PERFORMANCE INDICATORS")
print(f"Total sales: ${df.Sales.sum():,.2f}")
print(f"Total profit: ${df.Profit.sum():,.2f}")
print(f"Profit margin: {df.Profit.sum()/df.Sales.sum():.2%}")
print(f"Orders: {df['Order ID'].nunique():,}")
print("\nSales and profit by category:\n",df.groupby("Category")[["Sales","Profit"]].sum().round(2))
print("\nProfit by region:\n",df.groupby("Region").Profit.sum().sort_values(ascending=False).round(2))
print("\nProfit by sub-category:\n",df.groupby("Sub-Category").Profit.sum().sort_values().round(2))
