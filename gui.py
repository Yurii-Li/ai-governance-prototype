import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from dataclasses import asdict
import webbrowser
from controller import ApplicationController
from models import STATUSES
from repository import BASE

FIELDS = {
    "project_id": "Ідентифікатор",
    "system_name": "Назва системи",
    "intended_purpose": "Призначення",
    "application_domain": "Сфера застосування",
    "operator_role": "Роль суб’єкта",
    "risk_level": "Категорія ризику",
    "ml_task": "Тип ML-задачі",
    "training_data_used": "Навчальні дані",
    "lifecycle_stage": "Стадія життєвого циклу",
    "model_version": "Версія моделі",
    "article_50_applicable": "Стаття 50 застосовна",
}
OPTIONS = {
    "operator_role": ["provider", "deployer", "unknown"],
    "risk_level": ["high", "other", "prohibited", "unknown"],
    "training_data_used": ["true", "false", "unknown"],
    "article_50_applicable": ["true", "false", "unknown"],
    "lifecycle_stage": [
        "development",
        "testing",
        "pre_deployment",
        "operation",
        "unknown",
    ],
    "ml_task": [
        "binary_classification",
        "classification",
        "regression",
        "clustering",
        "other",
    ],
}
TRANSLATIONS = {
    "provider": "Постачальник",
    "deployer": "Суб’єкт експлуатації",
    "unknown": "Не визначено",
    "high": "Високий ризик",
    "other": "Інші системи",
    "prohibited": "Заборонена практика",
    "true": "Так",
    "false": "Ні",
    "development": "Розроблення",
    "testing": "Тестування",
    "pre_deployment": "Підготовка до впровадження",
    "operation": "Експлуатація",
    "binary_classification": "Бінарна класифікація",
    "classification": "Класифікація",
    "regression": "Регресія",
    "clustering": "Кластеризація",
    "credit_scoring": "Оцінювання кредитоспроможності",
}
COLORS = {
    "PASSED": "#e9f5eb",
    "MISSING": "#fce8e7",
    "INCOMPLETE": "#fff0d6",
    "INVALID": "#fce8e7",
    "MISMATCH": "#fce8e7",
    "NOT_APPLICABLE": "#f1f3f5",
    "UNKNOWN": "#fff0d6",
    "MANUAL_REVIEW": "#e7eefc",
}


