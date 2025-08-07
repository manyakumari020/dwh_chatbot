import os

def generate_sql_llm(question, allowed_tables, allowed_columns, data_dict, rag_context=None):
    """
    Generate a SQL query from a user question using SQLCoder.
    """
    try:
        from llama_cpp import Llama
        
        # Find SQLCoder model
        sqlcoder_path = None
        for f in os.listdir('models'):
            if f.lower().find('sqlcoder') != -1 and f.endswith('.gguf'):
                sqlcoder_path = os.path.join('models', f)
                break
        
        if not sqlcoder_path:
            # Fallback to any .gguf model
            for f in os.listdir('models'):
                if f.endswith('.gguf'):
                    sqlcoder_path = os.path.join('models', f)
                    break
        
        if not sqlcoder_path:
            raise Exception('No .gguf model found in models folder.')
        
        print(f"Using model: {os.path.basename(sqlcoder_path)}")
        
        llm = Llama(model_path=sqlcoder_path, n_ctx=4096, n_gpu_layers=-1, n_threads=4, verbose=False)
        
        # Create clear schema context with foreign keys
        schema_lines = []
        for table in allowed_tables:
            columns = allowed_columns.get(table, [])
            schema_lines.append(f"Table `{table}` has columns: `{', '.join(columns)}`.")
            
                    # Add specific column descriptions for key tables
        if table == 'txn_hist':
            schema_lines.append(f"  - IMPORTANT: Use 'amount' column for transaction amounts, NOT 'txn_amount'")
            schema_lines.append(f"  - Use 'txn_date' for dates (NOT 'tnx_date', NOT 'transaction_date')")
            schema_lines.append(f"  - Use 'txn_type' for transaction type (values: 'Credit', 'Debit')")
            schema_lines.append(f"  - For sales queries, use 'txn_type = \"Credit\"' or check amount > 0")
        elif table == 'cust_mast':
            schema_lines.append(f"  - Customer information table")
        elif table == 'acct_mast':
            schema_lines.append(f"  - Account information table")
            
            # Add foreign key info from data dictionary if available
            if data_dict is not None and not data_dict.empty:
                fk_info = data_dict[(data_dict['Table'] == table) & (data_dict['Foreign Key Table'].notna())]
                if not fk_info.empty:
                    fks = []
                    for _, row in fk_info.iterrows():
                        fks.append(f"`{row['Column']}` -> `{row['Foreign Key Table']}`.`{row['Foreign Key Column']}`")
                    schema_lines.append(f"  - Foreign Keys: {'; '.join(fks)}")
                
                # Add table description if available
                table_desc = data_dict[data_dict['Table'] == table]['Table Description'].iloc[0] if not data_dict[data_dict['Table'] == table].empty else ""
                if table_desc:
                    schema_lines.append(f"  - Description: {table_desc}")
            
            schema_lines.append("")

        schema_context = '\n'.join(schema_lines)
        
        # Enhanced prompt with more explicit instructions
        prompt = f"""You are an expert SQL query generator for SQLite. Your task is to write a valid SQLite query based on the user's question and the provided database schema.

### INSTRUCTIONS
1.  **Use ONLY the provided schema**: Do not guess or assume any table or column names that are not listed.
2.  **Join tables correctly**: Use the provided foreign key relationships for JOINS. If a query requires customer sales or transaction data, join `cust_mast` → `acct_mast` → `txn_hist` using their foreign keys.
3.  **Never reference columns from tables not included in the FROM or JOIN clauses.**
4.  **Use only columns and tables present in the provided schema.**
5.  **Prefer explicit table names in SELECT and WHERE clauses.**
6.  **For sales/amount queries, join `cust_mast`, `acct_mast`, and `txn_hist` as needed.**
7.  **CRITICAL: Use SQLite syntax only**: 
    - Use `strftime('%m', date_column) = '03'` for March filtering
    - Use `strftime('%Y', date_column) = '2020'` for year filtering
    - Use `strftime('%Y-%m', date_column) = '2020-03'` for specific month
    - NEVER use PostgreSQL functions like `date_part()`, `EXTRACT()`, or `TO_CHAR()`
    - Use `strftime()` for all date operations
    - Example for March sales: `SELECT * FROM txn_hist WHERE strftime('%m', txn_date) = '03'`
    - Example for current month: `SELECT * FROM txn_hist WHERE strftime('%Y-%m', txn_date) = strftime('%Y-%m', 'now')`
    - Example for all sales: `SELECT * FROM txn_hist WHERE txn_type = 'Credit'`
    - Example for sales till today: `SELECT * FROM txn_hist WHERE txn_date <= date('now')`
    - Example for debit transactions: `SELECT * FROM txn_hist WHERE txn_type = 'Debit'`
    - Example for all transactions: `SELECT * FROM txn_hist`
    - ALWAYS use `SELECT * FROM table_name` NOT `SHOW FROM table_name`
8.  **CRITICAL: Use exact column names from schema**:
    - For txn_hist table: use 'amount' (NOT 'txn_amount'), 'txn_date' (NOT 'transaction_date'), 'txn_type'
    - For cust_mast table: use 'cust_id', 'cust_name', 'phone', 'address'
    - For acct_mast table: use 'acct_id', 'cust_id', 'acct_type', 'balance'
    - NEVER invent column names that don't exist in the schema
    - NEVER use 'transaction_date' - use 'txn_date' instead
    - NEVER use 'transactions' table - use 'txn_hist' table instead
    - NEVER use 'tnx_date' - use 'txn_date' instead
    - NEVER use 'transaction_type' - use 'txn_type' instead
    - NEVER use 'sale' as transaction type - use 'Credit' or 'Debit' instead
    - NEVER use 'SHOW FROM' - use 'SELECT * FROM' instead
    - NEVER use 'SHOW' - use 'SELECT' instead
9.  **For date filtering**: Use `strftime('%Y-%m', date_column) = strftime('%Y-%m', 'now')` for current month.
10.  **Output ONLY the SQL query**: Do not add any explanations or extra text.
11.  **Understand the domain**: Analyze the table and column names to understand what type of data this database contains.
12.  If the user asks for 'recent transactions', return the 10 most recent transactions overall, ordered by date descending.
13.  If the user asks for the most recent transaction per account, return the latest transaction for each account using appropriate SQL (such as a subquery or window function).

### DATABASE SCHEMA
{schema_context}

### RAG CONTEXT (Additional relevant context)
{rag_context if rag_context else "No additional context."}

### USER QUESTION
{question}

### SQL QUERY
"""
        
        output = llm(prompt, max_tokens=512, stop=[";", "\n\n"], echo=False)
        sql = output['choices'][0]['text'].strip()
        if not sql.endswith(';'):
            sql += ';'
        return sql
    except Exception as e:
        print(f"LLM Error: {e}")
        if allowed_tables:
            table = allowed_tables[0]
            cols = allowed_columns.get(table, [])
            col_str = ', '.join(cols[:5]) if cols else '*'
            return f"SELECT {col_str} FROM {table} LIMIT 10;"
        return None 