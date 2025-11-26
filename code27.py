import sys
import sqlite3
import pandas as pd
from PyQt5.QtWidgets import (
    QApplication, QWidget, QMainWindow, QLineEdit, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QListWidget, QStackedWidget, QFrame,
    QFormLayout, QListWidgetItem, QTabWidget, QInputDialog, QMessageBox, 
    QScrollArea, QComboBox, QSpinBox
)
from PyQt5.QtGui import QIcon, QFont
from PyQt5.QtCore import Qt

# ==========================================
#              DATABASE ENGINE
# ==========================================
DB_NAME = "restaurant_pro.db"

def get_connection():
    return sqlite3.connect(DB_NAME)

def setup_database():
    conn = get_connection()
    c = conn.cursor()
    
    # 1. Users Table
    c.execute("""CREATE TABLE IF NOT EXISTS Users (id INTEGER PRIMARY KEY, name TEXT NOT NULL)""")
    
    # 2. Menu Table
    c.execute("""CREATE TABLE IF NOT EXISTS Menu_Items (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        name TEXT NOT NULL, 
        price REAL
    )""")
    
    # 3. Orders Table
    c.execute("""CREATE TABLE IF NOT EXISTS Orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        user_id INTEGER, 
        status TEXT DEFAULT 'Pending',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP, 
        FOREIGN KEY (user_id) REFERENCES Users(id)
    )""")
    
    # 4. Order Details Table
    c.execute("""CREATE TABLE IF NOT EXISTS Order_Details (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        order_id INTEGER, 
        item_id INTEGER, 
        quantity INTEGER,
        FOREIGN KEY (order_id) REFERENCES Orders(id), 
        FOREIGN KEY (item_id) REFERENCES Menu_Items(id)
    )""")
    conn.commit()

    # --- Seeding Initial Data ---
    c.execute("SELECT COUNT(*) FROM Users")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO Users (id, name) VALUES (?, ?)", 
                      [(1, 'Admin/Owner'), (2, 'Table 1'), (3, 'Table 2'), (4, 'VIP Customer')])
    
    c.execute("SELECT COUNT(*) FROM Menu_Items")
    if c.fetchone()[0] == 0:
        items = [('Burger', 85.0), ('Pizza', 120.0), ('Pasta', 95.0), 
                 ('Cola', 15.0), ('Fries', 25.0), ('Coffee', 30.0), 
                 ('Steak', 250.0), ('Salad', 45.0)]
        c.executemany("INSERT INTO Menu_Items (name, price) VALUES (?, ?)", items)
        
    conn.commit()
    conn.close()

# ==========================================
#           DATA ACCESS LAYER (DAL)
# ==========================================
    #data baseabdelrahman elfeky
def db_get_menu(search_query=""):
    conn = get_connection()
    if search_query:
        # هذا الجزء الخاص بالبحث
        query = "SELECT id, name, price FROM Menu_Items WHERE name LIKE ? ORDER BY id" # عدلنا هنا
        df = pd.read_sql_query(query, conn, params=(f'%{search_query}%',))
    else:
        # هذا الجزء الخاص بالعرض الطبيعي
        # التعديل: غيرنا ORDER BY name إلى ORDER BY id
        df = pd.read_sql_query("SELECT id, name, price FROM Menu_Items ORDER BY id", conn)
    conn.close()
    return df.to_dict("records")

def db_add_item(name, price):
    conn = get_connection()
    conn.execute("INSERT INTO Menu_Items (name, price) VALUES (?, ?)", (name, price))
    conn.commit()
    conn.close()

def db_update_item(iid, name, price):
    conn = get_connection()
    conn.execute("UPDATE Menu_Items SET name=?, price=? WHERE id=?", (name, price, iid))
    conn.commit()
    conn.close()

def db_delete_item(iid):
    conn = get_connection()
    conn.execute("DELETE FROM Menu_Items WHERE id=?", (iid,))
    conn.commit()
    conn.close()

def db_get_users():
    conn = get_connection()
    df = pd.read_sql_query("SELECT id, name FROM Users", conn)
    conn.close()
    return df.to_dict("records")

