import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text, inspect
from datetime import datetime, timedelta
import hashlib

st.set_page_config(
    page_title="Project Management System",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ========================= AUTHENTICATION =========================
def make_password_hash(password: str) -> str:
    return hashlib.sha256(str.encode(password)).hexdigest()

def check_password(password: str, hashed: str) -> bool:
    return make_password_hash(password) == hashed

USERS = {
    "admin":     {"password": make_password_hash("admin123"),     "role": "Admin",          "name": "Kalpesh"},
    "accounts":  {"password": make_password_hash("accounts123"),  "role": "Accounts Team",  "name": "Sanket"},
    "site":      {"password": make_password_hash("site123"),      "role": "Site Team",      "name": "Sushil"},
    "inventory": {"password": make_password_hash("inventory123"), "role": "Inventory Team", "name": "Ravideep"},
}

def show_login_page():
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("## 🏗️ Vacis Automation Pvt Ltd")
        st.markdown("#### Login to Continue")
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            c1, c2 = st.columns(2)
            with c1:
                login_btn = st.form_submit_button("🔐 Login", use_container_width=True)
            with c2:
                show_creds = st.form_submit_button("👁️ Show Credentials", use_container_width=True)

        if login_btn:
            if username in USERS and check_password(password, USERS[username]["password"]):
                st.session_state["logged_in"] = True
                st.session_state["username"] = username
                st.session_state["user_role"] = USERS[username]["role"]
                st.session_state["user_name"] = USERS[username]["name"]
                st.success("✅ Login successful!")
                st.rerun()
            else:
                st.error("❌ Invalid credentials")

        if show_creds:
            st.info("**Demo:** admin/admin123, accounts/accounts123, site/site123, inventory/inventory123")

if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

if not st.session_state.get("logged_in", False):
    show_login_page()
    st.stop()

# ========================= DATABASE =========================
@st.cache_resource
def get_database_connection():
    try:
        if 'database' in st.secrets:
            db = st.secrets.database
            url = f"postgresql://{db.username}:{db.password}@{db.host}:{db.port}/{db.database}"
        else:
            url = "postgresql://postgres:Admin@localhost:5432/postgres"
            st.warning("⚠️ Using fallback connection")
        engine = create_engine(url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return engine
    except Exception as e:
        st.error(f"❌ DB Error: {e}")
        return None

@st.cache_data(ttl=3600)
def get_table_columns(table_name: str):
    try:
        engine = get_database_connection()
        if engine:
            inspector = inspect(engine)
            columns = inspector.get_columns(table_name)
            return [col['name'] for col in columns]
        return []
    except:
        return []

def insert_row(table_name: str, data: dict):
    try:
        engine = get_database_connection()
        if not engine:
            return False, "No connection"
        
        cols = get_table_columns(table_name)
        if not cols:
            return False, f"Table {table_name} not found"
        
        augmented = dict(data)
        if "created_by" in cols:
            augmented["created_by"] = st.session_state.get("username")
        if "created_at" in cols:
            augmented["created_at"] = datetime.now()
        
        final_cols = [c for c in augmented.keys() if c in cols]
        if not final_cols:
            return False, "No matching columns"
        
        placeholders = ", ".join([f":{c}" for c in final_cols])
        col_list = ", ".join(final_cols)
        query = text(f"INSERT INTO {table_name} ({col_list}) VALUES ({placeholders})")
        
        with engine.connect() as conn:
            conn.execute(query, {c: augmented[c] for c in final_cols})
            conn.commit()
        return True, "Success!"
    except Exception as e:
        return False, str(e)

@st.cache_data(ttl=300)
def load_table(table_name: str, limit: int = 100, my_entries_only: bool = False):
    try:
        engine = get_database_connection()
        if not engine:
            return pd.DataFrame()
        cols = get_table_columns(table_name)
        base = f"SELECT * FROM {table_name}"
        params = {}
        if my_entries_only and "created_by" in cols and st.session_state.get("username"):
            base += " WHERE created_by = :u"
            params["u"] = st.session_state["username"]
        base += " ORDER BY 1 DESC"
        if limit:
            base += f" LIMIT {limit}"
        return pd.read_sql(text(base), engine, params=params)
    except Exception as e:
        st.error(f"Error: {e}")
        return pd.DataFrame()

def clear_cache_and_rerun():
    st.cache_data.clear()
    st.rerun()

# ========================= SIDEBAR =========================
st.sidebar.markdown(f"👤 {st.session_state['user_name']}\n\n{st.session_state['user_role']}")
if st.sidebar.button("🚪 Logout", use_container_width=True):
    st.session_state["logged_in"] = False
    st.rerun()

st.sidebar.divider()
st.sidebar.title("🏗️ Navigation")

user_role = st.session_state.get("user_role", "Admin")

if user_role == "Admin":
    page = st.sidebar.radio("Select", [
        "📊 Dashboard", "➕ Quick Entry", "👥 Vendors", "📄 Invoices", 
        "📦 Inventory", "💸 Expenses", "🚗 Fuel & Travel", "👤 Clients", "🔧 Inspector"
    ])
elif user_role == "Accounts Team":
    page = st.sidebar.radio("Select", [
        "📊 Dashboard", "📄 Invoices", "💳 Payments", "➕ Add Invoice", "➕ Add Payment"
    ])
elif user_role == "Site Team":
    page = st.sidebar.radio("Select", [
        "💸 Site Expenses", "➕ Log Expense", "🚗 Fuel Log", "➕ Log Fuel"
    ])
else:
    page = st.sidebar.radio("Select", [
        "📦 Inventory", "➕ Add Item", "➕ Update Stock"
    ])

if st.sidebar.button("🔄 Refresh"):
    clear_cache_and_rerun()

# ========================= PAGES =========================

# ----- DASHBOARD (Enhanced with Charts) -----
if page == "📊 Dashboard":
    st.markdown("## 📊 Dashboard Overview")
    
    # Summary Metrics Row
    c1, c2, c3, c4 = st.columns(4)
    try:
        # Loading tables to get counts
        v_df = load_table('vendors_master', limit=None)
        po_df = load_table('vendor_po_summary', limit=None)
        inv_df = load_table('vendor_invoices', limit=None)
        sites_df = load_table('sites_master', limit=None)
        
        c1.metric("Vendors", f"{len(v_df):,}")
        c2.metric("POs", f"{len(po_df):,}")
        c3.metric("Invoices", f"{len(inv_df):,}")
        c4.metric("Sites", f"{len(sites_df):,}")
    except:
        st.warning("Could not load summary metrics.")
    
    st.divider()

    # --- ROW 1: Expense and Fuel Analytics ---
    col_a, col_b = st.columns(2)
    
    with col_a:
        st.subheader("💸 Site-wise Total Expenses")
        df_exp = load_table("site_expenses", limit=None)
        df_sites = load_table("sites_master", limit=None)
        
        if not df_exp.empty and not df_sites.empty:
            # Merging data to get Site Names
            df_exp_named = df_exp.merge(df_sites[['site_id', 'site_name']], on='site_id', how='left')
            site_totals = df_exp_named.groupby('site_name')['amount'].sum()
            st.bar_chart(site_totals)
        else:
            st.info("No expense data available for charting.")

    with col_b:
        st.subheader("🚗 Monthly Fuel & Travel Cost")
        df_fuel = load_table("fuel_travel_log", limit=None)
        
        if not df_fuel.empty:
            # Ensure date column is datetime and group by month
            df_fuel['log_date'] = pd.to_datetime(df_fuel['log_date'])
            df_fuel['Month'] = df_fuel['log_date'].dt.strftime('%Y-%m')
            monthly_fuel = df_fuel.groupby('Month')['bill_amount'].sum()
            st.line_chart(monthly_fuel)
        else:
            st.info("No fuel log data available.")

    st.divider()

    # --- ROW 2: Inventory Tracking ---
    st.subheader("📦 Inventory Levels per Site")
    df_stock = load_table("inventory_stock", limit=None)
    df_items = load_table("items_master", limit=None)

    if not df_stock.empty and not df_items.empty and not df_sites.empty:
        # Combining tables to create an informative view
        df_inv_full = df_stock.merge(df_items[['item_id', 'item_name']], on='item_id', how='left')
        df_inv_full = df_inv_full.merge(df_sites[['site_id', 'site_name']], on='site_id', how='left')
        
        # Pivoting data for a stacked bar chart (showing items per site)
        # Note: Ensure your database has a 'current_stock' column in inventory_stock
        if 'current_qty' in df_inv_full.columns:
            pivot_inv = df_inv_full.pivot_table(
                index='site_name', 
                columns='item_name', 
                values='current_qty', 
                aggfunc='sum'
            ).fillna(0)
            st.bar_chart(pivot_inv)
        else:
            st.warning("Column 'current_qty' not found in inventory_stock table.")
    else:
        st.info("Inventory, Items, or Sites data is missing.")

    # Recent Activity Tables
    st.divider()
    act_col1, act_col2 = st.columns(2)
    with act_col1:
        st.write("**Recent Expenses**")
        st.dataframe(load_table("site_expenses", 5), use_container_width=True, hide_index=True)
    with act_col2:
        st.write("**Recent Invoices**")
        st.dataframe(load_table("vendor_invoices", 5), use_container_width=True, hide_index=True)

# ----- SITE TEAM: LOG EXPENSE -----
elif page == "➕ Log Expense":
    st.markdown("## ➕ Log Site Expense")
    with st.form("log_expense"):
        sites_df = load_table("sites_master", limit=None)
        c1, c2 = st.columns(2)
        with c1:
            if not sites_df.empty and "site_id" in sites_df.columns:
                opts = dict(zip(sites_df["site_name"], sites_df["site_id"]))
                site_sel = st.selectbox("Site*", list(opts.keys()))
                site_id = opts[site_sel]
            else:
                st.warning("No sites found")
                site_id = st.number_input("Site ID*", min_value=1)
            exp_date = st.date_input("Date*", datetime.now())
            category = st.selectbox("Category*", ["Labour", "Material", "Transport", "Equipment", "Misc"])
        with c2:
            amount = st.number_input("Amount (₹)*", min_value=0.0, step=100.0)
            mode = st.selectbox("Payment Mode", ["Cash", "UPI", "Cheque", "Bank Transfer"])
            desc = st.text_area("Description")
        
        if st.form_submit_button("💸 Log Expense", use_container_width=True):
            if amount <= 0:
                st.error("Amount required!")
            else:
                ok, msg = insert_row("site_expenses", {
                    "site_id": site_id, "expense_date": exp_date, "expense_category": category,
                    "expense_amount": amount, "payment_mode": mode, "description": desc
                })
                if ok:
                    st.success(f"✅ Logged ₹{amount:,.2f}")
                    clear_cache_and_rerun()
                else:
                    st.error(f"Error: {msg}")

# ----- SITE TEAM: LOG FUEL -----
elif page == "➕ Log Fuel":
    st.markdown("## ➕ Log Fuel & Travel")
    with st.form("log_fuel"):
        c1, c2 = st.columns(2)
        with c1:
            vehicle = st.text_input("Vehicle Number*", placeholder="MH-12-AB-1234")
            log_date = st.date_input("Date*", datetime.now())
            fuel_type = st.selectbox("Fuel Type", ["Petrol", "Diesel", "CNG"])
            qty = st.number_input("Quantity (L)*", min_value=0.0, step=1.0)
        with c2:
            rate = st.number_input("Rate/L (₹)", min_value=0.0, step=1.0, value=100.0)
            cost = qty * rate
            st.metric("Total", f"₹{cost:,.2f}")
            dist = st.number_input("Distance (KM)", min_value=0.0, step=1.0)
            purpose = st.text_input("Purpose")
        
        if st.form_submit_button("🚗 Log Fuel", use_container_width=True):
            if not vehicle or qty <= 0:
                st.error("Vehicle and quantity required!")
            else:
                ok, msg = insert_row("fuel_travel_log", {
                    "vehicle_number": vehicle, "log_date": log_date, "fuel_type": fuel_type,
                    "fuel_quantity": qty, "fuel_rate": rate, "fuel_cost": cost,
                    "distance_km": dist, "purpose": purpose
                })
                if ok:
                    st.success(f"✅ Logged ₹{cost:,.2f}")
                    clear_cache_and_rerun()
                else:
                    st.error(f"Error: {msg}")

# ----- SITE TEAM: VIEW EXPENSES -----
elif page == "💸 Site Expenses":
    st.markdown("## 💸 Site Expenses")
    cols = get_table_columns("site_expenses")
    show_mine = ("created_by" in cols)
    df = load_table("site_expenses", 200, show_mine)
    if not df.empty:
        st.dataframe(df, use_container_width=True, hide_index=True)
        if "expense_amount" in df.columns:
            st.metric("Total", f"₹{df['expense_amount'].sum():,.2f}")
    else:
        st.info("No expenses yet")

# ----- SITE TEAM: VIEW FUEL -----
elif page == "🚗 Fuel Log":
    st.markdown("## 🚗 Fuel Log")
    cols = get_table_columns("fuel_travel_log")
    show_mine = ("created_by" in cols)
    df = load_table("fuel_travel_log", 200, show_mine)
    if not df.empty:
        st.dataframe(df, use_container_width=True, hide_index=True)
        if "fuel_cost" in df.columns:
            st.metric("Total Cost", f"₹{df['fuel_cost'].sum():,.2f}")
    else:
        st.info("No fuel logs yet")

# ----- ACCOUNTS: ADD INVOICE -----
elif page == "➕ Add Invoice":
    st.markdown("## ➕ Add Invoice")
    with st.form("add_invoice"):
        vendors_df = load_table("vendors_master", limit=None)
        c1, c2 = st.columns(2)
        with c1:
            if not vendors_df.empty and "vendor_id" in vendors_df.columns:
                opts = dict(zip(vendors_df["vendor_name"], vendors_df["vendor_id"]))
                vendor_sel = st.selectbox("Vendor*", list(opts.keys()))
                vendor_id = opts[vendor_sel]
            else:
                vendor_id = st.number_input("Vendor ID*", min_value=1)
            inv_num = st.text_input("Invoice #*", placeholder="INV-001")
            inv_date = st.date_input("Date*", datetime.now())
            due = st.date_input("Due Date", datetime.now() + timedelta(30))
        with c2:
            amt = st.number_input("Amount (₹)*", min_value=0.0, step=1000.0)
            gst = st.number_input("GST (₹)", min_value=0.0, step=100.0)
            total = amt + gst
            st.metric("Total", f"₹{total:,.2f}")
            desc = st.text_area("Description")
        
        if st.form_submit_button("📄 Add Invoice", use_container_width=True):
            if not inv_num or amt <= 0:
                st.error("Invoice # and amount required!")
            else:
                ok, msg = insert_row("vendor_invoices", {
                    "vendor_id": vendor_id, "invoice_number": inv_num,
                    "invoice_date": inv_date, "due_date": due,
                    "invoice_amount": amt, "gst_amount": gst,
                    "total_amount": total, "description": desc
                })
                if ok:
                    st.success(f"✅ Added {inv_num}")
                    clear_cache_and_rerun()
                else:
                    st.error(f"Error: {msg}")

# ----- ACCOUNTS: ADD PAYMENT -----
elif page == "➕ Add Payment":
    st.markdown("## ➕ Add Payment")
    with st.form("add_payment"):
        vendors_df = load_table("vendors_master", limit=None)
        c1, c2 = st.columns(2)
        with c1:
            if not vendors_df.empty and "vendor_id" in vendors_df.columns:
                opts = dict(zip(vendors_df["vendor_name"], vendors_df["vendor_id"]))
                vendor_sel = st.selectbox("Vendor*", list(opts.keys()))
                vendor_id = opts[vendor_sel]
            else:
                vendor_id = st.number_input("Vendor ID*", min_value=1)
            pay_date = st.date_input("Date*", datetime.now())
            amt = st.number_input("Amount (₹)*", min_value=0.0, step=1000.0)
        with c2:
            mode = st.selectbox("Mode*", ["Bank Transfer", "Cheque", "Cash", "UPI"])
            ref = st.text_input("Reference", placeholder="UTR/Cheque#")
            notes = st.text_area("Notes")
        
        if st.form_submit_button("💳 Record Payment", use_container_width=True):
            if amt <= 0:
                st.error("Amount required!")
            else:
                ok, msg = insert_row("vendor_payments", {
                    "vendor_id": vendor_id, "payment_date": pay_date,
                    "payment_amount": amt, "payment_mode": mode,
                    "transaction_ref": ref, "notes": notes
                })
                if ok:
                    st.success(f"✅ Paid ₹{amt:,.2f}")
                    clear_cache_and_rerun()
                else:
                    st.error(f"Error: {msg}")

# ----- ACCOUNTS: VIEW PAYMENTS -----
elif page == "💳 Payments":
    st.markdown("## 💳 Payments")
    cols = get_table_columns("vendor_payments")
    show_mine = (user_role != "Admin") and ("created_by" in cols)
    df = load_table("vendor_payments", 200, show_mine)
    if not df.empty:
        st.dataframe(df, use_container_width=True, hide_index=True)
        if "payment_amount" in df.columns:
            st.metric("Total", f"₹{df['payment_amount'].sum():,.2f}")
    else:
        st.info("No payments yet")

# ----- INVENTORY: ADD ITEM -----
elif page == "➕ Add Item":
    st.markdown("## ➕ Add Item")
    with st.form("add_item"):
        c1, c2 = st.columns(2)
        with c1:
            name = st.text_input("Item Name*", placeholder="Cement 50kg")
            cat = st.selectbox("Category*", ["Raw Material", "Finished Goods", "Tools", "Equipment", "Consumables"])
            unit = st.selectbox("Unit*", ["Pcs", "Kg", "Ltr", "Bag", "Box", "Set"])
        with c2:
            code = st.text_input("Code", placeholder="MAT-001")
            min_stock = st.number_input("Min Stock", min_value=0, step=1, value=10)
            reorder = st.number_input("Reorder", min_value=0, step=1, value=20)
        desc = st.text_area("Description")
        
        if st.form_submit_button("📦 Add Item", use_container_width=True):
            if not name:
                st.error("Name required!")
            else:
                ok, msg = insert_row("items_master", {
                    "item_name": name, "item_code": code, "item_category": cat,
                    "item_unit": unit, "minimum_stock": min_stock,
                    "reorder_level": reorder, "description": desc
                })
                if ok:
                    st.success(f"✅ Added {name}")
                    clear_cache_and_rerun()
                else:
                    st.error(f"Error: {msg}")

# ----- INVENTORY: VIEW -----
elif page == "📦 Inventory":
    st.markdown("## 📦 Inventory")
    t1, t2 = st.tabs(["Items", "Stock"])
    with t1:
        st.dataframe(load_table("items_master", 200), use_container_width=True, hide_index=True)
    with t2:
        st.dataframe(load_table("inventory_stock", 200), use_container_width=True, hide_index=True)

# ----- ADMIN VIEW PAGES -----
elif page in ["👥 Vendors", "📄 Invoices", "💸 Expenses", "🚗 Fuel & Travel", "👤 Clients"]:
    st.markdown(f"## {page}")
    tbl_map = {
        "👥 Vendors": "vendors_master", "📄 Invoices": "vendor_invoices",
        "💸 Expenses": "site_expenses", "🚗 Fuel & Travel": "fuel_travel_log",
        "👤 Clients": "clients_master"
    }
    tbl = tbl_map[page]
    df = load_table(tbl, 200)
    if not df.empty:
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No data")

# ----- INSPECTOR -----
elif page == "🔧 Inspector":
    st.markdown("## 🔧 Inspector")
    tables = ["vendors_master", "sites_master", "clients_master", "vendor_invoices",
              "vendor_payments", "site_expenses", "fuel_travel_log", "items_master", "inventory_stock"]
    sel = st.selectbox("Table", tables)
    if st.button("Show"):
        cols = get_table_columns(sel)
        if cols:
            st.success(f"{len(cols)} columns")
            st.dataframe(pd.DataFrame({'Column': cols}), use_container_width=True)
            st.subheader("Sample")
            engine = get_database_connection()
            if engine:
                try:
                    sample = pd.read_sql(text(f"SELECT * FROM {sel} LIMIT 5"), engine)
                    st.dataframe(sample, use_container_width=True)
                except Exception as e:
                    st.error(f"Error: {e}")

# ----- QUICK ENTRY (ADMIN ONLY) -----
elif page == "➕ Quick Entry":
    st.markdown("## ➕ Quick Entry")
    st.info("Use role-specific pages instead (Log Expense, Add Invoice, etc.)")

st.sidebar.divider()
st.sidebar.caption(f"User: {st.session_state['username']}\nRole: {st.session_state['user_role']}")