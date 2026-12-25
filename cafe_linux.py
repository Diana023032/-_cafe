import sqlite3
import hashlib
import os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date, datetime, timedelta

HAS_PIL = False
try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    pass

def _get_db_path():
    base = os.path.dirname(os.path.abspath(__file__))
    candidate = os.path.join(base, "cafe.db")
    try:
        test_file = os.path.join(base, ".write_test")
        with open(test_file, "w") as f:
            f.write("")
        os.remove(test_file)
        return candidate
    except OSError:
        data_dir = os.path.join(os.path.expanduser("~"), ".local", "share", "cafe")
        os.makedirs(data_dir, exist_ok=True)
        return os.path.join(data_dir, "cafe.db")


DB_FILE = _get_db_path()


def get_conn():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name     TEXT NOT NULL,
            username      TEXT NOT NULL UNIQUE,
            password      TEXT NOT NULL,
            role          TEXT NOT NULL CHECK(role IN ('admin','waiter','cook')),
            phone         TEXT DEFAULT '',
            email         TEXT DEFAULT '',
            hire_date     TEXT DEFAULT '',
            is_fired      INTEGER NOT NULL DEFAULT 0,
            photo_path    TEXT DEFAULT '',
            contract_path TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS tables (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            number    INTEGER NOT NULL UNIQUE,
            capacity  INTEGER NOT NULL,
            waiter_id INTEGER REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS menu_items (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            name         TEXT NOT NULL,
            category     TEXT NOT NULL CHECK(category IN ('food','drink')),
            price        REAL NOT NULL,
            description  TEXT DEFAULT '',
            is_available INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS shifts (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            shift_date TEXT NOT NULL,
            is_active  INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS shift_employees (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            shift_id INTEGER NOT NULL REFERENCES shifts(id),
            user_id  INTEGER NOT NULL REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS orders (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            table_id     INTEGER NOT NULL REFERENCES tables(id),
            waiter_id    INTEGER NOT NULL REFERENCES users(id),
            shift_id     INTEGER NOT NULL REFERENCES shifts(id),
            guests_count INTEGER NOT NULL DEFAULT 1,
            status       TEXT NOT NULL DEFAULT 'accepted'
                         CHECK(status IN ('accepted','preparing','ready','paid')),
            created_at   TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS order_items (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id     INTEGER NOT NULL REFERENCES orders(id),
            menu_item_id INTEGER NOT NULL REFERENCES menu_items(id),
            quantity     INTEGER NOT NULL DEFAULT 1,
            price        REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS receipts (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id       INTEGER NOT NULL UNIQUE REFERENCES orders(id),
            payment_method TEXT NOT NULL CHECK(payment_method IN ('cash','card')),
            amount         REAL NOT NULL,
            created_at     TEXT NOT NULL
        );
    """)
    conn.commit()
    conn.close()


def seed_demo_data():
    conn = get_conn()
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
        conn.close()
        return

    def hp(p):
        return hashlib.sha256(p.encode()).hexdigest()

    today = date.today().isoformat()

    conn.execute("INSERT INTO users (full_name,username,password,role,phone,email,hire_date) VALUES (?,?,?,?,?,?,?)",
                 ("Иванов Иван Иванович", "admin", hp("admin123"), "admin", "+79001112233", "admin@cafe.ru", today))
    conn.execute("INSERT INTO users (full_name,username,password,role,phone,hire_date) VALUES (?,?,?,?,?,?)",
                 ("Петрова Мария Сергеевна", "waiter1", hp("waiter123"), "waiter", "+79002223344", today))
    conn.execute("INSERT INTO users (full_name,username,password,role,phone,hire_date) VALUES (?,?,?,?,?,?)",
                 ("Сидоров Алексей Петрович", "waiter2", hp("waiter123"), "waiter", "+79003334455", today))
    conn.execute("INSERT INTO users (full_name,username,password,role,phone,hire_date) VALUES (?,?,?,?,?,?)",
                 ("Козлов Дмитрий Николаевич", "cook1", hp("cook123"), "cook", "+79004445566", today))
    conn.execute("INSERT INTO users (full_name,username,password,role,phone,hire_date) VALUES (?,?,?,?,?,?)",
                 ("Новикова Елена Владимировна", "cook2", hp("cook123"), "cook", "+79005556677", today))
    conn.commit()

    for i in range(1, 9):
        conn.execute("INSERT INTO tables (number,capacity) VALUES (?,?)", (i, 4 if i <= 5 else 6))
    conn.commit()

    w1 = conn.execute("SELECT id FROM users WHERE username='waiter1'").fetchone()[0]
    w2 = conn.execute("SELECT id FROM users WHERE username='waiter2'").fetchone()[0]
    for t in range(1, 4):
        conn.execute("UPDATE tables SET waiter_id=? WHERE number=?", (w1, t))
    for t in range(4, 6):
        conn.execute("UPDATE tables SET waiter_id=? WHERE number=?", (w2, t))
    conn.commit()

    menu = [
        ("Борщ", "food", 250, "Классический борщ со сметаной"),
        ("Солянка", "food", 280, "Мясная солянка"),
        ("Котлета по-киевски", "food", 380, ""),
        ("Стейк из свинины", "food", 550, ""),
        ("Греческий салат", "food", 220, ""),
        ("Чай", "drink", 80, ""),
        ("Кофе американо", "drink", 120, ""),
        ("Сок апельсиновый", "drink", 150, ""),
        ("Лимонад", "drink", 130, ""),
        ("Вода минеральная", "drink", 70, ""),
    ]
    for name, cat, price, desc in menu:
        conn.execute("INSERT INTO menu_items (name,category,price,description) VALUES (?,?,?,?)",
                     (name, cat, price, desc))
    conn.commit()

    conn.execute("INSERT INTO shifts (shift_date, is_active) VALUES (?,1)", (today,))
    shift_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    for uid in conn.execute("SELECT id FROM users").fetchall():
        conn.execute("INSERT INTO shift_employees (shift_id,user_id) VALUES (?,?)", (shift_id, uid[0]))
    conn.commit()
    conn.close()


def db_check_login(username, password):
    h = hashlib.sha256(password.encode()).hexdigest()
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE username=? AND password=? AND is_fired=0",
                       (username, h)).fetchone()
    conn.close()
    return row


def db_get_active_shift():
    conn = get_conn()
    row = conn.execute("SELECT * FROM shifts WHERE is_active=1").fetchone()
    conn.close()
    return row


def db_get_order_total(order_id):
    conn = get_conn()
    val = conn.execute("SELECT SUM(price*quantity) FROM order_items WHERE order_id=?",
                       (order_id,)).fetchone()[0]
    conn.close()
    return val or 0.0


def db_get_order_items(order_id):
    conn = get_conn()
    rows = conn.execute("""
        SELECT oi.quantity, oi.price, m.name
        FROM order_items oi JOIN menu_items m ON oi.menu_item_id=m.id
        WHERE oi.order_id=?
    """, (order_id,)).fetchall()
    conn.close()
    return rows


def db_get_shift_employees(shift_id):
    conn = get_conn()
    rows = conn.execute("""
        SELECT u.id, u.full_name, u.role FROM shift_employees se
        JOIN users u ON se.user_id=u.id WHERE se.shift_id=?
    """, (shift_id,)).fetchall()
    conn.close()
    return rows


def db_get_orders_for_list(role, waiter_id=None, shift_id=None):
    conn = get_conn()
    base = """
        SELECT o.id, o.status, o.guests_count, o.created_at,
               t.number AS table_number, u.full_name AS waiter_name
        FROM orders o
        JOIN tables t ON o.table_id=t.id
        JOIN users u ON o.waiter_id=u.id
    """
    if role == "admin":
        rows = conn.execute(base + " ORDER BY o.created_at DESC").fetchall()
    elif role == "waiter":
        rows = conn.execute(base + " WHERE o.waiter_id=? AND o.shift_id=? ORDER BY o.created_at DESC",
                            (waiter_id, shift_id)).fetchall()
    else:
        rows = conn.execute(base + " WHERE o.status IN ('accepted','preparing','ready') ORDER BY o.created_at",
                            ).fetchall()
    conn.close()
    return rows


BG = "#F5F5F5"
BTN_COLOR = "#4A90D9"
BTN_FG = "white"
HDR_BG = "#2C3E50"
HDR_FG = "white"

STATUS_RU = {
    "accepted": "Принят",
    "preparing": "Готовится",
    "ready": "Готов",
    "paid": "Оплачен",
}

ROLE_RU = {"admin": "Администратор", "waiter": "Официант", "cook": "Повар"}


def btn(parent, text, command, **kw):
    kw.setdefault("bg", BTN_COLOR)
    kw.setdefault("fg", BTN_FG)
    return tk.Button(parent, text=text, command=command,
                     relief="flat", padx=10, pady=4, cursor="hand2", **kw)


def lbl(parent, text, **kw):
    return tk.Label(parent, text=text, bg=BG, **kw)


def entry_row(parent, label_text, row, default=""):
    lbl(parent, label_text).grid(row=row, column=0, sticky="e", padx=8, pady=4)
    var = tk.StringVar(value=default)
    e = tk.Entry(parent, textvariable=var, width=30)
    e.grid(row=row, column=1, sticky="w", padx=8, pady=4)
    return var


class LoginWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Кафе — Вход в систему")
        self.resizable(False, False)
        self.configure(bg=BG)
        self._center(360, 240)
        self._build()

    def _center(self, w, h):
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")

    def _build(self):
        hdr = tk.Frame(self, bg=HDR_BG)
        hdr.pack(fill="x")
        tk.Label(hdr, text="🍵  Система управления кафе", bg=HDR_BG, fg=HDR_FG,
                 font=("Arial", 13, "bold"), pady=12).pack()

        frm = tk.Frame(self, bg=BG, padx=30, pady=20)
        frm.pack()

        self.username_var = entry_row(frm, "Логин:", 0)
        self.password_var = entry_row(frm, "Пароль:", 1)
        frm.grid_slaves(row=1, column=1)[0].config(show="*")

        btn(frm, "Войти", self._login).grid(row=2, column=0, columnspan=2, pady=10)

    def _login(self):
        user = db_check_login(self.username_var.get().strip(),
                              self.password_var.get().strip())
        if not user:
            messagebox.showerror("Ошибка", "Неверный логин или пароль")
            return
        self.destroy()
        if user["role"] == "admin":
            AdminWindow(dict(user)).mainloop()
        elif user["role"] == "waiter":
            WaiterWindow(dict(user)).mainloop()
        else:
            CookWindow(dict(user)).mainloop()


class BaseWindow(tk.Tk):
    def __init__(self, user, title):
        super().__init__()
        self.user = user
        self.title(title)
        self.configure(bg=BG)

        try:
            self.state("zoomed")
        except tk.TclError:
            try:
                self.attributes("-zoomed", True)
            except tk.TclError:
                sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
                self.geometry(f"{sw}x{sh}+0+0")

        self._build_layout()

    def _build_layout(self):
        top = tk.Frame(self, bg=HDR_BG, height=50)
        top.pack(fill="x")
        tk.Label(top, text=f"🍵  Кафе ИС  |  {ROLE_RU[self.user['role']]}:  {self.user['full_name']}",
                 bg=HDR_BG, fg=HDR_FG, font=("Arial", 12, "bold")).pack(side="left", padx=15, pady=12)
        btn(top, "Выйти", self._logout).pack(side="right", padx=15, pady=8)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(body, bg=HDR_BG, width=180)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        self.workspace = tk.Frame(body, bg=BG)
        self.workspace.pack(side="left", fill="both", expand=True)

    def add_menu_btn(self, text, command):
        tk.Button(self.sidebar, text=text, command=command,
                  bg=HDR_BG, fg=HDR_FG, relief="flat",
                  font=("Arial", 10), anchor="w", padx=20, pady=8,
                  activebackground="#3D5166", activeforeground="white",
                  cursor="hand2").pack(fill="x")

    def clear_workspace(self):
        for w in self.workspace.winfo_children():
            w.destroy()

    def _logout(self):
        self.destroy()
        LoginWindow().mainloop()


def make_treeview(parent, columns, headings, widths):
    frame = tk.Frame(parent, bg=BG)
    frame.pack(fill="both", expand=True, padx=10, pady=10)

    scroll = ttk.Scrollbar(frame, orient="vertical")
    tree = ttk.Treeview(frame, columns=columns, show="headings",
                        yscrollcommand=scroll.set)
    scroll.config(command=tree.yview)

    for col, head, w in zip(columns, headings, widths):
        tree.heading(col, text=head)
        tree.column(col, width=w, anchor="center")

    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    return tree


class AdminWindow(BaseWindow):
    def __init__(self, user):
        super().__init__(user, "Администратор")
        self.add_menu_btn("Сотрудники", self.show_users)
        self.add_menu_btn("Заказы", self.show_orders)
        self.add_menu_btn("Смены", self.show_shifts)
        self.add_menu_btn("Отчёты", self.show_reports)
        self.show_users()

    def show_users(self):
        self.clear_workspace()
        frm = tk.Frame(self.workspace, bg=BG)
        frm.pack(fill="both", expand=True)

        tk.Label(frm, text="Сотрудники", bg=BG, font=("Arial", 14, "bold")).pack(anchor="w", padx=15, pady=10)
        btn(frm, "+ Добавить сотрудника", self._add_user_dialog).pack(anchor="w", padx=15, pady=4)

        cols = ("id", "full_name", "role", "phone", "status")
        tree = make_treeview(frm, cols,
                             ("ID", "ФИО", "Роль", "Телефон", "Статус"),
                             (0, 250, 120, 150, 100))
        tree.column("id", width=0, stretch=False)
        tree.heading("id", text="")

        conn = get_conn()
        for row in conn.execute("SELECT * FROM users ORDER BY full_name").fetchall():
            tree.insert("", "end", values=(
                row["id"],
                row["full_name"], ROLE_RU[row["role"]],
                row["phone"], "Уволен" if row["is_fired"] else "Работает"
            ))
        conn.close()

        def on_double_click(event):
            sel = tree.selection()
            if sel:
                user_id = tree.item(sel[0])["values"][0]
                self._open_user_card(int(user_id))

        tree.bind("<Double-1>", on_double_click)
        lbl(frm, "Двойной клик — открыть карточку сотрудника", font=("Arial", 8),
            fg="gray").pack(anchor="w", padx=15)

    def _add_user_dialog(self):
        win = tk.Toplevel(self)
        win.title("Новый сотрудник")
        win.configure(bg=BG)
        win.grab_set()
        win.geometry("850x600")

        frm = tk.Frame(win, bg=BG, padx=20, pady=15)
        frm.pack(fill="both", expand=True)

        name_var = entry_row(frm, "ФИО:", 0)
        login_var = entry_row(frm, "Логин:", 1)
        pass_var = entry_row(frm, "Пароль:", 2)
        phone_var = entry_row(frm, "Телефон:", 3)
        email_var = entry_row(frm, "Email:", 4)

        lbl(frm, "Роль:").grid(row=5, column=0, sticky="e", padx=8, pady=4)
        role_var = tk.StringVar(value="waiter")
        ttk.Combobox(frm, textvariable=role_var,
                     values=["admin", "waiter", "cook"],
                     state="readonly", width=28).grid(row=5, column=1, sticky="w", padx=8)

        photo_var = tk.StringVar()
        contract_var = tk.StringVar()

        # ---------- ФОТО (Canvas 160x160) ----------
        lbl(frm, "Фото:").grid(row=6, column=0, sticky="ne", padx=8, pady=6)
        photo_canvas = tk.Canvas(frm, width=160, height=160, bg="white", highlightthickness=1,
                                 highlightbackground="gray")
        photo_canvas.grid(row=6, column=1, padx=10, pady=6, sticky="n")
        photo_canvas.create_text(80, 80, text="(нет фото)", fill="gray")

        def update_photo_preview():
            photo_canvas.delete("all")
            if not HAS_PIL:
                photo_canvas.create_text(80, 80, text="Pillow не установлен", fill="red", width=150)
                return
            path = photo_var.get().strip()
            if path and os.path.exists(path):
                try:
                    img = Image.open(path)
                    img.thumbnail((150, 150))
                    tk_img = ImageTk.PhotoImage(img)
                    photo_canvas.image = tk_img
                    photo_canvas.create_image(80, 80, image=tk_img)
                except Exception as e:
                    photo_canvas.create_text(80, 80, text=f"Ошибка:\n{e}", fill="red", width=150)
            else:
                photo_canvas.create_text(80, 80, text="(нет фото)", fill="gray")

        def choose_photo():
            path = filedialog.askopenfilename(
                parent=win, title="Выберите фото",
                filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp"), ("Все файлы", "*.*")])
            if path:
                photo_var.set(path)
                update_photo_preview()

        btn(frm, "Выбрать фото", choose_photo).grid(row=7, column=1, padx=10, pady=4, sticky="w")

        # ---------- ДОГОВОР (Canvas 160x160) ----------
        lbl(frm, "Договор:").grid(row=6, column=2, sticky="ne", padx=8, pady=6)
        contract_canvas = tk.Canvas(frm, width=160, height=160, bg="white", highlightthickness=1,
                                    highlightbackground="gray")
        contract_canvas.grid(row=6, column=3, padx=10, pady=6, sticky="n")
        contract_canvas.create_text(80, 80, text="(нет файла)", fill="gray")

        def update_contract_preview():
            contract_canvas.delete("all")
            path = contract_var.get().strip()
            if path and os.path.exists(path):
                if path.lower().endswith(".pdf"):
                    contract_canvas.create_text(80, 80, text="PDF-документ\n(открыть отдельно)", fill="#2C3E50",
                                                width=150)
                elif HAS_PIL:
                    try:
                        img = Image.open(path)
                        img.thumbnail((150, 150))
                        tk_img = ImageTk.PhotoImage(img)
                        contract_canvas.image = tk_img
                        contract_canvas.create_image(80, 80, image=tk_img)
                    except Exception as e:
                        contract_canvas.create_text(80, 80, text=f"Ошибка:\n{e}", fill="red", width=150)
                else:
                    contract_canvas.create_text(80, 80, text="Pillow не установлен", fill="red", width=150)
            else:
                contract_canvas.create_text(80, 80, text="(нет файла)", fill="gray")

        def choose_contract():
            path = filedialog.askopenfilename(
                parent=win, title="Выберите скан договора",
                filetypes=[("PDF / изображения", "*.pdf *.png *.jpg"), ("Все файлы", "*.*")])
            if path:
                contract_var.set(path)
                update_contract_preview()

        btn(frm, "Выбрать договор", choose_contract).grid(row=7, column=3, padx=10, pady=4, sticky="w")

        def save():
            if not name_var.get() or not login_var.get() or not pass_var.get():
                messagebox.showwarning("Внимание", "Заполните ФИО, логин и пароль", parent=win)
                return
            conn = get_conn()
            existing = conn.execute("SELECT id FROM users WHERE username=?",
                                    (login_var.get(),)).fetchone()
            conn.close()
            if existing:
                messagebox.showerror("Ошибка", "Логин уже занят", parent=win)
                return
            h = hashlib.sha256(pass_var.get().encode()).hexdigest()
            conn = get_conn()
            conn.execute(
                "INSERT INTO users (full_name,username,password,role,phone,email,hire_date,photo_path,contract_path) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (name_var.get(), login_var.get(), h, role_var.get(),
                 phone_var.get(), email_var.get(), date.today().isoformat(),
                 photo_var.get(), contract_var.get()))
            conn.commit()
            conn.close()
            messagebox.showinfo("Готово", "Сотрудник добавлен", parent=win)
            win.destroy()
            self.show_users()

        btn(frm, "Сохранить", save).grid(row=8, column=0, columnspan=4, pady=12)

    def _open_user_card(self, user_id):
        conn = get_conn()
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        conn.close()
        if not row:
            messagebox.showerror("Ошибка", "Сотрудник не найден")
            return
        u = dict(row)

        win = tk.Toplevel(self)
        win.title(f"Карточка: {u['full_name']}")
        win.configure(bg=BG)
        win.grab_set()
        win.geometry("850x600")

        frm = tk.Frame(win, bg=BG, padx=20, pady=15)
        frm.pack(fill="both", expand=True)

        name_var = entry_row(frm, "ФИО:", 0, u["full_name"])
        phone_var = entry_row(frm, "Телефон:", 1, u["phone"])
        email_var = entry_row(frm, "Email:", 2, u["email"])

        photo_var = tk.StringVar(value=u["photo_path"] or "")
        contract_var = tk.StringVar(value=u["contract_path"] or "")

        # ---------- ФОТО ----------
        lbl(frm, "Фото:").grid(row=3, column=0, sticky="ne", padx=8, pady=6)
        photo_canvas = tk.Canvas(frm, width=160, height=160, bg="white", highlightthickness=1,
                                 highlightbackground="gray")
        photo_canvas.grid(row=3, column=1, padx=10, pady=6, sticky="n")
        photo_canvas.create_text(80, 80, text="(нет фото)", fill="gray")

        def update_photo_preview():
            photo_canvas.delete("all")
            if not HAS_PIL:
                photo_canvas.create_text(80, 80, text="Pillow не установлен", fill="red", width=150)
                return
            path = photo_var.get().strip()
            if path and os.path.exists(path):
                try:
                    img = Image.open(path)
                    img.thumbnail((150, 150))
                    tk_img = ImageTk.PhotoImage(img)
                    photo_canvas.image = tk_img
                    photo_canvas.create_image(80, 80, image=tk_img)
                except Exception as e:
                    photo_canvas.create_text(80, 80, text=f"Ошибка:\n{e}", fill="red", width=150)
            else:
                photo_canvas.create_text(80, 80, text="(нет фото)", fill="gray")

        def choose_photo():
            path = filedialog.askopenfilename(
                parent=win, title="Выберите фото",
                filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp"), ("Все файлы", "*.*")])
            if path:
                photo_var.set(path)
                update_photo_preview()

        btn(frm, "Выбрать фото", choose_photo).grid(row=4, column=1, padx=10, pady=4, sticky="w")

        # ---------- ДОГОВОР ----------
        lbl(frm, "Договор:").grid(row=3, column=2, sticky="ne", padx=8, pady=6)
        contract_canvas = tk.Canvas(frm, width=160, height=160, bg="white", highlightthickness=1,
                                    highlightbackground="gray")
        contract_canvas.grid(row=3, column=3, padx=10, pady=6, sticky="n")
        contract_canvas.create_text(80, 80, text="(нет файла)", fill="gray")

        def update_contract_preview():
            contract_canvas.delete("all")
            path = contract_var.get().strip()
            if path and os.path.exists(path):
                if path.lower().endswith(".pdf"):
                    contract_canvas.create_text(80, 80, text="PDF-документ\n(открыть отдельно)", fill="#2C3E50",
                                                width=150)
                elif HAS_PIL:
                    try:
                        img = Image.open(path)
                        img.thumbnail((150, 150))
                        tk_img = ImageTk.PhotoImage(img)
                        contract_canvas.image = tk_img
                        contract_canvas.create_image(80, 80, image=tk_img)
                    except Exception as e:
                        contract_canvas.create_text(80, 80, text=f"Ошибка:\n{e}", fill="red", width=150)
                else:
                    contract_canvas.create_text(80, 80, text="Pillow не установлен", fill="red", width=150)
            else:
                contract_canvas.create_text(80, 80, text="(нет файла)", fill="gray")

        def choose_contract():
            path = filedialog.askopenfilename(
                parent=win, title="Выберите скан договора",
                filetypes=[("PDF / изображения", "*.pdf *.png *.jpg"), ("Все файлы", "*.*")])
            if path:
                contract_var.set(path)
                update_contract_preview()

        btn(frm, "Выбрать договор", choose_contract).grid(row=4, column=3, padx=10, pady=4, sticky="w")

        update_photo_preview()
        update_contract_preview()

        lbl(frm, f"Роль: {ROLE_RU[u['role']]}").grid(row=5, column=0, columnspan=2, pady=6, sticky="w")
        lbl(frm, f"Статус: {'Уволен' if u['is_fired'] else 'Работает'}",
            fg="red" if u["is_fired"] else "green").grid(row=6, column=0, columnspan=2, sticky="w")

        def save():
            conn = get_conn()
            conn.execute(
                "UPDATE users SET full_name=?,phone=?,email=?,photo_path=?,contract_path=? WHERE id=?",
                (name_var.get(), phone_var.get(), email_var.get(),
                 photo_var.get(), contract_var.get(), user_id))
            conn.commit()
            conn.close()
            messagebox.showinfo("Готово", "Данные сохранены", parent=win)
            win.destroy()
            self.show_users()

        def fire():
            if messagebox.askyesno("Подтверждение", "Перевести в статус «Уволен»?", parent=win):
                conn = get_conn()
                conn.execute("UPDATE users SET is_fired=1 WHERE id=?", (user_id,))
                conn.commit()
                conn.close()
                win.destroy()
                self.show_users()

        bf = tk.Frame(frm, bg=BG)
        bf.grid(row=7, column=0, columnspan=4, pady=12)
        btn(bf, "Сохранить", save).pack(side="left", padx=5)
        if not u["is_fired"]:
            btn(bf, "Уволить", fire, bg="#E74C3C").pack(side="left", padx=5)

    def show_orders(self):
        self.clear_workspace()
        frm = tk.Frame(self.workspace, bg=BG)
        frm.pack(fill="both", expand=True)

        tk.Label(frm, text="Все заказы", bg=BG, font=("Arial", 14, "bold")).pack(anchor="w", padx=15, pady=10)

        cols = ("id", "table", "waiter", "guests", "status", "created_at")
        tree = make_treeview(frm, cols,
                             ("№", "Столик", "Официант", "Гостей", "Статус", "Время"),
                             (50, 80, 200, 70, 110, 160))

        for row in db_get_orders_for_list("admin"):
            tree.insert("", "end", values=(
                row["id"], row["table_number"], row["waiter_name"],
                row["guests_count"], STATUS_RU[row["status"]], row["created_at"]
            ))

        def on_double(event):
            sel = tree.selection()
            if sel:
                order_id = tree.item(sel[0])["values"][0]
                self._open_order_card(order_id)

        tree.bind("<Double-1>", on_double)
        lbl(frm, "Двойной клик — открыть карточку заказа", font=("Arial", 8), fg="gray").pack(anchor="w", padx=15)

    def _open_order_card(self, order_id):
        conn = get_conn()
        order = dict(conn.execute("""
            SELECT o.*,t.number AS table_number,u.full_name AS waiter_name
            FROM orders o JOIN tables t ON o.table_id=t.id JOIN users u ON o.waiter_id=u.id
            WHERE o.id=?""", (order_id,)).fetchone())
        conn.close()

        win = tk.Toplevel(self)
        win.title(f"Заказ #{order_id}")
        win.configure(bg=BG)
        win.grab_set()

        frm = tk.Frame(win, bg=BG, padx=20, pady=15)
        frm.pack()

        info = [
            ("Номер заказа:", order_id),
            ("Столик:", order["table_number"]),
            ("Официант:", order["waiter_name"]),
            ("Гостей:", order["guests_count"]),
            ("Статус:", STATUS_RU[order["status"]]),
            ("Создан:", order["created_at"]),
        ]
        for i, (k, v) in enumerate(info):
            lbl(frm, k, font=("Arial", 10, "bold")).grid(row=i, column=0, sticky="e", padx=8, pady=3)
            lbl(frm, str(v)).grid(row=i, column=1, sticky="w", padx=8)

        tk.Label(frm, text="Позиции:", bg=BG, font=("Arial", 10, "bold")).grid(
            row=len(info), column=0, sticky="w", padx=8, pady=(10, 2))
        items_frame = tk.Frame(frm, bg=BG)
        items_frame.grid(row=len(info) + 1, column=0, columnspan=2, sticky="w", padx=8)

        total = 0.0
        for it in db_get_order_items(order_id):
            sub = it["price"] * it["quantity"]
            total += sub
            lbl(items_frame, f"• {it['name']}  x{it['quantity']}  = {sub:.2f} ₽").pack(anchor="w")

        lbl(frm, f"Итого: {total:.2f} ₽", font=("Arial", 11, "bold")).grid(
            row=len(info) + 2, column=0, columnspan=2, pady=8)

        if order["status"] != "paid":
            lbl(frm, "Статус:").grid(row=len(info) + 3, column=0, sticky="e", padx=8)
            status_var = tk.StringVar(value=order["status"])
            ttk.Combobox(frm, textvariable=status_var,
                         values=["accepted", "preparing", "ready"],
                         state="readonly", width=18).grid(row=len(info) + 3, column=1, sticky="w", padx=8)

            def save_status():
                conn = get_conn()
                conn.execute("UPDATE orders SET status=? WHERE id=?", (status_var.get(), order_id))
                conn.commit()
                conn.close()
                messagebox.showinfo("Готово", "Статус обновлён", parent=win)
                win.destroy()
                self.show_orders()

            btn(frm, "Сохранить статус", save_status).grid(
                row=len(info) + 4, column=0, columnspan=2, pady=10)

    def show_shifts(self):
        self.clear_workspace()
        frm = tk.Frame(self.workspace, bg=BG)
        frm.pack(fill="both", expand=True)

        tk.Label(frm, text="Смены", bg=BG, font=("Arial", 14, "bold")).pack(anchor="w", padx=15, pady=10)
        btn(frm, "+ Создать смену", self._create_shift_dialog).pack(anchor="w", padx=15, pady=4)

        cols = ("shift_date", "is_active", "count")
        tree = make_treeview(frm, cols,
                             ("Дата", "Статус", "Сотрудников"),
                             (150, 120, 120))

        conn = get_conn()
        for s in conn.execute("SELECT * FROM shifts ORDER BY shift_date DESC").fetchall():
            count = conn.execute("SELECT COUNT(*) FROM shift_employees WHERE shift_id=?",
                                 (s["id"],)).fetchone()[0]
            tree.insert("", "end", iid=str(s["id"]), values=(
                s["shift_date"],
                "Активна" if s["is_active"] else "—", count
            ))
        conn.close()

        def on_double(event):
            sel = tree.selection()
            if sel:
                sid = int(sel[0])
                self._open_shift_card(sid)

        tree.bind("<Double-1>", on_double)
        lbl(frm, "Двойной клик — открыть смену / активировать", font=("Arial", 8), fg="gray").pack(anchor="w", padx=15)

    def _create_shift_dialog(self):
        win = tk.Toplevel(self)
        win.title("Новая смена")
        win.configure(bg=BG)
        win.grab_set()

        frm = tk.Frame(win, bg=BG, padx=20, pady=15)
        frm.pack()

        today = date.today()
        max_date = today + timedelta(days=5)
        date_var = entry_row(frm, "Дата (ГГГГ-ММ-ДД):", 0, today.isoformat())
        lbl(frm, f"Допустимо: {today} — {max_date}", fg="gray",
            font=("Arial", 8)).grid(row=1, column=0, columnspan=2)

        tk.Label(frm, text="Сотрудники (от 4 до 7):", bg=BG).grid(
            row=2, column=0, columnspan=2, pady=(10, 0))

        list_frame = tk.Frame(frm, bg=BG)
        list_frame.grid(row=3, column=0, columnspan=2, sticky="w")

        checks = {}
        conn = get_conn()
        workers = conn.execute("SELECT id,full_name,role FROM users WHERE is_fired=0").fetchall()
        conn.close()
        for w in workers:
            var = tk.BooleanVar()
            tk.Checkbutton(list_frame, text=f"{w['full_name']} ({ROLE_RU[w['role']]})",
                           variable=var, bg=BG).pack(anchor="w")
            checks[w["id"]] = var

        def save():
            try:
                d = date.fromisoformat(date_var.get().strip())
            except ValueError:
                messagebox.showerror("Ошибка", "Неверный формат даты", parent=win)
                return
            if not (today <= d <= max_date):
                messagebox.showerror("Ошибка", f"Дата должна быть от {today} до {max_date}", parent=win)
                return
            selected = [uid for uid, var in checks.items() if var.get()]
            if not (4 <= len(selected) <= 7):
                messagebox.showerror("Ошибка", "Выберите от 4 до 7 сотрудников", parent=win)
                return
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("INSERT INTO shifts (shift_date) VALUES (?)", (d.isoformat(),))
            sid = cur.lastrowid
            for uid in selected:
                cur.execute("INSERT INTO shift_employees (shift_id,user_id) VALUES (?,?)", (sid, uid))
            conn.commit()
            conn.close()
            messagebox.showinfo("Готово", "Смена создана", parent=win)
            win.destroy()
            self.show_shifts()

        btn(frm, "Создать", save).grid(row=4, column=0, columnspan=2, pady=12)

    def _open_shift_card(self, shift_id):
        conn = get_conn()
        shift = dict(conn.execute("SELECT * FROM shifts WHERE id=?", (shift_id,)).fetchone())
        employees = db_get_shift_employees(shift_id)
        conn.close()

        win = tk.Toplevel(self)
        win.title(f"Смена {shift['shift_date']}")
        win.configure(bg=BG)
        win.grab_set()

        frm = tk.Frame(win, bg=BG, padx=20, pady=15)
        frm.pack()

        lbl(frm, f"Дата: {shift['shift_date']}", font=("Arial", 11, "bold")).pack(anchor="w")
        lbl(frm, f"Статус: {'Активна' if shift['is_active'] else 'Неактивна'}",
            fg="green" if shift["is_active"] else "gray").pack(anchor="w", pady=4)

        lbl(frm, "Сотрудники:", font=("Arial", 10, "bold")).pack(anchor="w", pady=(8, 2))
        for emp in employees:
            lbl(frm, f"  • {emp['full_name']} — {ROLE_RU[emp['role']]}").pack(anchor="w")

        if not shift["is_active"]:
            def activate():
                conn = get_conn()
                conn.execute("UPDATE shifts SET is_active=0")
                conn.execute("UPDATE shifts SET is_active=1 WHERE id=?", (shift_id,))
                conn.commit()
                conn.close()
                messagebox.showinfo("Готово", "Смена активирована", parent=win)
                win.destroy()
                self.show_shifts()

            btn(frm, "Активировать смену", activate).pack(pady=12)

    def show_reports(self):
        self.clear_workspace()
        frm = tk.Frame(self.workspace, bg=BG)
        frm.pack(fill="both", expand=True, padx=20, pady=20)

        tk.Label(frm, text="Отчёты", bg=BG, font=("Arial", 14, "bold")).pack(anchor="w", pady=10)

        shift = db_get_active_shift()
        if not shift:
            lbl(frm, "Нет активной смены. Активируйте смену в разделе «Смены».",
                fg="red").pack(anchor="w")
            return

        lbl(frm, f"Активная смена: {shift['shift_date']}", font=("Arial", 10)).pack(anchor="w", pady=4)

        btn(frm, "Отчёт по всем заказам смены",
            lambda: self._generate_report(shift["id"], only_paid=False)).pack(anchor="w", pady=6)
        btn(frm, "Отчёт о выручке (только оплаченные)",
            lambda: self._generate_report(shift["id"], only_paid=True)).pack(anchor="w", pady=6)

    def _generate_report(self, shift_id, only_paid):
        conn = get_conn()
        if only_paid:
            orders = conn.execute("""
                SELECT o.*, t.number AS table_number, u.full_name AS waiter_name,
                       r.payment_method, r.amount
                FROM orders o
                JOIN tables t ON o.table_id=t.id
                JOIN users u ON o.waiter_id=u.id
                LEFT JOIN receipts r ON r.order_id=o.id
                WHERE o.shift_id=? AND o.status='paid'
                ORDER BY o.created_at
            """, (shift_id,)).fetchall()
        else:
            orders = conn.execute("""
                SELECT o.*, t.number AS table_number, u.full_name AS waiter_name,
                       r.payment_method, r.amount
                FROM orders o
                JOIN tables t ON o.table_id=t.id
                JOIN users u ON o.waiter_id=u.id
                LEFT JOIN receipts r ON r.order_id=o.id
                WHERE o.shift_id=?
                ORDER BY o.created_at
            """, (shift_id,)).fetchall()
        conn.close()

        fmt_win = tk.Toplevel(self)
        fmt_win.title("Формат отчёта")
        fmt_win.configure(bg=BG)
        fmt_win.grab_set()

        tk.Label(fmt_win, text="Выберите формат:", bg=BG, font=("Arial", 11)).pack(padx=20, pady=15)
        fmt_var = tk.StringVar(value="xlsx")
        tk.Radiobutton(fmt_win, text="XLSX (Excel)", variable=fmt_var, value="xlsx", bg=BG).pack()
        tk.Radiobutton(fmt_win, text="PDF", variable=fmt_var, value="pdf", bg=BG).pack()

        def choose_and_save():
            fmt = fmt_var.get()
            if fmt == "xlsx":
                path = filedialog.asksaveasfilename(
                    parent=fmt_win, defaultextension=".xlsx",
                    filetypes=[("Excel", "*.xlsx")], title="Сохранить отчёт")
                if path:
                    _save_xlsx(orders, path, only_paid)
                    messagebox.showinfo("Готово", f"Отчёт сохранён:\n{path}", parent=fmt_win)
                    fmt_win.destroy()
            else:
                path = filedialog.asksaveasfilename(
                    parent=fmt_win, defaultextension=".pdf",
                    filetypes=[("PDF", "*.pdf")], title="Сохранить отчёт")
                if path:
                    _save_pdf(orders, path, only_paid)
                    messagebox.showinfo("Готово", f"Отчёт сохранён:\n{path}", parent=fmt_win)
                    fmt_win.destroy()

        btn(fmt_win, "Сохранить", choose_and_save).pack(pady=15)


class WaiterWindow(BaseWindow):
    def __init__(self, user):
        super().__init__(user, "Официант")
        self.shift = db_get_active_shift()
        self.add_menu_btn("Мои заказы", self.show_orders)
        self.add_menu_btn("Новый заказ", self.show_new_order)
        self.add_menu_btn("Мой отчёт", self.show_my_report)
        self.show_orders()

    def show_orders(self):
        self.clear_workspace()
        frm = tk.Frame(self.workspace, bg=BG)
        frm.pack(fill="both", expand=True)

        tk.Label(frm, text="Заказы за смену", bg=BG, font=("Arial", 14, "bold")).pack(anchor="w", padx=15, pady=10)

        if not self.shift:
            lbl(frm, "Нет активной смены", fg="red").pack(padx=15)
            return

        cols = ("id", "table", "guests", "status", "created_at")
        tree = make_treeview(frm, cols,
                             ("№", "Столик", "Гостей", "Статус", "Время"),
                             (60, 80, 70, 110, 160))

        for row in db_get_orders_for_list("waiter", self.user["id"], self.shift["id"]):
            tree.insert("", "end", values=(
                row["id"], row["table_number"], row["guests_count"],
                STATUS_RU[row["status"]], row["created_at"]
            ))

        def on_double(event):
            sel = tree.selection()
            if sel:
                order_id = tree.item(sel[0])["values"][0]
                self._open_order_card(order_id)

        tree.bind("<Double-1>", on_double)
        lbl(frm, "Двойной клик — открыть карточку заказа", font=("Arial", 8), fg="gray").pack(anchor="w", padx=15)

    def _open_order_card(self, order_id):
        conn = get_conn()
        order = dict(conn.execute("""
            SELECT o.*,t.number AS table_number FROM orders o
            JOIN tables t ON o.table_id=t.id WHERE o.id=?""", (order_id,)).fetchone())
        receipt = conn.execute("SELECT * FROM receipts WHERE order_id=?", (order_id,)).fetchone()
        conn.close()

        win = tk.Toplevel(self)
        win.title(f"Заказ #{order_id}")
        win.configure(bg=BG)
        win.grab_set()

        frm = tk.Frame(win, bg=BG, padx=20, pady=15)
        frm.pack()

        lbl(frm, f"Заказ № {order_id}", font=("Arial", 12, "bold")).pack(anchor="w")
        lbl(frm, f"Столик: {order['table_number']}").pack(anchor="w")
        lbl(frm, f"Гостей: {order['guests_count']}").pack(anchor="w")
        lbl(frm, f"Статус: {STATUS_RU[order['status']]}").pack(anchor="w")
        lbl(frm, f"Создан: {order['created_at']}").pack(anchor="w", pady=(0, 8))

        lbl(frm, "Позиции заказа:", font=("Arial", 10, "bold")).pack(anchor="w")
        total = 0.0
        for it in db_get_order_items(order_id):
            sub = it["price"] * it["quantity"]
            total += sub
            lbl(frm, f"  • {it['name']}  x{it['quantity']}  = {sub:.2f} ₽").pack(anchor="w")
        lbl(frm, f"Итого: {total:.2f} ₽", font=("Arial", 11, "bold")).pack(anchor="w", pady=6)

        if order["status"] not in ("paid",):
            lbl(frm, "Изменить статус:", font=("Arial", 10, "bold")).pack(anchor="w", pady=(10, 2))
            status_var = tk.StringVar(value=order["status"])
            ttk.Combobox(frm, textvariable=status_var,
                         values=["accepted", "paid"],
                         state="readonly", width=18).pack(anchor="w")

            def save_status():
                conn = get_conn()
                conn.execute("UPDATE orders SET status=? WHERE id=?", (status_var.get(), order_id))
                conn.commit()
                conn.close()
                win.destroy()
                self.show_orders()

            btn(frm, "Сохранить статус", save_status).pack(anchor="w", pady=4)

        if order["status"] != "paid" and not receipt:
            lbl(frm, "Оплата:", font=("Arial", 10, "bold")).pack(anchor="w", pady=(10, 2))
            pay_var = tk.StringVar(value="cash")
            ttk.Combobox(frm, textvariable=pay_var,
                         values=["cash", "card"],
                         state="readonly", width=18).pack(anchor="w")

            def pay():
                conn = get_conn()
                conn.execute(
                    "INSERT INTO receipts (order_id,payment_method,amount,created_at) VALUES (?,?,?,?)",
                    (order_id, pay_var.get(), total, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                conn.execute("UPDATE orders SET status='paid' WHERE id=?", (order_id,))
                conn.commit()
                conn.close()
                messagebox.showinfo("Готово",
                                    f"Ордер создан. Способ: {'Наличные' if pay_var.get() == 'cash' else 'Безналичные'}\n"
                                    f"Сумма: {total:.2f} ₽", parent=win)
                win.destroy()
                self.show_orders()

            btn(frm, "Принять оплату и создать ордер", pay).pack(anchor="w", pady=6)

        if receipt:
            pay_name = "Наличные" if receipt["payment_method"] == "cash" else "Безналичные"
            lbl(frm, f"Оплачено: {pay_name}, {receipt['amount']:.2f} ₽",
                fg="green", font=("Arial", 10, "bold")).pack(anchor="w", pady=6)

    def show_new_order(self):
        self.clear_workspace()
        frm = tk.Frame(self.workspace, bg=BG)
        frm.pack(fill="both", expand=True, padx=20, pady=15)

        if not self.shift:
            lbl(frm, "Нет активной смены", fg="red").pack()
            return

        tk.Label(frm, text="Новый заказ", bg=BG, font=("Arial", 14, "bold")).pack(anchor="w", pady=10)

        lbl(frm, "Столик:").pack(anchor="w")
        conn = get_conn()
        tables = conn.execute("SELECT id,number,capacity FROM tables ORDER BY number").fetchall()
        conn.close()
        table_map = {f"Стол №{t['number']} (мест: {t['capacity']})": t["id"] for t in tables}
        table_var = tk.StringVar()
        ttk.Combobox(frm, textvariable=table_var, values=list(table_map.keys()),
                     state="readonly", width=30).pack(anchor="w", pady=4)

        lbl(frm, "Количество гостей:").pack(anchor="w", pady=(8, 0))
        guests_var = tk.StringVar(value="1")
        tk.Spinbox(frm, from_=1, to=20, textvariable=guests_var, width=6).pack(anchor="w", pady=4)

        lbl(frm, "Добавить позицию:", font=("Arial", 10, "bold")).pack(anchor="w", pady=(10, 2))
        conn = get_conn()
        menu_items = conn.execute(
            "SELECT id,name,category,price FROM menu_items WHERE is_available=1 ORDER BY category,name"
        ).fetchall()
        conn.close()
        item_map = {f"{m['name']} ({m['category']}) — {m['price']:.0f}₽": m for m in menu_items}

        item_var = tk.StringVar()
        item_combo = ttk.Combobox(frm, textvariable=item_var, values=list(item_map.keys()),
                                  state="readonly", width=40)
        item_combo.pack(anchor="w", pady=2)

        qty_var = tk.StringVar(value="1")
        tk.Spinbox(frm, from_=1, to=50, textvariable=qty_var, width=6).pack(anchor="w", pady=2)

        added_items = []

        listbox = tk.Listbox(frm, width=55, height=4)
        listbox.pack(anchor="w", pady=6)

        def add_item():
            key = item_var.get()
            if not key:
                return
            m = item_map[key]
            qty = int(qty_var.get())
            added_items.append({"menu_item_id": m["id"], "quantity": qty, "price": m["price"], "name": m["name"]})
            listbox.insert("end", f"{m['name']}  x{qty}  = {m['price'] * qty:.2f}₽")

        def remove_item():
            sel = listbox.curselection()
            if sel:
                listbox.delete(sel[0])
                added_items.pop(sel[0])

        bf = tk.Frame(frm, bg=BG)
        bf.pack(anchor="w")
        btn(bf, "Добавить позицию", add_item).pack(side="left", padx=(0, 8))
        btn(bf, "Удалить выбранное", remove_item, bg="#E74C3C").pack(side="left")

        def save_order():
            if not table_var.get():
                messagebox.showwarning("Внимание", "Выберите столик")
                return
            if not added_items:
                messagebox.showwarning("Внимание", "Добавьте хотя бы одну позицию")
                return
            table_id = table_map[table_var.get()]
            conn = get_conn()
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO orders (table_id,waiter_id,shift_id,guests_count,created_at) VALUES (?,?,?,?,?)",
                (table_id, self.user["id"], self.shift["id"],
                 int(guests_var.get()), datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            order_id = cur.lastrowid
            for it in added_items:
                cur.execute(
                    "INSERT INTO order_items (order_id,menu_item_id,quantity,price) VALUES (?,?,?,?)",
                    (order_id, it["menu_item_id"], it["quantity"], it["price"]))
            conn.commit()
            conn.close()
            messagebox.showinfo("Готово", f"Заказ #{order_id} создан!")
            self.show_orders()

        btn(frm, "Создать заказ", save_order).pack(side="bottom", anchor="w", pady=15)

    def show_my_report(self):
        if not self.shift:
            messagebox.showwarning("Внимание", "Нет активной смены")
            return

        conn = get_conn()
        orders = conn.execute("""
            SELECT o.*, t.number AS table_number, u.full_name AS waiter_name
            FROM orders o
            JOIN tables t ON o.table_id=t.id
            JOIN users u ON o.waiter_id=u.id
            WHERE o.waiter_id=? AND o.shift_id=?
            ORDER BY o.created_at
        """, (self.user["id"], self.shift["id"])).fetchall()

        win = tk.Toplevel(self)
        win.title("Отчёт официанта")
        win.configure(bg=BG)

        frm = tk.Frame(win, bg=BG, padx=20, pady=15)
        frm.pack(fill="both", expand=True)

        tk.Label(frm, text=f"Отчёт официанта: {self.user['full_name']}",
                 bg=BG, font=("Arial", 13, "bold")).pack(anchor="w")
        tk.Label(frm, text=f"Смена: {self.shift['shift_date']}",
                 bg=BG).pack(anchor="w", pady=4)

        cols = ("id", "table", "guests", "status", "total", "created_at")
        tree = make_treeview(frm, cols,
                             ("№", "Столик", "Гостей", "Статус", "Сумма ₽", "Время"),
                             (50, 70, 70, 110, 100, 160))

        grand_total = 0.0
        for o in orders:
            total = db_get_order_total(o["id"])
            grand_total += total
            tree.insert("", "end", values=(
                o["id"], o["table_number"], o["guests_count"],
                STATUS_RU[o["status"]], f"{total:.2f}", o["created_at"]
            ))

        lbl(frm, f"Всего заказов: {len(orders)}    Итого: {grand_total:.2f} ₽",
            font=("Arial", 11, "bold")).pack(anchor="w", pady=10)

        def save_report():
            fmt_win = tk.Toplevel(win)
            fmt_win.title("Формат")
            fmt_win.configure(bg=BG)
            fmt_win.grab_set()
            fmt_var = tk.StringVar(value="xlsx")
            tk.Radiobutton(fmt_win, text="XLSX", variable=fmt_var, value="xlsx", bg=BG).pack(padx=20, pady=5)
            tk.Radiobutton(fmt_win, text="PDF", variable=fmt_var, value="pdf", bg=BG).pack(padx=20, pady=5)

            def do_save():
                fmt = fmt_var.get()
                if fmt == "xlsx":
                    path = filedialog.asksaveasfilename(
                        parent=fmt_win, defaultextension=".xlsx",
                        filetypes=[("Excel", "*.xlsx")])
                    if path:
                        _save_xlsx(orders, path, False)
                        messagebox.showinfo("Готово", f"Сохранено: {path}", parent=fmt_win)
                        fmt_win.destroy()
                else:
                    path = filedialog.asksaveasfilename(
                        parent=fmt_win, defaultextension=".pdf",
                        filetypes=[("PDF", "*.pdf")])
                    if path:
                        _save_pdf(orders, path, False)
                        messagebox.showinfo("Готово", f"Сохранено: {path}", parent=fmt_win)
                        fmt_win.destroy()

            btn(fmt_win, "Сохранить", do_save).pack(pady=10)

        btn(frm, "Сохранить отчёт", save_report).pack(anchor="w")


class CookWindow(BaseWindow):
    def __init__(self, user):
        super().__init__(user, "Повар")
        self.add_menu_btn("Заказы", self.show_orders)
        self.show_orders()

    def show_orders(self):
        self.clear_workspace()
        frm = tk.Frame(self.workspace, bg=BG)
        frm.pack(fill="both", expand=True)

        tk.Label(frm, text="Текущие заказы", bg=BG, font=("Arial", 14, "bold")).pack(anchor="w", padx=15, pady=10)

        cols = ("id", "table", "guests", "status", "created_at")
        tree = make_treeview(frm, cols,
                             ("№", "Столик", "Гостей", "Статус", "Время"),
                             (60, 80, 70, 120, 160))

        for row in db_get_orders_for_list("cook"):
            tree.insert("", "end", values=(
                row["id"], row["table_number"], row["guests_count"],
                STATUS_RU[row["status"]], row["created_at"]
            ))

        def on_double(event):
            sel = tree.selection()
            if sel:
                order_id = tree.item(sel[0])["values"][0]
                self._open_order_card(order_id)

        tree.bind("<Double-1>", on_double)
        lbl(frm, "Двойной клик — открыть карточку и изменить статус",
            font=("Arial", 8), fg="gray").pack(anchor="w", padx=15)

    def _open_order_card(self, order_id):
        conn = get_conn()
        order = dict(conn.execute("""
            SELECT o.*,t.number AS table_number FROM orders o
            JOIN tables t ON o.table_id=t.id WHERE o.id=?""", (order_id,)).fetchone())
        conn.close()

        win = tk.Toplevel(self)
        win.title(f"Заказ #{order_id}")
        win.configure(bg=BG)
        win.grab_set()

        frm = tk.Frame(win, bg=BG, padx=20, pady=15)
        frm.pack()

        lbl(frm, f"Заказ № {order_id}", font=("Arial", 12, "bold")).pack(anchor="w")
        lbl(frm, f"Столик: {order['table_number']}").pack(anchor="w")
        lbl(frm, f"Гостей: {order['guests_count']}").pack(anchor="w")
        lbl(frm, f"Статус: {STATUS_RU[order['status']]}").pack(anchor="w", pady=(0, 8))

        lbl(frm, "Позиции:", font=("Arial", 10, "bold")).pack(anchor="w")
        for it in db_get_order_items(order_id):
            lbl(frm, f"  • {it['name']}  x{it['quantity']}").pack(anchor="w")

        lbl(frm, "Изменить статус:", font=("Arial", 10, "bold")).pack(anchor="w", pady=(12, 2))
        status_var = tk.StringVar(value=order["status"])
        ttk.Combobox(frm, textvariable=status_var,
                     values=["accepted", "preparing", "ready"],
                     state="readonly", width=18).pack(anchor="w")

        def save():
            conn = get_conn()
            conn.execute("UPDATE orders SET status=? WHERE id=?", (status_var.get(), order_id))
            conn.commit()
            conn.close()
            messagebox.showinfo("Готово", "Статус обновлён", parent=win)
            win.destroy()
            self.show_orders()

        btn(frm, "Сохранить", save).pack(anchor="w", pady=10)


def _save_xlsx(orders, path, only_paid):
    try:
        import openpyxl
        from openpyxl.styles import Font, Alignment, PatternFill
    except ImportError:
        messagebox.showerror("Ошибка", "Не установлен модуль openpyxl.\n"
                                       "Выполните: pip install openpyxl")
        return

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Отчёт"

    title = "Отчёт о выручке" if only_paid else "Отчёт по заказам"
    ws.merge_cells("A1:G1")
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=14)
    ws["A1"].alignment = Alignment(horizontal="center")

    headers = ["№ заказа", "Столик", "Официант", "Гостей", "Статус", "Сумма ₽", "Время"]
    header_fill = PatternFill("solid", fgColor="2C3E50")
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=2, column=col, value=h)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    grand_total = 0.0
    for i, o in enumerate(orders, 3):
        total = db_get_order_total(o["id"])
        grand_total += total
        row_data = [
            o["id"],
            o["table_number"],
            o["waiter_name"],
            o["guests_count"],
            STATUS_RU[o["status"]],
            round(total, 2),
            o["created_at"],
        ]
        for col, val in enumerate(row_data, 1):
            ws.cell(row=i, column=col, value=val)

    last = len(orders) + 3
    ws.cell(row=last, column=5, value="ИТОГО:").font = Font(bold=True)
    ws.cell(row=last, column=6, value=round(grand_total, 2)).font = Font(bold=True)

    for col_idx in range(1, ws.max_column + 1):
        from openpyxl.utils import get_column_letter
        column_letter = get_column_letter(col_idx)
        max_len = 10
        for row_idx in range(2, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[column_letter].width = min(max_len + 4, 40)

    wb.save(path)


def _save_pdf(orders, path, only_paid):
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib import colors
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        import os

        font_name = "Helvetica"
        try:
            win_font = r"C:\Windows\Fonts\times.ttf"
            if os.path.exists(win_font):
                pdfmetrics.registerFont(TTFont("TimesNewRoman", win_font))
                font_name = "TimesNewRoman"
        except Exception:
            pass

    except ImportError:
        messagebox.showerror("Ошибка", "Не установлен модуль reportlab.\n"
                                       "Выполните: pip install reportlab")
        return

    doc = SimpleDocTemplate(path, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    title = "Отчёт о выручке" if only_paid else "Отчёт по заказам"

    title_style = styles["Title"]
    title_style.fontName = font_name
    title_style.leading = 24

    story.append(Paragraph(title, title_style))
    story.append(Spacer(1, 12))

    table_data = [["№ заказа", "Столик", "Официант", "Гостей", "Статус", "Сумма ₽", "Время"]]
    grand_total = 0.0
    for o in orders:
        total = db_get_order_total(o["id"])
        grand_total += total
        table_data.append([
            str(o["id"]),
            str(o["table_number"]),
            o["waiter_name"],
            str(o["guests_count"]),
            STATUS_RU[o["status"]],
            f"{total:.2f}",
            o["created_at"],
        ])
    table_data.append(["", "", "", "", "ИТОГО:", f"{grand_total:.2f}", ""])

    t = Table(table_data, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2C3E50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, -1), font_name),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#ECF0F1")),
    ]))
    story.append(t)
    doc.build(story)


if __name__ == "__main__":
    init_db()
    seed_demo_data()
    LoginWindow().mainloop()