def db_create_order(user_id, cart_items):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO Orders (user_id, status) VALUES (?, 'Pending')", (user_id,))
        order_id = cur.lastrowid
        
        for item_id, data in cart_items.items():
            cur.execute("INSERT INTO Order_Details (order_id, item_id, quantity) VALUES (?, ?, ?)",
                        (order_id, item_id, data['qty']))
        conn.commit()
        return order_id
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def db_get_orders(status_filter=None):
    conn = get_connection()
    base_query = """
    SELECT o.id as order_id, o.status, u.name as customer_name,
           GROUP_CONCAT(m.name || ' (x' || od.quantity || ')', ', ') as items,
           SUM(od.quantity * m.price) as total
    FROM Orders o
    LEFT JOIN Users u ON o.user_id = u.id
    LEFT JOIN Order_Details od ON od.order_id = o.id
    LEFT JOIN Menu_Items m ON od.item_id = m.id
    """
    if status_filter:
        base_query += " WHERE o.status = ?"
        params = (status_filter,)
    else:
        params = ()
        
    base_query += " GROUP BY o.id, o.status, u.name ORDER BY o.id DESC"
    df = pd.read_sql_query(base_query, conn, params=params)
    conn.close()
    return df.to_dict("records")

def db_update_order_status(oid, status):
    conn = get_connection()
    conn.execute("UPDATE Orders SET status=? WHERE id=?", (status, oid))
    conn.commit()
    conn.close()

def db_generate_report():
    conn = get_connection()
    orders = pd.read_sql_query("SELECT * FROM Orders", conn)
    total_orders = len(orders)
    
    sales_query = """
        SELECT SUM(od.quantity * m.price) as grand_total 
        FROM Order_Details od
        JOIN Menu_Items m ON od.item_id = m.id
    """
    #يdata baseabdelrahman elfeky
    sales_df = pd.read_sql_query(sales_query, conn)
    grand_total = sales_df.iloc[0]['grand_total'] or 0.0
    
    fav_query = """
    SELECT u.name as customer, m.name as favorite_item, SUM(od.quantity) as times_ordered
    FROM Users u
    JOIN Orders o ON u.id = o.user_id
    JOIN Order_Details od ON o.id = od.order_id
    JOIN Menu_Items m ON od.item_id = m.id
    GROUP BY u.id, m.id
    ORDER BY times_ordered DESC
    """
    fav_df = pd.read_sql_query(fav_query, conn)
    conn.close()
    return {
        "total_revenue": grand_total,
        "total_orders": total_orders,
        "favorites": fav_df.to_dict("records")
    }

# ==========================================
#                  STYLES
# ==========================================
# تم تعديل الألوان هنا لضمان ظهور النصوص في الدارك مود
dark_style = """
QMainWindow, QWidget { background-color: #1e1e1e; color: #ffffff; font-size: 14px; }

/* Input Fields */
QLineEdit { 
    background-color: #2a2a2a; 
    border: 1px solid #555; 
    padding: 8px; 
    border-radius: 5px; 
    color: #ffffff; /* Text color fixed */
}

/* Buttons */
QPushButton { 
    background-color: #3a3a3a; 
    border: 1px solid #777; 
    padding: 8px; 
    border-radius: 5px; 
    color: #ffffff; /* Button text fixed */
    font-weight: bold;
}
QPushButton:hover { 
    background-color: #505050; 
    border-color: #999; 
}

/* Lists and Tables */
QListWidget { 
    background-color: #2a2a2a; 
    color: #ffffff; 
    border: 1px solid #444; 
    border-radius: 5px; 
}
QListWidget::item:selected {
    background-color: #007bff;
    color: white;
}

/* Labels */
QLabel { color: #eeeeee; }

/* Tabs */
QTabWidget::pane { border: 1px solid #444; }
QTabBar::tab { background: #333; color: #ccc; padding: 8px 20px; }
QTabBar::tab:selected { background: #505050; color: white; font-weight: bold; border-top: 2px solid #007bff; }

/* Combo & SpinBox */
QComboBox, QSpinBox { 
    background-color: #2a2a2a; 
    color: white; 
    border: 1px solid #555; 
    padding: 5px; 
}
"""

