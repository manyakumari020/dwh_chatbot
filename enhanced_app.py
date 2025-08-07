import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import datetime
import os
from enhanced_query_agent import QueryAgent
from enhanced_db_loader import ensure_db_and_users
from utils.utils_auth import check_user_role

st.set_page_config(
    page_title="DWH Chatbot",
    layout="wide",
    initial_sidebar_state="expanded",
    page_icon="💻"
)

# --- CONFIG ---
DB_PATH = 'db/bank_exchange.db'
DATA_DICT_PATH = 'data/data_dictionary.xlsx'
ROLE_ACCESS_PATH = 'data/role_access.xlsx'

# --- UTILS ---
def load_data_dictionary():
    if os.path.exists(DATA_DICT_PATH):
        return pd.read_excel(DATA_DICT_PATH)
    return pd.DataFrame()

def load_role_access():
    if os.path.exists(ROLE_ACCESS_PATH):
        return pd.read_excel(ROLE_ACCESS_PATH, index_col=0)
    return pd.DataFrame()

def get_allowed_tables(role, role_access):
    if role_access is not None and role in role_access.index:
        allowed = role_access.loc[role]
        # Get tables with non-empty access
        return [table for table, access in allowed.items() if str(access).strip()]
    return []

def get_allowed_columns(role, table, role_access, table_cols):
    if role_access is not None and role in role_access.index:
        allowed = role_access.loc[role]
        val = allowed.get(table, '')
        if isinstance(val, str):
            if val.strip().upper() == 'ALL':
                return table_cols.get(table, [])
            elif val.strip():
                return [c.strip() for c in val.split(',') if c.strip()]
    return []

def get_table_columns():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    tables = cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';").fetchall()
    table_cols = {}
    for (table,) in tables:
        columns = cursor.execute(f'PRAGMA table_info({table})').fetchall()
        table_cols[table] = [col[1] for col in columns]
    conn.close()
    return table_cols

def get_db_status():
    if not os.path.exists(DB_PATH):
        return False, {}, 0
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
    tables = [row[0] for row in cursor.fetchall()]
    table_info = {}
    total_rows = 0
    for table in tables:
        try:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            count = cursor.fetchone()[0]
            table_info[table] = count
            total_rows += count
        except:
            table_info[table] = 0
    conn.close()
    return True, table_info, total_rows

def hash_password(password):
    import hashlib
    return hashlib.sha256(password.encode()).hexdigest()

def authenticate(username, password):
    # Load valid roles from role_access.xlsx
    if not os.path.exists(ROLE_ACCESS_PATH):
        return None

    try:
        roles_df = pd.read_excel(ROLE_ACCESS_PATH, index_col=0)
        valid_roles = [r.strip().lower() for r in roles_df.index.tolist()]
    except Exception as e:
        print(f"Error loading role access file: {e}")
        return None

    # Match case-insensitively
    username_clean = username.strip().lower()
    if username_clean in valid_roles and password == f"{username_clean}123":
        return username_clean.title()  # Normalize title case
    return None


