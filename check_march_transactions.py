import sqlite3
import pandas as pd

conn = sqlite3.connect('db/bank_exchange.db')

# Check total transactions
total = pd.read_sql('SELECT COUNT(*) as count FROM txn_hist', conn).iloc[0]['count']
print(f'Total transactions: {total}')

# Check March transactions
march_txns = pd.read_sql('SELECT txn_date FROM txn_hist WHERE strftime("%m", txn_date) = "03"', conn)
print(f'March transactions found: {len(march_txns)}')

if len(march_txns) > 0:
    print('Sample March dates:')
    print(march_txns.head())
else:
    print('No March transactions found')
    
    # Check what months have data
    months = pd.read_sql('SELECT strftime("%m", txn_date) as month, COUNT(*) as count FROM txn_hist GROUP BY strftime("%m", txn_date) ORDER BY month', conn)
    print('\nTransactions by month:')
    print(months)

conn.close() 