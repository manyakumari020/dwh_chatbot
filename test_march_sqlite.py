import sqlite3
import pandas as pd

conn = sqlite3.connect('db/bank_exchange.db')

# Test the correct SQLite syntax for March transactions
query = """
SELECT * FROM txn_hist 
WHERE strftime('%m', txn_date) = '03'
ORDER BY txn_date DESC
"""

try:
    result = pd.read_sql(query, conn)
    print(f"✅ Success! Found {len(result)} March transactions")
    print("\nSample results:")
    print(result[['txn_id', 'txn_date', 'amount', 'txn_type']].head(10))
    
    # Show the date range
    print(f"\nDate range: {result['txn_date'].min()} to {result['txn_date'].max()}")
    
except Exception as e:
    print(f"❌ Error: {e}")

conn.close() 