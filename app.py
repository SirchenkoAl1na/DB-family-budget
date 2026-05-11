import mysql.connector
from mysql.connector import Error
import ttkbootstrap as tb
from ttkbootstrap.constants import *
from tkinter import messagebox
from dotenv import load_dotenv
from dict import *


load_dotenv()

def format_money(x: float) -> str:
    return f"{x:,.2f}".replace(",", " ").replace(".", ",")

class DB:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.conn = None

    def connect(self):
        if self.conn and self.conn.is_connected():
            return
        self.conn = mysql.connector.connect(**self.cfg)
        self.conn.autocommit = False

    def q(self, sql: str, params=None, fetch=True):
        self.connect()
        with self.conn.cursor(dictionary=True) as cur:
            cur.execute(sql, params or ())
            if fetch:
                return cur.fetchall()
            else:
                return cur.lastrowid

    def commit(self):
        if self.conn and self.conn.is_connected():
            self.conn.commit()

    def rollback(self):
        if self.conn and self.conn.is_connected():
            self.conn.rollback()


class App(tb.Window):
    def __init__(self):
        super().__init__(themename="darkly")
        self.title("Сімейний бюджет • MySQL")
        self.geometry("1280x900")
        self.minsize(1280, 900)

        self.db = DB(DB_CONFIG)
        self.household_id = DEFAULT_HOUSEHOLD_ID
        self.user_id = DEFAULT_USER_ID

        self.accounts = []
        self.categories_income = []
        self.categories_expense = []

        self._build_ui()
        self.refresh_all()
        self.bind("<Return>", lambda e: self._on_enter_pressed())

    def _on_enter_pressed(self):
        current_tab = self.nb.index(self.nb.select())
        
        if current_tab == 0:
            self.add_transaction()
        elif current_tab == 1:
            self.add_account()
        elif current_tab == 2:
            self.add_category()

    def treeview_sort_column(self, tv, col, reverse):
        l = [(tv.set(k, col), k) for k in tv.get_children('')]
        
        try:
            l.sort(key=lambda t: float(t[0].replace(' ', '').replace(',', '.')), reverse=reverse)
        except ValueError:
            l.sort(reverse=reverse)

        for index, (val, k) in enumerate(l):
            tv.move(k, '', index)

        tv._sort_state = (col, reverse)

        tv.heading(col, command=lambda: self.treeview_sort_column(tv, col, not reverse))

    def _build_ui(self):
        top = tb.Frame(self, padding=12)
        top.pack(side=TOP, fill=X)

        tb.Label(top, text="Сімейний бюджет", font=("Segoe UI", 18, "bold")).pack(side=LEFT)

        self.theme_var = tb.StringVar(value="darkly")
        theme_box = tb.Combobox(
            top,
            values=["darkly", "journal"],
            textvariable=self.theme_var,
            width=14,
            state="readonly",
        )
        theme_box.pack(side=RIGHT)
        theme_box.bind("<<ComboboxSelected>>", lambda e: self.style.theme_use(self.theme_var.get()))
        tb.Label(top, text="Тема:", foreground="#aaa").pack(side=RIGHT, padx=(0, 8))

        self.nb = tb.Notebook(self, padding=10)
        self.nb.pack(fill=BOTH, expand=True)

        self.tab_tx = tb.Frame(self.nb)
        self.tab_acc = tb.Frame(self.nb)
        self.tab_cat = tb.Frame(self.nb)

        self.nb.add(self.tab_tx, text="Транзакції")
        self.nb.add(self.tab_acc, text="Рахунки")
        self.nb.add(self.tab_cat, text="Категорії")

        self._build_transactions_tab()
        self._build_accounts_tab()
        self._build_categories_tab()

    def _build_transactions_tab(self):
        frm = tb.Frame(self.tab_tx, padding=10)
        frm.pack(fill=BOTH, expand=True)

        bal_box = tb.Labelframe(frm, text="Поточний стан", padding=10)
        bal_box.pack(fill=X)

        self.lbl_balance = tb.Label(bal_box, text="Поточний баланс сім’ї: —", font=("Segoe UI", 14, "bold"))
        self.lbl_balance.pack(side=LEFT)

        tb.Button(bal_box, text="Оновити", bootstyle=INFO, command=self.refresh_all).pack(side=RIGHT)

        controls = tb.Labelframe(frm, text="Додати операцію", padding=15)
        controls.pack(fill=X, pady=(10, 0))

        tb.Label(controls, text="Тип:").grid(row=0, column=0, sticky=W, pady=5, padx=(0, 10))
        type_frame = tb.Frame(controls)
        type_frame.grid(row=0, column=1, columnspan=5, sticky=W, pady=5)
        
        self.tx_type_ua = tb.StringVar(value="Витрати")
        tb.Radiobutton(type_frame, text="Витрати", variable=self.tx_type_ua, value="Витрати", command=self._on_type_changed).pack(side=LEFT, padx=(0, 15))
        tb.Radiobutton(type_frame, text="Надходження", variable=self.tx_type_ua, value="Надходження", command=self._on_type_changed).pack(side=LEFT, padx=(0, 15))
        tb.Radiobutton(type_frame, text="Переказ", variable=self.tx_type_ua, value="Переказ", command=self._on_type_changed).pack(side=LEFT)

        tb.Label(controls, text="Дата:").grid(row=1, column=0, sticky=W, pady=5, padx=(0, 10))
        self.tx_date_picker = tb.DateEntry(controls, bootstyle="primary", width=12, dateformat="%Y-%m-%d")
        self.tx_date_picker.grid(row=1, column=1, sticky=W, pady=5)

        tb.Label(controls, text="Сума:").grid(row=1, column=2, sticky=W, pady=5, padx=(20, 10))
        self.tx_amount = tb.StringVar(value="0.00")
        tb.Entry(controls, textvariable=self.tx_amount, width=15).grid(row=1, column=3, sticky=W, pady=5)

        tb.Label(controls, text="Примітка:").grid(row=1, column=4, sticky=W, pady=5, padx=(20, 10))
        self.tx_note = tb.StringVar(value="")
        tb.Entry(controls, textvariable=self.tx_note, width=45).grid(row=1, column=5, sticky=W, pady=5)

        self.dynamic_frame = tb.Frame(controls)
        self.dynamic_frame.grid(row=2, column=0, columnspan=6, sticky=W, pady=(10, 0))

        self.frame_inc_exp = tb.Frame(self.dynamic_frame)
        self.acc_var = tb.StringVar()
        tb.Label(self.frame_inc_exp, text="Рахунок:").pack(side=LEFT, padx=(0, 10))
        self.acc_box = tb.Combobox(self.frame_inc_exp, textvariable=self.acc_var,  state="readonly", width=25)
        self.acc_box.pack(side=LEFT, padx=(0, 20))

        self.cat_var = tb.StringVar()
        tb.Label(self.frame_inc_exp, text="Категорія:").pack(side=LEFT, padx=(0, 10))
        self.cat_box = tb.Combobox(self.frame_inc_exp, textvariable=self.cat_var, state="readonly", width=35)
        self.cat_box.pack(side=LEFT)

        self.frame_transfer = tb.Frame(self.dynamic_frame)
        self.from_acc_var = tb.StringVar()
        tb.Label(self.frame_transfer, text="З рахунку:").pack(side=LEFT, padx=(0, 10))
        self.from_acc_box = tb.Combobox(self.frame_transfer, textvariable=self.from_acc_var, state="readonly", width=25)
        self.from_acc_box.pack(side=LEFT, padx=(0, 20))

        self.to_acc_var = tb.StringVar()
        tb.Label(self.frame_transfer, text="На рахунок:").pack(side=LEFT, padx=(0, 10))
        self.to_acc_box = tb.Combobox(self.frame_transfer, textvariable=self.to_acc_var, state="readonly", width=25)
        self.to_acc_box.pack(side=LEFT)

        btn_frame = tb.Frame(controls)
        btn_frame.grid(row=3, column=0, columnspan=6, sticky=E, pady=(10, 0))
        self.btn_add = tb.Button(btn_frame, text="Додати операцію", bootstyle=SUCCESS, width=20, command=self.add_transaction)
        self.btn_add.pack(side=RIGHT)

        table_box = tb.Labelframe(frm, text="Список транзакцій", padding=10)
        table_box.pack(fill=BOTH, expand=True, pady=(10, 0))

        cols = ("id", "date", "type", "amount", "note", "details")
        self.tx_table = tb.Treeview(table_box, columns=cols, show="headings", height=16)
        self.tx_table.pack(side=LEFT, fill=BOTH, expand=True)

        self.tx_table.bind("<Delete>", lambda e: self.delete_selected_tx())

        headings = {
            "id": "ID", "date": "Дата", "type": "Тип", 
            "amount": "Сума", "note": "Примітка", "details": "Деталі"
        }
        widths = {"id": 70, "date": 110, "type": 140, "amount": 130, "note": 320, "details": 360}

        for c in cols:
            self.tx_table.heading(c, text=headings[c], command=lambda _c=c: self.treeview_sort_column(self.tx_table, _c, False))
            self.tx_table.column(c, width=widths[c], anchor=W)

        self.tx_table._sort_state = ("id", True)

        scroll = tb.Scrollbar(table_box, orient=VERTICAL, command=self.tx_table.yview, bootstyle="round")
        self.tx_table.configure(yscrollcommand=scroll.set)
        scroll.pack(side=RIGHT, fill=Y)

        bottom = tb.Frame(frm)
        bottom.pack(fill=X, pady=10)
        tb.Button(bottom, text="Оновити список", bootstyle=INFO, command=self.refresh_transactions).pack(side=LEFT)
        tb.Button(bottom, text="Видалити вибране", bootstyle=DANGER, command=self.delete_selected_tx).pack(side=LEFT, padx=8)

        self._on_type_changed()

    def _on_type_changed(self):
        t_ua = self.tx_type_ua.get()
        is_transfer = (t_ua == "Переказ")

        self.frame_inc_exp.pack_forget()
        self.frame_transfer.pack_forget()

        if is_transfer:
            self.frame_transfer.pack(fill=X, anchor=W)
        else:
            self.frame_inc_exp.pack(fill=X, anchor=W)
            
            if t_ua == "Витрати":
                self._set_categories_combobox(self.categories_expense)
            else:
                self._set_categories_combobox(self.categories_income)

    def _build_accounts_tab(self):
        frm = tb.Frame(self.tab_acc, padding=10)
        frm.pack(fill=BOTH, expand=True)

        top = tb.Labelframe(frm, text="Рахунки та баланс", padding=10)
        top.pack(fill=BOTH, expand=True)

        cols = ("id", "title", "type", "opening_balance", "balance")
        self.acc_table = tb.Treeview(top, columns=cols, show="headings", height=12)
        self.acc_table.pack(side=LEFT, fill=BOTH, expand=True)
        self.acc_table.bind("<Delete>", lambda e: self.delete_selected_account())


        for c, txt, w in [
            ("id", "ID", 70), ("title", "Назва", 260), ("type", "Тип", 170),
            ("opening_balance", "Початковий баланс", 190), ("balance", "Поточний баланс", 190)
        ]:
            self.acc_table.heading(c, text=txt, command=lambda _c=c: self.treeview_sort_column(self.acc_table, _c, False))
            self.acc_table.column(c, width=w, anchor=W)

        self.acc_table._sort_state = ("id", False)

        scroll = tb.Scrollbar(top, orient=VERTICAL, command=self.acc_table.yview, bootstyle="round")
        self.acc_table.configure(yscrollcommand=scroll.set)
        scroll.pack(side=RIGHT, fill=Y)

        btn_frm = tb.Frame(frm)
        btn_frm.pack(fill=X, pady=10)
        tb.Button(btn_frm, text="Оновити список", bootstyle=INFO, command=self.refresh_accounts).pack(side=LEFT)
        tb.Button(btn_frm, text="Видалити обране", bootstyle=DANGER, command=self.delete_selected_account).pack(side=LEFT, padx=8)

        add_box = tb.Labelframe(frm, text="Додати рахунок", padding=10)
        add_box.pack(fill=X)

        tb.Label(add_box, text="Назва:").pack(side=LEFT, padx=5)
        self.new_acc_title = tb.StringVar()
        tb.Entry(add_box, textvariable=self.new_acc_title, width=30).pack(side=LEFT, padx=5)
        
        tb.Label(add_box, text="Тип:").pack(side=LEFT, padx=(15, 5))
        self.new_acc_type = tb.StringVar(value="Готівка")
        tb.Combobox(add_box, textvariable=self.new_acc_type, values=["Готівка", "Картка", "Депозит"], state="readonly", width=15).pack(side=LEFT, padx=5)
        
        tb.Label(add_box, text="Баланс:").pack(side=LEFT, padx=(15, 5))
        self.new_acc_bal = tb.StringVar(value="0.00")
        tb.Entry(add_box, textvariable=self.new_acc_bal, width=15).pack(side=LEFT, padx=5)
        
        tb.Button(add_box, text="Додати", bootstyle=SUCCESS, width=15, command=self.add_account).pack(side=RIGHT, padx=5)

    def _build_categories_tab(self):
        frm = tb.Frame(self.tab_cat, padding=10)
        frm.pack(fill=BOTH, expand=True)

        top = tb.Labelframe(frm, text="Категорії", padding=10)
        top.pack(fill=BOTH, expand=True)

        cols = ("id", "type_ua", "title", "parent")
        self.cat_table = tb.Treeview(top, columns=cols, show="headings", height=12)
        self.cat_table.pack(side=LEFT, fill=BOTH, expand=True)
        self.cat_table.bind("<Delete>", lambda e: self.delete_selected_category())



        for c, txt, w in [("id", "ID", 70), ("type_ua", "Тип", 150), ("title", "Назва", 320), ("parent", "Батьківська", 300)]:
            self.cat_table.heading(c, text=txt, command=lambda _c=c: self.treeview_sort_column(self.cat_table, _c, False))
            self.cat_table.column(c, width=w, anchor=W)

        self.cat_table._sort_state = ("id", False)
        
        scroll = tb.Scrollbar(top, orient=VERTICAL, command=self.cat_table.yview, bootstyle="round")
        self.cat_table.configure(yscrollcommand=scroll.set)
        scroll.pack(side=RIGHT, fill=Y)

        btn_frm = tb.Frame(frm)
        btn_frm.pack(fill=X, pady=10)
        tb.Button(btn_frm, text="Оновити список", bootstyle=INFO, command=self.refresh_categories).pack(side=LEFT)
        tb.Button(btn_frm, text="Видалити вибране", bootstyle=DANGER, command=self.delete_selected_category).pack(side=LEFT, padx=8)

        add_box = tb.Labelframe(frm, text="Додати категорію", padding=10)
        add_box.pack(fill=X)

        tb.Label(add_box, text="Назва:").pack(side=LEFT, padx=5)
        self.new_cat_title = tb.StringVar()
        tb.Entry(add_box, textvariable=self.new_cat_title, width=40).pack(side=LEFT, padx=5)
        
        tb.Label(add_box, text="Тип:").pack(side=LEFT, padx=(20, 5))
        self.new_cat_type = tb.StringVar(value="expense")
        self.cat_type_combo = tb.Combobox(add_box, textvariable=self.new_cat_type, values=["Витрати", "Надходження"], state="readonly", width=15)
        self.new_cat_type.set("Витрати")
        self.cat_type_combo.pack(side=LEFT, padx=5)
        
        tb.Button(add_box, text="Додати", bootstyle=SUCCESS, width=15, command=self.add_category).pack(side=RIGHT, padx=5)

    def refresh_all(self):
        self._load_accounts()
        self._load_categories()
        self.refresh_transactions()
        self.refresh_accounts()
        self.refresh_categories()
        self.refresh_household_balance()

    def _load_accounts(self):
        rows = self.db.q(
            "SELECT id, title, account_type FROM accounts WHERE household_id=%s AND is_active=1 ORDER BY title",
            (self.household_id,)
        )
        self.accounts = rows
        
        self.acc_name_to_id = {r['title']: r['id'] for r in rows}
        labels = list(self.acc_name_to_id.keys()) 

        self.acc_box.configure(values=labels)
        self.from_acc_box.configure(values=labels)
        self.to_acc_box.configure(values=labels)

        if labels:
            self.acc_var.set(labels[0])
            self.from_acc_var.set(labels[0])
            self.to_acc_var.set(labels[0])

    def _load_categories(self):
        rows = self.db.q(
            "SELECT id, title, type FROM categories WHERE household_id=%s AND is_active=1 ORDER BY type, title",
            (self.household_id,)
        )
        self.categories_income = [r for r in rows if r["type"] == "income"]
        self.categories_expense = [r for r in rows if r["type"] == "expense"]

        self._on_type_changed()

    def _set_categories_combobox(self, cats):
        self.cat_name_to_id = {r['title']: r['id'] for r in cats}
        labels = list(self.cat_name_to_id.keys())
        
        self.cat_box.configure(values=labels)
        if labels:
            self.cat_var.set(labels[0])
        else:
            self.cat_var.set("")

    def refresh_transactions(self):
        for i in self.tx_table.get_children():
            self.tx_table.delete(i)

        sql = """
        SELECT
          t.id, t.txn_date, t.txn_type, t.amount, t.note,
          ie.account_id,
          tr.from_account_id, tr.to_account_id
        FROM transactions t
        LEFT JOIN transaction_income_expense ie ON ie.transaction_id = t.id
        LEFT JOIN transaction_transfer tr ON tr.transaction_id = t.id
        WHERE t.household_id=%s
        ORDER BY t.txn_date DESC, t.id DESC
        LIMIT 300
        """
        rows = self.db.q(sql, (self.household_id,))

        acc_map = {a["id"]: a["title"] for a in self.db.q("SELECT id, title FROM accounts WHERE household_id=%s", (self.household_id,))}
        cat_map = {c["id"]: (c["type"], c["title"]) for c in self.db.q("SELECT id, type, title FROM categories WHERE household_id=%s", (self.household_id,))}

        for r in rows:
            тип_ua = TYPE_UA.get(r["txn_type"], r["txn_type"])
            details = ""

            if r["txn_type"] in ("income", "expense") and r["account_id"]:
                details = f"Рахунок: {acc_map.get(r['account_id'], r['account_id'])}"

                s = self.db.q(
                    "SELECT category_id, split_amount FROM transaction_splits WHERE transaction_id=%s ORDER BY id LIMIT 1",
                    (r["id"],)
                )
                if s:
                    ctype, ctitle = cat_map.get(s[0]["category_id"], ("?", str(s[0]["category_id"])))
                    ctype_ua = CAT_TYPE_UA.get(ctype, ctype)
                    details += f" • Категорія: {ctype_ua}:{ctitle} = {format_money(float(s[0]['split_amount']))}"

            elif r["txn_type"] == "transfer":
                details = f"{acc_map.get(r['from_account_id'], r['from_account_id'])} → {acc_map.get(r['to_account_id'], r['to_account_id'])}"

            self.tx_table.insert(
                "", "end",
                values=(r["id"], str(r["txn_date"]), тип_ua, format_money(float(r["amount"])), r["note"] or "", details)
            )

        self.refresh_household_balance()
        
        if hasattr(self.tx_table, '_sort_state'):
            col, reverse = self.tx_table._sort_state
            self.treeview_sort_column(self.tx_table, col, reverse)

    def refresh_accounts(self):
        for i in self.acc_table.get_children():
            self.acc_table.delete(i)

        rows = self._get_account_balances()

        for r in rows:
            self.acc_table.insert(
                "", "end",
                values=(
                    r["id"],
                    r["title"],
                    r["account_type"],
                    format_money(float(r["opening_balance"])),
                    format_money(float(r["balance"])),
                )
            )

        self.refresh_household_balance()
        
        if hasattr(self.acc_table, '_sort_state'):
            col, reverse = self.acc_table._sort_state
            self.treeview_sort_column(self.acc_table, col, reverse)

    def refresh_categories(self):
        for i in self.cat_table.get_children():
            self.cat_table.delete(i)

        rows = self.db.q(
            """
            SELECT c.id, c.type, c.title, p.title AS parent_title
            FROM categories c
            LEFT JOIN categories p ON p.id = c.parent_id
            WHERE c.household_id=%s
            ORDER BY c.type, c.parent_id IS NULL DESC, c.title
            """,
            (self.household_id,)
        )
        for r in rows:
            self.cat_table.insert(
                "", "end",
                values=(r["id"], CAT_TYPE_UA.get(r["type"], r["type"]), r["title"], r["parent_title"] or "")
            )
            
        if hasattr(self.cat_table, '_sort_state'):
            col, reverse = self.cat_table._sort_state
            self.treeview_sort_column(self.cat_table, col, reverse)

    def refresh_household_balance(self):
        rows = self._get_account_balances()
        total = sum(float(r["balance"]) for r in rows) if rows else 0.0
        self.lbl_balance.configure(text=f"Поточний баланс сім’ї: {format_money(total)} грн")

    def _get_account_balances(self):
        sql = """
        SELECT
          a.id,
          a.title,
          a.account_type,
          a.opening_balance,
          (a.opening_balance
            + COALESCE(ie.delta, 0)
            + COALESCE(tr.delta, 0)
          ) AS balance
        FROM accounts a
        LEFT JOIN (
          SELECT
            ie.account_id,
            SUM(CASE
              WHEN t.txn_type = 'income' THEN t.amount
              WHEN t.txn_type = 'expense' THEN -t.amount
              ELSE 0
            END) AS delta
          FROM transactions t
          JOIN transaction_income_expense ie ON ie.transaction_id = t.id
          WHERE t.household_id = %s
          GROUP BY ie.account_id
        ) ie ON ie.account_id = a.id
        LEFT JOIN (
          SELECT account_id, SUM(delta) AS delta
          FROM (
            SELECT tr.from_account_id AS account_id, -SUM(t.amount) AS delta
            FROM transactions t
            JOIN transaction_transfer tr ON tr.transaction_id = t.id
            WHERE t.household_id = %s
            GROUP BY tr.from_account_id
            UNION ALL
            SELECT tr.to_account_id AS account_id, SUM(t.amount) AS delta
            FROM transactions t
            JOIN transaction_transfer tr ON tr.transaction_id = t.id
            WHERE t.household_id = %s
            GROUP BY tr.to_account_id
          ) x
          GROUP BY account_id
        ) tr ON tr.account_id = a.id
        WHERE a.household_id = %s
        ORDER BY a.title;
        """
        return self.db.q(sql, (self.household_id, self.household_id, self.household_id, self.household_id))

    def add_transaction(self):
        try:
            t_ua = self.tx_type_ua.get()
            txn_type = TYPE_EN[t_ua]

            txn_date = self.tx_date_picker.entry.get().strip()
            amount = float(self.tx_amount.get().strip().replace(",", "."))
            note = self.tx_note.get().strip() or None

            if amount <= 0:
                raise ValueError("Сума має бути більшою за 0.")

            if txn_type in ("income", "expense"):
                if not self.acc_var.get():
                    raise ValueError("Оберіть рахунок.")
                if not self.cat_var.get():
                    raise ValueError("Оберіть категорію.")
                
                acc_name = self.acc_var.get()
                cat_name = self.cat_var.get()
                acc_id = self.acc_name_to_id[acc_name]
                cat_id = self.cat_name_to_id[cat_name]

            elif txn_type == "transfer":
                if not self.from_acc_var.get() or not self.to_acc_var.get():
                    raise ValueError("Оберіть рахунки для переказу.")

                from_id = self.acc_name_to_id[self.from_acc_var.get()]
                to_id = self.acc_name_to_id[self.to_acc_var.get()]
                if from_id == to_id:
                    raise ValueError("Для переказу рахунки мають бути різні.")

            tx_id = self.db.q(
                """
                INSERT INTO transactions (household_id, created_by, txn_type, txn_date, amount, note)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (self.household_id, self.user_id, txn_type, txn_date, amount, note),
                fetch=False
            )

            if txn_type in ("income", "expense"):
                self.db.q(
                    "INSERT INTO transaction_income_expense (transaction_id, account_id) VALUES (%s, %s)",
                    (tx_id, acc_id), fetch=False
                )
                self.db.q(
                    "INSERT INTO transaction_splits (transaction_id, category_id, split_amount) VALUES (%s, %s, %s)",
                    (tx_id, cat_id, amount), fetch=False
                )

            elif txn_type == "transfer":
                self.db.q(
                    "INSERT INTO transaction_transfer (transaction_id, from_account_id, to_account_id) VALUES (%s, %s, %s)",
                    (tx_id, from_id, to_id), fetch=False
                )

            self.db.commit()
            messagebox.showinfo("Готово", "Операцію додано.")
            self.refresh_all()

        except ValueError as e:
            messagebox.showwarning("Перевірте дані", str(e))
        except Error as e:
            self.db.rollback()
            messagebox.showerror("Помилка MySQL", f"Зміни скасовано. Деталі:\n{e}")
        except Exception as e:
            self.db.rollback()
            messagebox.showerror("Помилка", str(e))

    def delete_selected_tx(self):
        sel = self.tx_table.selection()
        if not sel:
            messagebox.showwarning("Нічого не вибрано", "Виберіть транзакцію в таблиці.")
            return

        tx_id = self.tx_table.item(sel[0], "values")[0]
        if not messagebox.askyesno("Підтвердження", f"Видалити транзакцію #{tx_id}?"):
            return

        try:
            self.db.q("DELETE FROM transactions WHERE id=%s AND household_id=%s", (tx_id, self.household_id), fetch=False)
            self.db.commit() 
            self.refresh_all()
        except Error as e:
            self.db.rollback()
            messagebox.showerror("Помилка MySQL", str(e))

    def add_account(self):
        title = self.new_acc_title.get().strip()
        atype_ua = self.new_acc_type.get()
        
        acc_type_map = {
            "Готівка": "cash",
            "Картка": "card",
            "Депозит": "savings",
            "cash": "cash", "card": "card", "savings": "savings"
        }
        
        atype_db = acc_type_map.get(atype_ua, "cash") 

        try:        
            bal = float(self.new_acc_bal.get().strip().replace(",", "."))
            if not title:
                raise ValueError("Введіть назву рахунку.")
            
            self.db.q(
                "INSERT INTO accounts (household_id, title, account_type, opening_balance) VALUES (%s, %s, %s, %s)",
                (self.household_id, title, atype_db, bal), fetch=False
            )
            self.db.commit()
            self.new_acc_title.set("")
            self.new_acc_bal.set("0.00")
            self.refresh_all()
            messagebox.showinfo("Успіх", "Рахунок додано!")
        except ValueError as e:
            messagebox.showwarning("Помилка", str(e))
        except Exception as e:
            self.db.rollback()
            messagebox.showerror("Помилка БД", str(e))

    def delete_selected_account(self):
        sel = self.acc_table.selection()
        if not sel:
            return messagebox.showwarning("Нічого не вибрано", "Виберіть рахунок в таблиці.")
        
        acc_id = self.acc_table.item(sel[0], "values")[0]
        acc_name = self.acc_table.item(sel[0], "values")[1]
        
        if messagebox.askyesno("Підтвердження", f"Точно видалити рахунок '{acc_name}'?"):
            try:
                self.db.q("DELETE FROM accounts WHERE id=%s AND household_id=%s", (acc_id, self.household_id), fetch=False)
                self.db.commit()
                self.refresh_all()
            except Error as e:
                self.db.rollback()
                if e.errno == 1451: 
                    messagebox.showerror("Відмовлено", "Неможливо видалити рахунок, оскільки за ним існують транзакції.")
                else:
                    messagebox.showerror("Помилка MySQL", str(e))

    def add_category(self):
        title = self.new_cat_title.get().strip()
        ctype = "expense" if self.new_cat_type.get() == "Витрати" else "income"
        
        try:
            if not title:
                raise ValueError("Введіть назву категорії.")
            
            self.db.q(
                "INSERT INTO categories (household_id, type, title) VALUES (%s, %s, %s)",
                (self.household_id, ctype, title), fetch=False
            )
            self.db.commit()
            self.new_cat_title.set("")
            self.refresh_all()
            messagebox.showinfo("Успіх", "Категорію додано!")
        except ValueError as e:
            messagebox.showwarning("Помилка", str(e))
        except Exception as e:
            self.db.rollback()
            messagebox.showerror("Помилка БД", str(e))

    def delete_selected_category(self):
        sel = self.cat_table.selection()
        if not sel:
            return messagebox.showwarning("Нічого не вибрано", "Виберіть категорію в таблиці.")
        
        cat_id = self.cat_table.item(sel[0], "values")[0]
        cat_name = self.cat_table.item(sel[0], "values")[2]
        
        if messagebox.askyesno("Підтвердження", f"Точно видалити категорію '{cat_name}'?"):
            try:
                self.db.q("DELETE FROM categories WHERE id=%s AND household_id=%s", (cat_id, self.household_id), fetch=False)
                self.db.commit()
                self.refresh_all()
            except Error as e:
                self.db.rollback()
                if e.errno == 1451:
                    messagebox.showerror("Відмовлено", "Неможливо видалити категорію, оскільки існують пов'язані транзакції.")
                else:
                    messagebox.showerror("Помилка MySQL", str(e))




if __name__ == "__main__":
    try:
        App().mainloop()
    except Error as e:
        messagebox.showerror("Помилка MySQL", str(e))