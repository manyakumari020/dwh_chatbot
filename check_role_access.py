import pandas as pd

# Read role access file
role_access = pd.read_excel('data/role_access.xlsx')
print("Role Access Configuration:")
print(role_access)

# Check what roles have access to txn_hist
print("\nAccess to txn_hist table:")
print(role_access[['USERS', 'txn_hist']]) 