light_style = """
QMainWindow, QWidget { background-color: #f8f9fa; color: #212529; font-size: 14px; }
QLineEdit { background-color: #fff; border: 1px solid #ced4da; padding: 8px; border-radius: 5px; color: #000; }
QPushButton { background-color: #e9ecef; border: 1px solid #ced4da; padding: 8px; border-radius: 5px; color: #000; }
QPushButton:hover { background-color: #dee2e6; }
QListWidget { background-color: #fff; color: #000; border: 1px solid #ced4da; }
QTabBar::tab { background: #e9ecef; color: #495057; padding: 8px 20px; }
QTabBar::tab:selected { background: #fff; border-bottom: 2px solid #007bff; }
QSpinBox { background-color: #fff; color: #000; border: 1px solid #ced4da; }
"""

# ==========================================
#               UI CLASSES
# ==========================================

class LoginScreen(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        
        # Theme Toggle
        top = QHBoxLayout()
        top.addStretch()
        self.btn_theme = QPushButton("🌗 Switch Theme")
        self.btn_theme.setFixedWidth(120)
        self.btn_theme.clicked.connect(self.main_app.toggle_theme)
        top.addWidget(self.btn_theme)
        layout.addLayout(top)
        
        layout.addStretch()
        
        # Logo/Title
        title = QLabel("Restaurant OS")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 28px; font-weight: bold; color: #007bff; margin-bottom: 20px;")
        layout.addWidget(title)

        # Login Box
        container = QFrame()
        container.setStyleSheet("background-color: rgba(255,255,255,0.05); border-radius: 10px;")
        form = QVBoxLayout()
        
        self.user = QLineEdit()
        self.user.setPlaceholderText("Username (admin, service, cashier)")
        self.user.addAction(QIcon("logo2.png"), QLineEdit.LeadingPosition)
        
        self.pwd = QLineEdit()
        self.pwd.setPlaceholderText("Password")
        self.pwd.setEchoMode(QLineEdit.Password)
        self.pwd.addAction(QIcon("logo2.png"), QLineEdit.LeadingPosition)
        
        btn_login = QPushButton("Login")
        btn_login.setStyleSheet("background-color: #007bff; color: white; font-weight: bold;")
        btn_login.clicked.connect(self.do_login)
        
        btn_guest = QPushButton("Customer Menu (Guest)")
        btn_guest.setStyleSheet("background-color: #28a745; color: white;")
        btn_guest.clicked.connect(lambda: self.main_app.switch_to("customer"))

        form.addWidget(self.user)
        form.addWidget(self.pwd)
        form.addWidget(btn_login)
        form.addWidget(btn_guest)
        container.setLayout(form)
        
        h_box = QHBoxLayout()
        h_box.addStretch()
        h_box.addWidget(container)
        container.setFixedWidth(320)
        h_box.addStretch()
        layout.addLayout(h_box)
        
        layout.addStretch()
        self.setLayout(layout)

    def do_login(self):
        u = self.user.text().lower().strip()
        p = self.pwd.text().strip()
        
        if u == "admin" and p == "admin": self.main_app.switch_to("owner")
        elif u == "service" and p == "123": self.main_app.switch_to("service")
        elif u == "cashier" and p == "123": self.main_app.switch_to("cashier")
        else: QMessageBox.critical(self, "Error", "Invalid credentials!\nTry: admin/admin")

class OwnerView(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout()
        
        # Header
        header = QHBoxLayout()
        header.addWidget(QLabel("🛡️ Admin Panel"))
        btn_out = QPushButton("Logout")
        btn_out.clicked.connect(lambda: self.main_app.switch_to("login"))
        header.addWidget(btn_out)
        layout.addLayout(header)

        # Tabs
        self.tabs = QTabWidget()
        
        self.tab_menu = QWidget()
        self.init_menu_tab()
        self.tabs.addTab(self.tab_menu, "Manage Menu")
        
        self.tab_stats = QWidget()
        self.init_stats_tab()
        self.tabs.addTab(self.tab_stats, "Reports & Analytics")
        
        layout.addWidget(self.tabs)
        self.setLayout(layout)

    def init_menu_tab(self):
        l = QVBoxLayout()
        form = QHBoxLayout()
        self.inp_name = QLineEdit()
        self.inp_name.setPlaceholderText("Item Name")
        self.inp_price = QLineEdit()
        self.inp_price.setPlaceholderText("Price")
        
        btn_add = QPushButton("Add/Update")
        btn_add.clicked.connect(self.save_item)
        btn_del = QPushButton("Delete")
        btn_del.setStyleSheet("background-color: #dc3545;")
        btn_del.clicked.connect(self.delete_item)
        
        form.addWidget(self.inp_name)
        form.addWidget(self.inp_price)
        form.addWidget(btn_add)
        form.addWidget(btn_del)
        l.addLayout(form)
        
        self.menu_list = QListWidget()
        l.addWidget(self.menu_list)
        self.tab_menu.setLayout(l)

    def refresh_menu(self):
        self.menu_list.clear()
        items = db_get_menu()
        for i in items:
            self.menu_list.addItem(f"[{i['id']}] {i['name']} - {i['price']} EGP")

    def save_item(self):
        name = self.inp_name.text()
        try: price = float(self.inp_price.text())
        except: return
        
        curr = self.menu_list.currentItem()
        if curr:
            iid = int(curr.text().split("]")[0][1:])
            db_update_item(iid, name, price)
        else:
            db_add_item(name, price)
        
        self.inp_name.clear()
        self.inp_price.clear()
        self.refresh_menu()

    def delete_item(self):
        curr = self.menu_list.currentItem()
        if curr:
            iid = int(curr.text().split("]")[0][1:])
            db_delete_item(iid)
            self.refresh_menu()

    def init_stats_tab(self):
        l = QVBoxLayout()
        self.stats_area = QLabel("Click Refresh...")
        self.stats_area.setAlignment(Qt.AlignTop)
        self.stats_area.setStyleSheet("font-family: Consolas; font-size: 14px;")
        l.addWidget(self.stats_area)
        
        btn = QPushButton("Refresh Data")
        btn.clicked.connect(self.load_stats)
        l.addWidget(btn)
        self.tab_stats.setLayout(l)

    def load_stats(self):
        data = db_generate_report()
        report = "📊 FINANCIAL REPORT\n"
        report += "="*30 + "\n"
        report += f"💰 Total Revenue: {data['total_revenue']:,.2f} EGP\n"
        report += f"📦 Total Orders:  {data['total_orders']}\n\n"
        report += "🏆 CUSTOMER FAVORITES (Analysis)\n"
        report += "="*30 + "\n"
        favorites = data['favorites'][:5]
        if not favorites:
            report += "No enough data yet."
        else:
            for f in favorites:
                report += f"• {f['customer']} loves '{f['favorite_item']}' (Ordered {f['times_ordered']} times)\n"
        self.stats_area.setText(report)

class CustomerView(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.cart = {}
        self.setup_ui()

    def setup_ui(self):
        main_layout = QHBoxLayout()

        # --- LEFT: MENU & SEARCH ---
        left = QWidget()
        l_layout = QVBoxLayout()
        
        # Top Bar
        top_bar = QHBoxLayout()
        btn_back = QPushButton("Back")
        btn_back.clicked.connect(lambda: self.main_app.switch_to("login"))
        
        self.combo_users = QComboBox()
        self.load_users()
        
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("🔍 Search DB...")
        self.search_bar.addAction(QIcon("logo2.png"), QLineEdit.LeadingPosition)
        self.search_bar.textChanged.connect(self.perform_search)
        
        top_bar.addWidget(btn_back)
        top_bar.addWidget(QLabel("User:"))
        top_bar.addWidget(self.combo_users)
        top_bar.addWidget(self.search_bar)
        l_layout.addLayout(top_bar)
        
        # Scrollable Menu Grid
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.grid_widget = QWidget()
        self.grid_layout = QVBoxLayout()
        self.grid_widget.setLayout(self.grid_layout)
        scroll.setWidget(self.grid_widget)
        
        l_layout.addWidget(scroll)
        left.setLayout(l_layout)

        # --- RIGHT: CART ---
        right = QWidget()
        right.setFixedWidth(320)
        r_layout = QVBoxLayout()
        
        r_layout.addWidget(QLabel("🛒 Your Cart"))
        self.cart_list = QListWidget()
        r_layout.addWidget(self.cart_list)
        
        self.lbl_total = QLabel("Total: 0.00 EGP")
        self.lbl_total.setStyleSheet("font-weight: bold; font-size: 18px; color: #28a745;")
        r_layout.addWidget(self.lbl_total)
        
        btn_checkout = QPushButton("Checkout")
        btn_checkout.setStyleSheet("background-color: #28a745; color: white; height: 40px;")
        btn_checkout.clicked.connect(self.checkout)
        r_layout.addWidget(btn_checkout)
        
        right.setLayout(r_layout)

        main_layout.addWidget(left, 7)
        main_layout.addWidget(right, 3)
        self.setLayout(main_layout)

    def load_users(self):
        users = db_get_users()
        self.combo_users.clear()
        for u in users:
            self.combo_users.addItem(u['name'], u['id'])

    def perform_search(self):
        query = self.search_bar.text()
        items = db_get_menu(query)
        self.populate_menu(items)

    def populate_menu(self, items):
        # Clean current items
        for i in reversed(range(self.grid_layout.count())): 
            w = self.grid_layout.itemAt(i).widget()
            if w: w.setParent(None)
            
        if not items:
            self.grid_layout.addWidget(QLabel("No items found."))
            self.grid_layout.addStretch()
            return

        for item in items:
            # Create a row container
            row_frame = QFrame()
            row_frame.setStyleSheet("""
                QFrame {
                    background-color: rgba(255, 255, 255, 0.05); 
                    border-radius: 5px; 
                    border: 1px solid #444;
                }
            """)
            row_layout = QHBoxLayout()
            row_layout.setContentsMargins(10, 5, 10, 5)

            # 1. Item Name & Price
            lbl_name = QLabel(f"{item['name']}\n{item['price']} EGP")
            lbl_name.setStyleSheet("font-weight: bold; font-size: 15px; border: none; background: transparent;")
            
            # 2. Quantity SpinBox
            spin_qty = QSpinBox()
            spin_qty.setRange(1, 999)
            spin_qty.setValue(1)
            spin_qty.setFixedWidth(60)
            spin_qty.setStyleSheet("border: 1px solid #777;")

            # 3. Add Button
            btn_add = QPushButton("Add")
            btn_add.setFixedWidth(60)
            btn_add.setStyleSheet("""
                QPushButton { background-color: #007bff; color: white; border: none; }
                QPushButton:hover { background-color: #0056b3; }
            """)
            # Connect using closure to capture current item and spinbox
            btn_add.clicked.connect(lambda _, x=item, s=spin_qty: self.add_to_cart(x, s.value()))

            row_layout.addWidget(lbl_name)
            row_layout.addStretch()
            row_layout.addWidget(QLabel("Qty:"))
            row_layout.addWidget(spin_qty)
            row_layout.addWidget(btn_add)
            
            row_frame.setLayout(row_layout)
            self.grid_layout.addWidget(row_frame)
        
        self.grid_layout.addStretch()

    def add_to_cart(self, item, qty):
        iid = item['id']
        if iid in self.cart:
            self.cart[iid]['qty'] += qty
        else:
            self.cart[iid] = {'name': item['name'], 'price': item['price'], 'qty': qty}
        self.update_cart_ui()

    def update_cart_ui(self):
        self.cart_list.clear()
        total = 0
        for k, v in self.cart.items():
            sub = v['price'] * v['qty']
            total += sub
            self.cart_list.addItem(f"{v['name']} (x{v['qty']}) - {sub} EGP")
        self.lbl_total.setText(f"Total: {total:,.2f} EGP")

    def checkout(self):
        if not self.cart: return
        user_id = self.combo_users.currentData()
        try:
            oid = db_create_order(user_id, self.cart)
            QMessageBox.information(self, "Success", f"Order #{oid} Sent to Kitchen!")
            self.cart.clear()
            self.update_cart_ui()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

class ServiceView(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        l = QVBoxLayout()
        
        h = QHBoxLayout()
        h.addWidget(QLabel("👨‍🍳 Kitchen Display System (KDS)"))
        btn_r = QPushButton("Refresh")
        btn_r.clicked.connect(self.refresh)
        h.addWidget(btn_r)
        
        btn_out = QPushButton("Logout")
        btn_out.clicked.connect(lambda: self.main_app.switch_to("login"))
        h.addWidget(btn_out)
        l.addLayout(h)

        self.list = QListWidget()
        l.addWidget(self.list)
        
        btn_done = QPushButton("Mark Order Ready")
        btn_done.setStyleSheet("background-color: #ffc107; color: black;")
        btn_done.clicked.connect(self.mark_ready)
        l.addWidget(btn_done)
        
        self.setLayout(l)

    def refresh(self):
        self.list.clear()
        orders = db_get_orders('Pending')
        for o in orders:
            text = f"#{o['order_id']} [{o['customer_name']}] \n   >>> {o['items']}"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, o['order_id'])
            item.setFont(QFont("Arial", 12))
            self.list.addItem(item)

    def mark_ready(self):
        curr = self.list.currentItem()
        if curr:
            oid = curr.data(Qt.UserRole)
            db_update_order_status(oid, 'Completed')
            self.refresh()

class CashierView(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        l = QVBoxLayout()
        
        l.addWidget(QLabel("💸 Cashier / POS View"))
        
        self.lbl_info = QLabel()
        self.lbl_info.setStyleSheet("font-size: 24px; color: #28a745; padding: 20px;")
        l.addWidget(self.lbl_info)
        
        btn = QPushButton("Refresh Sales")
        btn.clicked.connect(self.refresh)
        l.addWidget(btn)
        
        btn_out = QPushButton("Logout")
        btn_out.clicked.connect(lambda: self.main_app.switch_to("login"))
        l.addWidget(btn_out)
        
        self.setLayout(l)

    def refresh(self):
        data = db_generate_report()
        self.lbl_info.setText(
            f"Total Sales: {data['total_revenue']:,.2f} EGP\n"
            f"Completed Orders: {data['total_orders']}"
        )

# ==========================================
#              MAIN APPLICATION
# ==========================================
class MainApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pro Restaurant Management System")
        self.setGeometry(100, 100, 1100, 750)
        # أيقونة التطبيق الرئيسية
        self.setWindowIcon(QIcon("logo.png"))

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        self.views = {
            "login": LoginScreen(self),
            "owner": OwnerView(self),
            "customer": CustomerView(self),
            "service": ServiceView(self),
            "cashier": CashierView(self)
        }
        
        for v in self.views.values():
            self.stack.addWidget(v)
            
        self.current_theme = "dark"
        self.apply_theme()
        
        self.stack.setCurrentWidget(self.views["login"])

    def switch_to(self, name):
        if name == "owner": self.views["owner"].refresh_menu()
        if name == "customer": 
            self.views["customer"].load_users()
            self.views["customer"].perform_search()
        if name == "service": self.views["service"].refresh()
        if name == "cashier": self.views["cashier"].refresh()
        
        self.stack.setCurrentWidget(self.views[name])

    def toggle_theme(self):
        self.current_theme = "light" if self.current_theme == "dark" else "dark"
        self.apply_theme()

    def apply_theme(self):
        if self.current_theme == "dark":
            self.setStyleSheet(dark_style)
        else:
            self.setStyleSheet(light_style)

if __name__ == "__main__":
    setup_database()
    app = QApplication(sys.argv)
    window = MainApp()
    window.show()
    sys.exit(app.exec_())