class Application(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AI Governance | Перевірка документації ML-проєктів")
        self.geometry("1160x800")
        self.minsize(920, 650)
        self.controller = ApplicationController()
        self.vars = {}
        self.status = tk.StringVar(
            value="Виберіть каталог ML-проєкту або демонстраційний комплект."
        )
        self.current_report = None
        self.report_path = None
        self.configure(bg="#eef2f5")
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#eef2f5")
        style.configure(
            "TLabel",
            background="#eef2f5",
            font=("Segoe UI", 10),
            foreground="#213647",
        )
        style.configure("TButton", font=("Segoe UI", 10), padding=7)
        style.configure(
            "Treeview",
            font=("Segoe UI", 10),
            rowheight=29,
            background="white",
            fieldbackground="white",
        )
        style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 10, "bold"),
            padding=6,
            background="#dce6ed",
        )
        style.configure(
            "TNotebook.Tab", padding=(13, 9), font=("Segoe UI", 10)
        )
        style.configure(
            "Accent.TButton", background="#21678b", foreground="white"
        )
        style.map(
            "Accent.TButton",
            background=[("active", "#184d6b"), ("disabled", "#8197a5")],
        )
        head = tk.Frame(self, bg="#18394f", padx=24, pady=15)
        head.pack(fill="x")
        tk.Label(
            head,
            text="AI GOVERNANCE  /  ML DOCUMENTATION",
            font=("Segoe UI", 10, "bold"),
            fg="#b5d3e2",
            bg="#18394f",
        ).pack(anchor="w")
        tk.Label(
            head,
            text="Перевірка повноти технічної документації",
            font=("Segoe UI", 21, "bold"),
            fg="white",
            bg="#18394f",
        ).pack(anchor="w")
        tk.Label(
            head,
            text="AI Act · формальний контроль · локальне опрацювання",
            font=("Segoe UI", 10),
            fg="#d2e2ec",
            bg="#18394f",
        ).pack(anchor="w")
        toolbar = ttk.Frame(self, padding=(16, 10))
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Відкрити проєкт", command=self.choose).pack(
            side="left", padx=(0, 8)
        )
        self.demo_var = tk.StringVar(value="Повний комплект")
        demos = ttk.Combobox(
            toolbar,
            textvariable=self.demo_var,
            state="readonly",
            values=[
                "Повний комплект",
                "Пропуски в документах",
                "Помилки та версії",
                "Невизначений ризик",
                "Інша категорія ризику",
            ],
            width=26,
        )
        demos.pack(side="left", padx=4)
        ttk.Button(
            toolbar, text="Відкрити приклад", command=self.load_demo
        ).pack(side="left", padx=4)
        ttk.Button(
            toolbar,
            text="Запустити перевірку",
            command=self.run_check,
            style="Accent.TButton",
        ).pack(side="right")
        self.path_label = ttk.Label(
            self,
            text="Проєкт не завантажено",
            padding=(17, 0, 17, 8),
            wraplength=1100,
        )
        self.path_label.pack(fill="x")
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        self.tabs = {}
        for name in [
            "Профіль проєкту",
            "Контрольні правила",
            "Документація",
            "Результати перевірки",
            "Рекомендації",
            "Звіт",
        ]:
            f = ttk.Frame(self.nb, padding=12)
            self.nb.add(f, text=name)
            self.tabs[name] = f
        self.build_profile()
        self.rules_tree = self.tree(
            self.tabs["Контрольні правила"],
            [
                ("id", "Код", 65),
                ("title", "Правило", 320),
                ("legal", "Нормативна основа", 155),
                ("doc", "Документ", 250),
                ("cond", "Умова", 220),
            ],
        )
        self.docs_tree = self.tree(
            self.tabs["Документація"],
            [
                ("id", "Код", 65),
                ("doc", "Файл документа", 420),
                ("state", "Наявність / доступ", 230),
            ],
        )
        f = self.tabs["Результати перевірки"]
        self.summary = tk.StringVar(value="Перевірку ще не виконано")
        ttk.Label(
            f,
            textvariable=self.summary,
            font=("Segoe UI", 14, "bold"),
            wraplength=1020,
        ).pack(anchor="w", pady=(0, 8))
        bar = ttk.Frame(f)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Фільтр статусів:").pack(side="left")
        self.filter = tk.StringVar(value="Усі")
        cb = ttk.Combobox(
            bar,
            textvariable=self.filter,
            values=["Усі"] + list(STATUSES),
            state="readonly",
            width=22,
        )
        cb.pack(side="left", padx=8)
        cb.bind("<<ComboboxSelected>>", lambda e: self.populate_results())
        self.results_tree = self.tree(
            f,
            [
                ("id", "Код", 60),
                ("title", "Правило", 300),
                ("legal", "Стаття", 90),
                ("status", "Статус", 180),
                ("doc", "Документ", 270),
            ],
            height=8,
        )
        self.results_tree.bind("<<TreeviewSelect>>", self.show_detail)
        self.detail = self.textbox(f, 7)
        self.set_text(
            self.detail, "Виберіть результат, щоб переглянути пояснення."
        )
        self.rec = self.textbox(self.tabs["Рекомендації"], 20, True)
        self.report_text = self.textbox(self.tabs["Звіт"], 19, True)
        buttons = ttk.Frame(self.tabs["Звіт"])
        buttons.pack(fill="x", pady=8)
        ttk.Button(
            buttons, text="Відкрити HTML-звіт", command=self.open_report
        ).pack(side="left", padx=4)
        ttk.Button(
            buttons, text="Експорт JSON", command=lambda: self.export("json")
        ).pack(side="left", padx=4)
        ttk.Button(
            buttons, text="Експорт HTML", command=lambda: self.export("html")
        ).pack(side="left", padx=4)
        ttk.Label(
            self, textvariable=self.status, padding=(16, 5), wraplength=1080
        ).pack(fill="x")

    def tree(self, parent, cols, height=12):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        tree = ttk.Treeview(
            frame, columns=[x[0] for x in cols], show="headings", height=height
        )
        y = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        x = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=y.set, xscrollcommand=x.set)
        tree.grid(row=0, column=0, sticky="nsew")
        y.grid(row=0, column=1, sticky="ns")
        x.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        for key, title, w in cols:
            tree.heading(key, text=title)
            tree.column(key, width=w, minwidth=50, stretch=True)
        for key, color in COLORS.items():
            tree.tag_configure(key, background=color)
        return tree

    def textbox(self, parent, height, expand=False):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=expand, pady=(8, 0))
        t = tk.Text(
            frame,
            height=height,
            wrap="word",
            font=("Segoe UI", 10),
            bg="white",
            fg="#213647",
            padx=12,
            pady=10,
            relief="flat",
        )
        y = ttk.Scrollbar(frame, command=t.yview)
        t.configure(yscrollcommand=y.set)
        y.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        t.config(state="disabled")
        return t

    def set_text(self, widget, text):
        widget.config(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.config(state="disabled")

    def build_profile(self):
        f = self.tabs["Профіль проєкту"]
        ttk.Label(
            f, text="Характеристики системи", font=("Segoe UI", 15, "bold")
        ).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 12))
        f.columnconfigure(1, weight=1)
        f.columnconfigure(3, weight=1)
        for i, (key, label) in enumerate(FIELDS.items()):
            r = i // 2 + 1
            c = (i % 2) * 2
            ttk.Label(f, text=label).grid(
                row=r, column=c, sticky="w", padx=(0, 8), pady=9
            )
            var = tk.StringVar()
            self.vars[key] = var
            w = (
                ttk.Combobox(
                    f, textvariable=var, values=OPTIONS[key], state="readonly"
                )
                if key in OPTIONS
                else ttk.Entry(f, textvariable=var)
            )
            w.grid(row=r, column=c + 1, sticky="ew", padx=(0, 15), pady=9)
        ttk.Button(
            f, text="Зберегти зміни профілю", command=self.save_profile
        ).grid(row=8, column=0, columnspan=2, sticky="w", pady=16)
        ttk.Label(
            f,
            text="Категорію ризику задає користувач. Правила не здійснюють юридичної класифікації системи.\nprovider — постачальник; high — високий ризик; unknown — не визначено.\nУсі перевірки мають допоміжний характер.",
            wraplength=900,
        ).grid(row=9, column=0, columnspan=4, sticky="w", pady=8)

    def choose(self):
        path = filedialog.askdirectory(
            initialdir=BASE / "projects",
            title="Виберіть каталог з project.json",
        )
        if path:
            self.load(path)

    def load_demo(self):
        names = {
            "Повний комплект": "demo_complete",
            "Пропуски в документах": "demo_missing",
            "Помилки та версії": "demo_invalid",
            "Невизначений ризик": "demo_unknown",
            "Інша категорія ризику": "demo_other",
        }
        self.load(BASE / "projects" / names[self.demo_var.get()])

    def clear(self, tree):
        tree.delete(*tree.get_children())

    def load(self, path):
        try:
            p = self.controller.load_project(path)
        except Exception as e:
            messagebox.showerror("Помилка завантаження", str(e))
            return
        self.path_label.config(
            text=f"{p.system_name}  |  {p.project_id}  |  {path}"
        )
        self.fill_profile()
        self.refresh_catalogs()
        self.reset_report()
        self.nb.select(self.tabs["Профіль проєкту"])
        self.status.set("Проєкт завантажено. Можна запустити перевірку.")

    def fill_profile(self):
        for k, v in asdict(self.controller.profile).items():
            self.vars[k].set(
                "unknown"
                if v is None
                else str(v).lower() if type(v) is bool else v
            )

    def save_profile(self):
        if not self.controller.repo:
            return messagebox.showinfo(
                "Профіль", "Спочатку завантажте проєкт."
            )
        data = {k: v.get() for k, v in self.vars.items()}
        for k in ("training_data_used", "article_50_applicable"):
            data[k] = {"true": True, "false": False}.get(data[k])
        try:
            self.controller.save_profile(data)
            self.reset_report()
            self.refresh_catalogs()
            self.status.set("Профіль збережено. Виконайте нову перевірку.")
        except Exception as e:
            messagebox.showerror("Помилка", str(e))

    def refresh_catalogs(self):
        self.clear(self.rules_tree)
        self.clear(self.docs_tree)
        for r in self.controller.rules:
            legal = (
                "Ст. "
                + r.legal_basis["article"]
                + (
                    " / дод. " + r.legal_basis["annex"]
                    if r.legal_basis.get("annex")
                    else ""
                )
            )
            self.rules_tree.insert(
                "",
                "end",
                values=(
                    r.id,
                    r.title,
                    legal,
                    r.document or "Усі документи",
                    "; ".join(f"{k}={v}" for k, v in r.conditions.items()),
                ),
            )
            if r.document:
                try:
                    present = self.controller.repo.document_exists(r.document)
                    status = "Наявний" if present else "Відсутній"
                    tag = "PASSED" if present else "MISSING"
                except (ValueError, OSError):
                    status = "Помилка доступу"
                    tag = "INVALID"
                self.docs_tree.insert(
                    "", "end", values=(r.id, r.document, status), tags=(tag,)
                )

    def reset_report(self):
        self.current_report = None
        self.report_path = None
        self.clear(self.results_tree)
        self.summary.set("Перевірку ще не виконано")
        self.set_text(
            self.detail, "Виберіть результат, щоб переглянути пояснення."
        )
        self.set_text(self.rec, "Рекомендації з’являться після перевірки.")
        self.set_text(self.report_text, "Звіт ще не сформовано.")

    def run_check(self):
        if not self.controller.repo:
            return messagebox.showinfo(
                "Перевірка", "Спочатку завантажте проєкт."
            )
        try:
            report = self.controller.run_check()
        except Exception as e:
            messagebox.showerror("Помилка перевірки", str(e))
            return
        self.current_report = report
        self.report_path = (
            self.controller.repo.root
            / "reports"
            / (report["report_id"] + ".html")
        )
        self.fill_profile()
        self.refresh_catalogs()
        self.filter.set("Усі")
        self.populate_results()
        s = report["summary"]
        score = (
            "не обчислено"
            if s["completeness_pct"] is None
            else f"{s['completeness_pct']:.2f}%"
        )
        self.summary.set(
            f"Повнота: {score}   |   Пройдено: {s['passed']} / {s['automated']}   |   Усього: {s['total']}"
        )
        self.set_text(
            self.rec,
            "\n\n".join(
                f"{r['rule_id']} — {r['title']}\n{STATUSES[r['status']]}\n{r['details']}\n{r['recommendation']}"
                for r in report["results"]
                if r["recommendation"]
            )
            or "За застосовними формальними перевірками недоліків не виявлено.",
        )
        self.set_text(
            self.report_text,
            f"Звіт: {report['report_id']}\nДата: {report['created_at']}\nПроєкт: {report['project']['system_name']}\nРедакція правил: {report['ruleset']['version']}\nПовнота: {score}\n\n"
            + "\n".join(
                f"{STATUSES[k]} ({k}): {v}" for k, v in s["counts"].items()
            )
            + "\n\n"
            + "\n".join(report["warnings"])
            + "\n\nФайли збережено у каталозі reports.",
        )
        self.nb.select(self.tabs["Результати перевірки"])
        self.status.set(
            "Перевірку завершено. Звіти JSON та HTML збережено автоматично."
        )

    def populate_results(self):
        self.clear(self.results_tree)
        if not self.current_report:
            return
        for r in self.current_report["results"]:
            if self.filter.get() not in ("Усі", r["status"]):
                continue
            self.results_tree.insert(
                "",
                "end",
                iid=r["rule_id"],
                values=(
                    r["rule_id"],
                    r["title"],
                    r["legal_basis"]["article"],
                    STATUSES[r["status"]],
                    r["document"] or "Усі документи",
                ),
                tags=(r["status"],),
            )

    def show_detail(self, event=None):
        sel = self.results_tree.selection()
        if not sel or not self.current_report:
            return
        r = next(
            x for x in self.current_report["results"] if x["rule_id"] == sel[0]
        )
        self.set_text(
            self.detail,
            f"{r['rule_id']} · {r['status']} — {r['title']}\nНормативна основа: ст. {r['legal_basis']['article']}\n{r['details']}\n{r['recommendation']}",
        )

    def open_report(self):
        if not self.report_path:
            return messagebox.showinfo("Звіт", "Спочатку виконайте перевірку.")
        webbrowser.open(self.report_path.as_uri())

    def export(self, fmt):
        if not self.current_report:
            return messagebox.showinfo("Звіт", "Спочатку виконайте перевірку.")
        p = filedialog.asksaveasfilename(
            defaultextension="." + fmt,
            initialfile=self.current_report["report_id"] + "." + fmt,
            filetypes=[(fmt.upper(), "*." + fmt)],
        )
        if p:
            try:
                getattr(self.controller.generator, "export_" + fmt)(
                    self.current_report, p
                )
                self.status.set("Звіт збережено: " + p)
            except Exception as e:
                messagebox.showerror("Помилка експорту", str(e))
