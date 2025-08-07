from flask import Flask, jsonify
import sqlite3
import os

app = Flask(__name__)

DB_PATH = os.path.join('db', 'bank_exchange.db')

# Function to get loan status summary from loan_mast table
def get_loan_status_summary():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT status, COUNT(*) FROM loan_mast GROUP BY status")
    result = cursor.fetchall()
    conn.close()
    return [{"status": row[0], "count": row[1]} for row in result]

@app.route('/api/loan-status-summary')
def loan_status_summary():
    summary = get_loan_status_summary()
    return jsonify(summary)

if __name__ == '__main__':
    app.run(debug=True)