import sqlite3
import pandas as pd
import os

print("=== DATA FLOW EXPLANATION ===\n")

# 1. Show source Excel files
print("1. SOURCE DATA (Excel Files in data/ folder):")
data_files = [f for f in os.listdir('data') if f.endswith('.xlsx')]
for file in data_files:
    print(f"   📄 {file}")

# 2. Show database location
print(f"\n2. DATABASE LOCATION:")
print(f"   🗄️ db/bank_exchange.db")

# 3. Show sample data from txn_hist
print(f"\n3. SAMPLE DATA FROM txn_hist TABLE:")
conn = sqlite3.connect('db/bank_exchange.db')
txn_data = pd.read_sql('SELECT COUNT(*) as total_transactions FROM txn_hist', conn)
print(f"   📊 Total transactions: {txn_data.iloc[0]['total_transactions']}")

# Show sample transactions
sample_txns = pd.read_sql('SELECT * FROM txn_hist LIMIT 3', conn)
print(f"   📋 Sample transactions:")
for idx, row in sample_txns.iterrows():
    print(f"      Transaction {row['txn_id']}: {row['amount']} ({row['txn_type']}) on {row['txn_date']}")

conn.close()

print(f"\n4. DATA FLOW:")
print(f"   📥 Excel files → 📊 SQLite Database → 🤖 Streamlit App → 📱 User Interface")
print(f"   The data you see in the chat interface comes from the SQLite database,")
print(f"   which was populated from the Excel files in the data/ folder.") 