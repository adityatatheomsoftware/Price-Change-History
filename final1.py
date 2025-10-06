import pandas as pd
import json

# ---------- Step 1: Load CSVs ----------
products = pd.read_csv(r"D:\OMS\brfood\products.csv", low_memory=False)
order_items = pd.read_csv(r"D:\OMS\brfood\order_items.csv", low_memory=False)
orderhistory = pd.read_csv(r"D:\OMS\brfood\orderhistory.csv", low_memory=False)

# ---------- Step 2: Standardize column names ----------
products.columns = products.columns.str.strip().str.lower()
order_items.columns = order_items.columns.str.strip().str.lower()
orderhistory.columns = orderhistory.columns.str.strip().str.lower()

# ---------- Step 3: Merge order_items with orderhistory ----------
merged = pd.merge(
    order_items,
    orderhistory,
    left_on='idorder_items',
    right_on='order_id',
    how='inner',
    suffixes=('_oi', '_oh')
)

# ---------- Step 4: Merge with products ----------
merged = pd.merge(
    merged,
    products[['product_id', 'title', 'sku']],
    left_on='product_id_oi',
    right_on='product_id',
    how='inner'
)

# ---------- Step 5: Clean price column ----------
merged['price_clean'] = (
    merged['price'].astype(str)
    .str.replace('₹', '', regex=False)
    .str.replace(',', '', regex=False)
    .astype(float)
)

# ---------- Step 6: Convert dates ----------
merged['dates'] = pd.to_datetime(merged['dates'], errors='coerce')
merged = merged.dropna(subset=['dates'])

# ---------- Step 7: Sort by product + date ----------
merged = merged.sort_values(['title', 'dates'])

# ---------- Step 8: Compute previous price ----------
merged['prev_price'] = merged.groupby('title')['price_clean'].shift(1)

# ---------- Step 9: Get first price ----------
first_price = (
    merged.groupby(['title', 'sku'])
    .first()
    .reset_index()[['title', 'sku', 'price_clean']]
    .rename(columns={'price_clean': 'first_price'})
)

# ---------- Step 10: Detect price changes different from first price ----------
price_changes = merged[merged['prev_price'].notna() & (merged['price_clean'] != merged['prev_price'])]

# Merge with first price to filter out changes that match first price
price_changes = pd.merge(
    price_changes,
    first_price,
    on=['title', 'sku'],
    how='left'
)
price_changes = price_changes[price_changes['price_clean'] != price_changes['first_price']]

# Rename columns
price_changes = price_changes[['title', 'sku', 'dates', 'price_clean']].rename(
    columns={'dates': 'price_updated_date', 'price_clean': 'changed_price'}
)

# ---------- Step 11: Collect price changes in dict-like array ----------
def price_update_dict(df):
    return [
        {"price_updated_date": d.strftime("%Y-%m-%d"), "changed_price": p} 
        for d, p in zip(df['price_updated_date'], df['changed_price'])
    ]

price_changes_grouped = (
    price_changes.groupby(['title', 'sku'])
    .apply(price_update_dict)
    .reset_index(name='price_updates')
)

# ---------- Step 12: Merge with first price ----------
final_output = pd.merge(
    first_price,
    price_changes_grouped,
    on=['title', 'sku'],
    how='inner'  # only products with price changes
)

# ---------- Step 13: Export to JSON ----------
output_json_path = r"D:\OMS\brfood\price_changes.json"
final_output.to_json(output_json_path, orient='records', indent=4)

print(f"✅ Done! JSON saved to '{output_json_path}'")
print(final_output.head(10))
