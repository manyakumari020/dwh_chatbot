import sqlite3
import pandas as pd

conn = sqlite3.connect('db/bank_exchange.db')

# Test the exact query that should work
query = """
SELECT * FROM txn_hist 
WHERE strftime('%m', txn_date) = '03'
ORDER BY txn_date DESC
LIMIT 10
"""

try:
    result = pd.read_sql(query, conn)
    print(f"Query successful! Found {len(result)} March transactions")
    print("\nSample results:")
    print(result[['txn_id', 'txn_date', 'amount', 'txn_type']].head())
except Exception as e:
    print(f"Query failed: {e}")

conn.close() 