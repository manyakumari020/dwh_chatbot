import sqlite3
import pandas as pd

conn = sqlite3.connect('db/bank_exchange.db')

# Test the correct query for debit transactions
query = """
SELECT * FROM txn_hist 
WHERE txn_type = 'Debit'
ORDER BY txn_date DESC
LIMIT 10
"""

try:
    result = pd.read_sql(query, conn)
    print(f"✅ Success! Found {len(result)} debit transactions")
    print("\nSample debit transactions:")
    print(result[['txn_id', 'txn_date', 'amount', 'txn_type', 'description']].head())
    
    # Show total count
    total_debit = pd.read_sql("SELECT COUNT(*) as count FROM txn_hist WHERE txn_type = 'Debit'", conn)
    print(f"\nTotal debit transactions: {total_debit.iloc[0]['count']}")
    
except Exception as e:
    print(f"❌ Error: {e}")

conn.close() 