import sqlite3
import pandas as pd

# Connect to SQLite database
conn = sqlite3.connect('retail_etl.db')

# Use the exact filenames from your directory
# Assuming 'sales_data.csv' is Japan and 'sales_data (1).csv' is Myanmar
pd.read_csv('sales_data.csv').to_sql('stg_japan_sales', conn, if_exists='replace', index=False)
pd.read_csv('sales_data (1).csv').to_sql('stg_myanmar_sales', conn, if_exists='replace', index=False)

print("Staging successful!")

# --- 1. Load Staging Data into Pandas ---
df_jp_sales = pd.read_sql('SELECT * FROM stg_japan_sales', conn)
df_mm_sales = pd.read_sql('SELECT * FROM stg_myanmar_sales', conn)

# Clean column names (removing the single quotes found in your CSV headers)
df_jp_sales.columns = [c.replace("'", "").strip() for c in df_jp_sales.columns]
df_mm_sales.columns = [c.replace("'", "").strip() for c in df_mm_sales.columns]

# Load Master Data (Branches, Items, Customers)
df_jp_items = pd.read_csv('japan_items.csv')
df_mm_items = pd.read_csv('myanmar_items.csv')

# --- 2. Standardize Japan Data ---
# Join with items to get the JPY price
df_jp_enriched = df_jp_sales.merge(df_jp_items, left_on='product_id', right_on='id')
# Convert JPY to USD (Assuming 1 USD = 150 JPY)
df_jp_enriched['unit_price_usd'] = df_jp_enriched['price'] / 150
df_jp_enriched['total_amount_usd'] = df_jp_enriched['unit_price_usd'] * df_jp_enriched['quantity']
df_jp_enriched['store_location'] = 'Japan'

# --- 3. Standardize Myanmar Data ---
df_mm_enriched = df_mm_sales.merge(df_mm_items, left_on='product_id', right_on='id')
# Myanmar price is already in USD
df_mm_enriched['unit_price_usd'] = df_mm_enriched['price']
df_mm_enriched['total_amount_usd'] = df_mm_enriched['unit_price_usd'] * df_mm_enriched['quantity']
df_mm_enriched['store_location'] = 'Myanmar'

print("Transformation Layer complete.")

# Combine both datasets
# We select only the columns we need for the final report
final_columns = ['invoice_id', 'branch_id', 'customer_id', 'product_id', 
                 'quantity', 'date', 'unit_price_usd', 'total_amount_usd', 'store_location', 'rating']

presentation_df = pd.concat([df_jp_enriched, df_mm_enriched])[final_columns]

# Load to the Presentation Layer in SQLite
presentation_df.to_sql('pres_consolidated_sales', conn, if_exists='replace', index=False)

print("Final Presentation table 'pres_consolidated_sales' created!")

# for insight generation
# 1. Connect and Load the consolidated table
conn = sqlite3.connect('retail_etl.db')
df = pd.read_sql('SELECT * FROM pres_consolidated_sales', conn)

# Ensure date is in datetime format for trend analysis
df['date'] = pd.to_datetime(df['date'])

print("--- KEY BUSINESS INSIGHTS ---")

# Insight 1: Total Revenue by Country
revenue = df.groupby('store_location')['total_amount_usd'].sum().round(2)
print(f"\n1. Revenue by Market:\n{revenue}")
# Insight 1: With a total revenue of $252,080.83, the Japan market is the primary source of income. This shows a healthy revenue lead of about $20,000 for the Japanese locations, outperforming the Myanmar market, which contributed $231,952.34.

# Insight 2: Average Customer Rating per Location
ratings = df.groupby('store_location')['rating'].mean().round(2)
print(f"\n2. Average Ratings:\n{ratings}")
# Insight 2: Myanmar and Japan both received the same average rating of 6.96, indicating that both diverse regions are meeting the requirements for product quality and service quality.

# Insight 3: Sales Volume by Date (Monthly Trend)
trend = df.groupby(df['date'].dt.strftime('%Y-%m'))['total_amount_usd'].sum().round(2)
print(f"\n3. Monthly Revenue Trend:\n{trend}")
# Insight 3: During the first quarter, the sales trend exhibited a "V-shaped" pattern. January's revenue of $173,763.52 was the highest, followed by February's low of $141,928.90 and March's robust rebound of $168,340.75.

# Insight 4: Total Units Sold by Country
units = df.groupby('store_location')['quantity'].sum()
print(f"\n4. Total Units Sold:\n{units}")
# Insight 4: The stores are operating in perfect balance when it comes to the volume of physical sales. 5,755 units were sold in both Japan and Myanmar, indicating that the total amount of goods leaving the shelves in both nations is precisely the same.

# Insight 5: Best Performing Market (Highest Average Transaction Value)
atv = (df.groupby('store_location')['total_amount_usd'].sum() / 
       df.groupby('store_location')['invoice_id'].nunique()).round(2)
print(f"\n5. Average Transaction Value (ATV):\n{atv}")
# Insight 5:At $252.08 per sale, Japan has a higher Average Transaction Value (ATV) than Myanmar, which is $231.95. The fact that the total number of units sold is the same indicates that your Japanese customers are buying more expensive, high-end goods than those in Myanmar.

conn.close()