# --- SESSION STATE ---
def init_session_state():
    defaults = {
        "authenticated": False,
        "username": None,
        "role": None,
        "history": [],
        "db_connected": False,
        "system_ready": False,
        "data_dict": None,
        "role_access": None,
        "table_cols": None,
        "query_agent": None,
        "metrics": {},
        "current_query": ""
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

# --- CSS ---
st.markdown("""
<style>
    body, .stApp {
        background: linear-gradient(135deg, #23272f 0%, #181a20 100%);
        color: #fff;
        font-family: 'Inter', 'Segoe UI', 'Roboto', 'Helvetica Neue', Arial, sans-serif;
        font-size: 1.09rem;
    }
    /* Sidebar */
    .stSidebar, section[data-testid="stSidebar"] {
        background: #16181d !important;
        border-right: 4px solid #3b82f6 !important;
        padding-top: 2rem !important;
        box-shadow: 2px 0 16px 0 rgba(0,0,0,0.12);
    }
    .stSidebar h1, .stSidebar h2, .stSidebar h3, .stSidebar h4, .stSidebar p, .stSidebar li, .stSidebar span, .stSidebar label, .stSidebar div {
        color: #fff !important;
        font-weight: 700;
        letter-spacing: 0.01em;
    }
    .stSidebar .stAlert, .stSidebar .stInfo, .stSidebar .stExpander, .stSidebar .stDataFrame, .stSidebar .stTable {
        background: #23272f !important;
        color: #fff !important;
        border-radius: 12px !important;
        border: 1px solid #23272f !important;
        box-shadow: 0 2px 8px rgba(0,0,0,0.10);
        font-weight: 700;
        margin-bottom: 1rem;
    }
    .stSidebar ul, .stSidebar li {
        color: #fff !important;
        font-weight: 700;
        font-size: 1.07rem;
        margin-bottom: 0.2rem;
        letter-spacing: 0.01em;
        border-radius: 6px;
        padding: 2px 10px;
        transition: background 0.2s, color 0.2s;
    }
    .stSidebar li:hover {
        background: #3b82f6 !important;
        color: #fff !important;
        cursor: pointer;
    }
    section[data-testid="stSidebar"] {
        background: #16181d !important;
    }
    .stSidebar hr, .stSidebar .stDivider {
        border-color: #23272f !important;
    }
    /* Main content area */
    .main .block-container {
        background: linear-gradient(135deg, #23272f 0%, #23232b 100%) !important;
        color: #fff !important;
        border-radius: 0 !important;
        padding-top: 2.5rem !important;
        min-height: 100vh;
    }
    .main .block-container * {
        color: #fff !important;
    }
    .main h1, .main h2, .main h3, .main h4 {
        font-weight: 800;
        letter-spacing: 0.01em;
    }
    /* Chat message bubbles */
    .chat-message {
        display: flex;
        align-items: flex-start;
        padding: 1.3rem 1.5rem;
        border-radius: 1.1rem;
        margin-bottom: 1.2rem;
        width: 100%;
        box-shadow: 0 2px 12px 0 rgba(0,0,0,0.10);
    }
    .chat-message.user-message {
        background: #343541;
        border: 1.5px solid #3b82f6;
    }
    .chat-message.assistant-message {
        background: #444654;
        border: 1.5px solid #19c37d;
    }
    .chat-message .avatar {
        width: 44px;
        height: 44px;
        border-radius: 50%;
        margin-right: 1.5rem;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: bold;
        color: white;
        font-size: 1.3rem;
        box-shadow: 0 2px 8px rgba(59,130,246,0.15);
        background: linear-gradient(135deg, #3b82f6 0%, #19c37d 100%);
    }
    .chat-message.user-message .avatar {
        background: #3b82f6;
    }
    .chat-message.assistant-message .avatar {
        background: #19c37d;
    }
    .chat-message .message-content {
        flex: 1;
        font-size: 1.08rem;
        line-height: 1.7;
        font-family: 'Inter', 'Segoe UI', 'Roboto', 'Helvetica Neue', Arial, sans-serif;
    }
    /* SQL code and DataFrame styles */
    .sql-code {
        background: #181a20;
        color: #3b82f6;
        border: 1px solid #3b82f6;
        border-radius: 8px;
        padding: 1rem;
        font-family: 'Fira Code', 'JetBrains Mono', 'Courier New', monospace;
        font-size: 1.01rem;
    }
    .stDataFrame, .stTable {
        background: #23272f !important;
        border: 1px solid #3b82f6 !important;
        border-radius: 8px !important;
        color: #fff !important;
    }
    /* Info boxes and expanders */
    .stAlert, .stInfo, .stExpander {
        background: #23272f !important;
        color: #fff !important;
        border-radius: 12px !important;
        border: 1.5px solid #3b82f6 !important;
        box-shadow: 0 2px 8px rgba(0,0,0,0.10);
    }
    /* Chat input and text fields */
    .stTextInput>div>div>input {
        background: #23272f !important;
        color: #fff !important;
        border: 1.5px solid #3b82f6 !important;
        border-radius: 0.7rem !important;
        padding: 0.85rem 1.1rem !important;
        font-size: 1.09rem !important;
        font-family: 'Inter', 'Segoe UI', 'Roboto', 'Helvetica Neue', Arial, sans-serif;
        box-shadow: 0 2px 8px rgba(59,130,246,0.10);
        transition: border 0.2s;
    }
    .stTextInput>div>div>input:focus {
        border: 1.5px solid #19c37d !important;
        outline: none !important;
    }
    /* Chat submit button */
    .stButton[kind="form_submit"]>button {
        background: linear-gradient(90deg, #3b82f6 0%, #19c37d 100%) !important;
        color: #fff !important;
        border: none !important;
        border-radius: 0.7rem !important;
        font-weight: 700;
        font-size: 1.09rem;
        box-shadow: 0 2px 8px rgba(59,130,246,0.10);
        transition: background 0.2s, box-shadow 0.2s;
    }
    .stButton[kind="form_submit"]>button:hover {
        background: linear-gradient(90deg, #19c37d 0%, #3b82f6 100%) !important;
        box-shadow: 0 4px 16px rgba(25,195,125,0.15);
    }
    /* Animated cursor effect for chat input */
    .stTextInput>div>div>input::after {
        content: '';
        display: inline-block;
        width: 2px;
        height: 1.2em;
        background: #3b82f6;
        margin-left: 2px;
        animation: blink-cursor 1s steps(2, start) infinite;
        vertical-align: middle;
    }
    @keyframes blink-cursor {
        0%, 100% { opacity: 1; }
        50% { opacity: 0; }
    }
    /* General spacing */
    .stSidebar .element-container, .stSidebar .stMarkdown, .stSidebar .stExpander {
        margin-bottom: 1.1rem !important;
    }
    /* Hide default Streamlit menu button */
    #MainMenu {visibility: hidden;}
</style>
""", unsafe_allow_html=True)

# --- APP START ---

# Add this right after the CSS block
st.markdown("""
<style>
    /* Existing CSS remains unchanged */
    
    /* Add new styles for the toggle button */
    .sidebar-toggle {
        position: fixed;
        top: 0.5rem;
        right: 1rem;
        z-index: 1000;
        padding: 0.5rem;
        background: #2e2d88;
        border-radius: 0.5rem;
        color: white;
        cursor: pointer;
        box-shadow: 0 2px 8px rgba(0,0,0,0.2);
    }
    
    /* Adjust main content when sidebar is hidden */
    .main.sidebar-hidden .block-container {
        padding-left: 1rem !important;
        max-width: 100% !important;
    }
    
    /* Hide default Streamlit menu button */
    #MainMenu {visibility: hidden;}
    
    /* Adjust sidebar width */
    .css-1d391kg {
        width: 20rem;
    }
    /* Only make sidebar headings bold and white, no special font or shadow */
    .stSidebar h1, .stSidebar h2, .stSidebar h3, .stSidebar h4, .stSidebar .stMarkdown, .stSidebar .stSubheader {
        color: #fff !important;
        font-weight: 700 !important;
        letter-spacing: 0.01em;
        margin-bottom: 0.5rem;
        text-shadow: none !important;
    }
    /* Make sidebar headings for metrics, sample queries, history, allowed tables extra bold */
    .stSidebar .stMarkdown:has(strong),
    .stSidebar .stSubheader,
    .stSidebar .stHeader,
    .stSidebar .stTitle {
        color: #fff !important;
        font-weight: 900 !important;
        letter-spacing: 0.01em;
    }
    /* Make all buttons more visible */
    .stButton>button, .stSidebar .stButton>button {
        background: linear-gradient(90deg, #3b82f6 0%, #f59e42 100%) !important;
        color: #fff !important;
        font-weight: 700 !important;
        border: none !important;
        border-radius: 0.7rem !important;
        box-shadow: 0 2px 8px rgba(59,130,246,0.10);
        margin-bottom: 0.5rem;
        font-size: 1.08rem !important;
        transition: background 0.2s, box-shadow 0.2s;
    }
    .stButton>button:hover, .stSidebar .stButton>button:hover {
        background: linear-gradient(90deg, #f59e42 0%, #3b82f6 100%) !important;
        color: #fff !important;
        box-shadow: 0 4px 16px rgba(245,158,66,0.15);
    }
    /* Chart builder controls: separate card/box style, no blue linking border */
    .stSelectbox, .stForm label {
        background: #23272f !important;
        color: #fff !important;
        font-weight: 700 !important;
        border-radius: 0.7rem !important;
        border: none !important;
        box-shadow: 0 2px 8px rgba(59,130,246,0.10);
        margin-bottom: 1.2rem !important;
        padding: 0.7rem 0.7rem !important;
        font-size: 1.08rem !important;
    }
    .stSelectbox>div>div, .stSelectbox>div>div>div[data-baseweb="select"] {
        background: #23272f !important;
        color: #fff !important;
        border: none !important;
        box-shadow: none !important;
    }
    .stSelectbox>div>div>div[data-baseweb="select"]:hover {
        background: #3b82f6 !important;
        color: #fff !important;
    }
    /* Sidebar sample queries section: header and expanders bold and white, expander background lighter dark */
    .stSidebar .stMarkdown, .stSidebar .stSubheader {
        color: #fff !important;
        font-weight: 700 !important;
    }
    .stSidebar .stExpander {
        background: #23272f !important;
        color: #fff !important;
        border-radius: 0.7rem !important;
        font-weight: 700 !important;
        margin-bottom: 0.5rem !important;
    }
    .stSidebar .stExpanderHeader {
        color: #fff !important;
        font-weight: 700 !important;
    }
    /* Make the download CSV button highly visible at all times */
    .stDownloadButton>button {
        background: #3b82f6 !important;
        color: #fff !important;
        font-weight: 700 !important;
        border: none !important;
        border-radius: 0.7rem !important;
        box-shadow: 0 2px 8px rgba(59,130,246,0.10);
        font-size: 1.08rem !important;
        padding: 0.7rem 1.2rem !important;
        opacity: 1 !important;
        transition: background 0.2s, box-shadow 0.2s;
    }
    .stDownloadButton>button:hover {
        background: #19c37d !important;
        color: #fff !important;
        box-shadow: 0 4px 16px rgba(25,195,125,0.15);
    }
</style>
""", unsafe_allow_html=True)

# Add this right after st.set_page_config
if 'sidebar_state' not in st.session_state:
    st.session_state.sidebar_state = 'expanded'

# Add toggle button
toggle_btn = """
<div class='sidebar-toggle' onclick='
    const icon = document.getElementById("toggle-icon");
    const sidebar = document.querySelector("section.css-1d391kg");
    const main = document.querySelector("section.main");
    if (sidebar.style.display === "none") {
        sidebar.style.display = "block";
        icon.innerHTML = "◀";
        main.classList.remove("sidebar-hidden");
    } else {
        sidebar.style.display = "none";
        icon.innerHTML = "▶";
        main.classList.add("sidebar-hidden");
    }
'>
    <span id="toggle-icon">◀</span>
</div>
"""
st.markdown(toggle_btn, unsafe_allow_html=True)

init_session_state()

# --- SYSTEM INIT ---
if not st.session_state.system_ready:
    # Cache data dictionary and role access for speed
    @st.cache_data
    def cached_load_data_dictionary():
        return load_data_dictionary()
    @st.cache_data
    def cached_load_role_access():
        return load_role_access()
    st.session_state.data_dict = cached_load_data_dictionary()
    st.session_state.role_access = cached_load_role_access()
    st.session_state.table_cols = get_table_columns()
    st.session_state.query_agent = QueryAgent(DB_PATH, st.session_state.data_dict, st.session_state.role_access)
    st.session_state.system_ready = True
    st.session_state.db_connected, st.session_state.metrics['table_info'], st.session_state.metrics['total_rows'] = get_db_status()

# --- Build column synonym map from data dictionary ---
def build_column_synonym_map(data_dict):
    synonyms = {
        'amt': 'amount',
        'sales': 'amount',
        'transaction_amount': 'amount',
        'total_sales': 'amount',
        'value': 'amount',
        'sum': 'amount',
        'revenue': 'amount',
        'txn_amt': 'amount',
        'txn_amount': 'amount',
        'txn': 'transaction',
        'trans': 'transaction',
        'date': 'txn_date',
        'transaction_date': 'txn_date',
        'id': 'txn_id',
        'transaction_id': 'txn_id',
        # Add more as needed
    }
    if data_dict is not None and not data_dict.empty:
        for _, row in data_dict.iterrows():
            col = str(row['Column']).lower()
            desc = str(row['Column Description']).lower() if 'Column Description' in row else ''
            # Add description-based synonyms
            if 'amount' in desc or 'sales' in desc or 'value' in desc or 'revenue' in desc:
                synonyms[col] = 'amount'
            if 'date' in desc:
                synonyms[col] = 'txn_date'
            if 'transaction' in desc and 'id' in desc:
                synonyms[col] = 'txn_id'
    return synonyms

# --- LOGIN ---
if not st.session_state.authenticated:
    st.title("DWH Chatbot")
    st.subheader("Login to continue")
    with st.form("login_form", clear_on_submit=True):
        st.subheader("🔐 Login")
        username = st.text_input("Username", placeholder="Enter your username")
        password = st.text_input("Password", type="password", placeholder="Enter your password")
        submitted = st.form_submit_button("Login")
        if submitted:
            role = authenticate(username, password)
            if role:
                st.session_state.authenticated = True
                st.session_state.username = username
                st.session_state.role = role
                st.success(f"Welcome, {username}!")
                st.rerun()
            else:
                st.error("Invalid credentials!")
    st.info("Demo: Use roles as username (teller, manager, auditor, it, customer service) and password as role123 (e.g., teller123)")
    st.stop()

# --- SIDEBAR ---
with st.sidebar:
    st.title(f"👋 {st.session_state.username.title()}")
    st.write(f"**Role:** {st.session_state.role}")
    st.divider()

    # --- REMOVE METRICS FROM SIDEBAR ---
    # st.subheader("📊 Metrics")
    # st.info(f'DB Status: {"Connected" if st.session_state.db_connected else "Disconnected"}')
    # allowed_tables = get_allowed_tables(st.session_state.role, st.session_state.role_access)
    # st.info(f'Allowed Tables: {len(allowed_tables)}')
    # st.info(f'Queries Made: {len(st.session_state.history)}')
    # st.divider()

    allowed_tables = get_allowed_tables(st.session_state.role, st.session_state.role_access)
    st.subheader("📋 Allowed Tables")
    for table in allowed_tables:
        st.write(f"• {table}")
    st.divider()

    st.subheader("💡 Sample Queries")
    
    # Organize queries by category
    transaction_queries = {
        "Transactions": [
            "Show me total sales for this month",
            "Show recent transactions",
            "What is the average transaction amount?",
            "Show me transactions above $1000",
            "Show me daily transaction trends"
        ]
    }
    
    customer_queries = {
        "Customer Analysis": [
            "List top 10 customers by revenue",
            "Count all customers",
            "Show me customer distribution by region",
            "Which customers have multiple accounts?"
        ]
    }
    
    account_queries = {
        "Account Information": [
            "Show account balances by type",
            "List accounts opened in the last month",
            "Calculate total deposits by account type",
            "List inactive accounts",
            "What is the average balance by customer type?"
        ]
    }
    
    loan_queries = {
        "Loan Management": [
            "Show loan status summary",
            "List all pending loan applications",
            "Show me overdue loans"
        ]
    }
    
    branch_queries = {
        "Branch Performance": [
            "What are the top performing branches?",
            "Show branch-wise transaction volume",
            "List branches by customer count"
        ]
    }

    # Display queries in expandable sections
    for category, queries in {**transaction_queries, **customer_queries, **account_queries, **loan_queries, **branch_queries}.items():
        with st.expander(f"📋 {category}", expanded=False):
            for query in queries:
                if st.button(query, key=f"sample_{query}", use_container_width=True):
                    st.session_state.current_query = query
                    st.rerun()
    
    st.divider()

    st.subheader("🕑 History")
    for msg in st.session_state.history[-5:]:
        st.write(f"{msg['role'].title()}: {msg['content'][:40]}{'...' if len(msg['content'])>40 else ''}")

    if st.button("Clear History"):
        st.session_state.history = []
        st.rerun()
        
    if st.button("Logout"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

# --- MAIN CHAT INTERFACE ---
st.title("DWH Chatbot")

# --- CHAT HISTORY ---
for i, message in enumerate(st.session_state.history):
    is_user = message["role"] == "user"
    avatar_content = st.session_state.username[0].upper() if is_user else "🤖"
    
    if is_user:
        st.markdown(f"""
        <div class="chat-message user-message">
            <div class="avatar">{avatar_content}</div>
            <div class="message-content">{message["content"]}</div>
        </div>
        """, unsafe_allow_html=True)
    else: # Assistant
        st.markdown(f"""
        <div class="chat-message assistant-message">
            <div class="avatar">{avatar_content}</div>
            <div class="message-content">{message["content"]}</div>
        </div>
        """, unsafe_allow_html=True)
        
        # Display SQL query and results in expanders, ChatGPT-style
        if "sql_query" in message and message["sql_query"]:
            with st.expander("🔍 View SQL Query"):
                st.markdown(f'<div class="sql-code">{message["sql_query"]}</div>', unsafe_allow_html=True)
        
        if "results" in message and message["results"] is not None and not message["results"].empty:
            with st.expander("📊 View Results", expanded=True):
                df = message["results"]
                st.dataframe(df, use_container_width=True)
                
                # --- Download and Charting options ---
                col1, col2 = st.columns(2)
                with col1:
                    csv = df.to_csv(index=False).encode('utf-8')
                    st.download_button("Download CSV", csv, f"query_results_{i}.csv", "text/csv", key=f"csv_{i}")
                with col2:
                    if len(df.columns) > 1:
                        try:
                            # Expanded chart builder
                            st.write("📈 **Create a quick chart**")
                            numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
                            all_cols = df.columns.tolist()
                            chart_types = [
                                "Bar", "Line", "Area", "Scatter", "Pie", "Histogram", "Box", "Violin", "Heatmap", "Donut"
                            ]
                            chart_type = st.selectbox("Chart Type", chart_types, key=f"chart_type_{i}")
                            x_axis = st.selectbox("X-Axis", all_cols, key=f"x_axis_{i}")
                            y_axis = st.selectbox("Y-Axis", numeric_cols, key=f"y_axis_{i}") if numeric_cols else None
                            fig = None
                            if chart_type == "Bar":
                                fig = px.bar(df, x=x_axis, y=y_axis)
                            elif chart_type == "Line":
                                fig = px.line(df, x=x_axis, y=y_axis)
                            elif chart_type == "Area":
                                fig = px.area(df, x=x_axis, y=y_axis)
                            elif chart_type == "Scatter":
                                fig = px.scatter(df, x=x_axis, y=y_axis)
                            elif chart_type == "Pie":
                                # For pie/donut, need categorical and numeric/values
                                cat_col = st.selectbox("Category (Pie Labels)", all_cols, key=f"pie_cat_{i}")
                                val_col = st.selectbox("Values (Pie Values)", numeric_cols, key=f"pie_val_{i}") if numeric_cols else None
                                if cat_col and val_col:
                                    fig = px.pie(df, names=cat_col, values=val_col)
                                else:
                                    st.warning("Pie chart needs a category and a numeric value column.")
                            elif chart_type == "Donut":
                                cat_col = st.selectbox("Category (Donut Labels)", all_cols, key=f"donut_cat_{i}")
                                val_col = st.selectbox("Values (Donut Values)", numeric_cols, key=f"donut_val_{i}") if numeric_cols else None
                                if cat_col and val_col:
                                    fig = px.pie(df, names=cat_col, values=val_col, hole=0.4)
                                else:
                                    st.warning("Donut chart needs a category and a numeric value column.")
                            elif chart_type == "Histogram":
                                hist_col = st.selectbox("Histogram Column", numeric_cols, key=f"hist_col_{i}") if numeric_cols else None
                                if hist_col:
                                    fig = px.histogram(df, x=hist_col)
                                else:
                                    st.warning("Histogram needs a numeric column.")
                            elif chart_type == "Box":
                                y_col = st.selectbox("Boxplot Value", numeric_cols, key=f"box_y_{i}") if numeric_cols else None
                                x_col = st.selectbox("Boxplot Category", all_cols, key=f"box_x_{i}")
                                if y_col and x_col:
                                    fig = px.box(df, x=x_col, y=y_col)
                                else:
                                    st.warning("Boxplot needs a category and a numeric value column.")
                            elif chart_type == "Violin":
                                y_col = st.selectbox("Violin Value", numeric_cols, key=f"violin_y_{i}") if numeric_cols else None
                                x_col = st.selectbox("Violin Category", all_cols, key=f"violin_x_{i}")
                                if y_col and x_col:
                                    fig = px.violin(df, x=x_col, y=y_col, box=True, points="all")
                                else:
                                    st.warning("Violin plot needs a category and a numeric value column.")
                            elif chart_type == "Heatmap":
                                x_col = st.selectbox("Heatmap X", all_cols, key=f"heatmap_x_{i}")
                                y_col = st.selectbox("Heatmap Y", all_cols, key=f"heatmap_y_{i}")
                                val_col = st.selectbox("Heatmap Value", numeric_cols, key=f"heatmap_val_{i}") if numeric_cols else None
                                if x_col and y_col and val_col:
                                    pivot = df.pivot_table(index=y_col, columns=x_col, values=val_col, aggfunc="mean")
                                    fig = px.imshow(pivot, labels=dict(x=x_col, y=y_col, color=val_col))
                                else:
                                    st.warning("Heatmap needs two categorical columns and a numeric value column.")
                            if fig is not None:
                                st.plotly_chart(fig, use_container_width=True)
                        except Exception as e:
                            st.warning(f"Could not generate chart: {e}")
                        if df is not None and (df.empty or len(df.columns) <= 1):
                            st.warning("Not enough data to plot a chart. Please run a query that returns multiple columns and rows.")


# --- FIXED CHAT INPUT FORM ---
st.markdown('<div class="chat-input-container">', unsafe_allow_html=True)
with st.form(key="chat_form", clear_on_submit=True):
    col1, col2 = st.columns([8, 1])
    with col1:
        query_input = st.text_input(
            "chat-input", # internal key
            value=st.session_state.get("current_query", ""), 
            placeholder="Ask me anything about your data...",
            label_visibility="collapsed"
        )
    with col2:
        submitted = st.form_submit_button("➤")

    if submitted and query_input:
        st.session_state.current_query = "" # Clear sample query
        st.session_state.history.append({"role": "user", "content": query_input})
        
        with st.spinner("Processing..."):
            try:
                allowed_tables = get_allowed_tables(st.session_state.role, st.session_state.role_access)
                allowed_columns = {t: get_allowed_columns(st.session_state.role, t, st.session_state.role_access, st.session_state.table_cols) for t in allowed_tables}
                print("Allowed tables for role:", allowed_tables)
                print("Allowed columns:", allowed_columns)
                sql_query, response, df = st.session_state.query_agent.answer_query(query_input, allowed_tables, allowed_columns)
                # Build and apply column synonym mapping
                column_synonyms = build_column_synonym_map(st.session_state.data_dict)
                if sql_query:
                    for wrong, correct in column_synonyms.items():
                        sql_query = sql_query.replace(f' {wrong} ', f' {correct} ')
                        sql_query = sql_query.replace(f'.{wrong}', f'.{correct}')
                st.session_state.history.append({
                    "role": "assistant",
                    "content": response,
                    "sql_query": sql_query,
                    "results": df
                })
            except Exception as e:
                st.session_state.history.append({"role": "assistant", "content": f"An error occurred: {e}"})
        
        st.rerun()

st.markdown('</div>', unsafe_allow_html=True)

# --- FOOTER ---
st.markdown("---")
st.markdown("**RAG SQL Chatbot** - Business-Grade Chatbot with Role-Based Access") 