"""Desktop application for recording and reviewing fasting glucose readings."""

import csv
import sqlite3
import tkinter as tk
from datetime import date, datetime
from pathlib import Path
import sys
import os
from tkinter import filedialog, messagebox, ttk

APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "DiabetesPatientMonitor"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_FILE = DATA_DIR / "diabetes_patients.db"

# Screening bands used by this educational prototype (fasting glucose, mg/dL).
NORMAL_UPPER = 99
PREDIABETES_UPPER = 125
ELEVATED_READING_ALERT = 126
TREND_TOLERANCE = 5.0


class DiabetesApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Dr Kiran's Diabetes Care Patient Monitoring System | Version 9")
        self.root.geometry("1320x860")
        self.root.minsize(1080, 700)

        self.connection = sqlite3.connect(DB_FILE)
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.create_tables()

        self.configure_style()
        self.build_interface()
        self.refresh_all()

        self.root.protocol("WM_DELETE_WINDOW", self.close_app)

    # ---------- DATABASE ----------
    def create_tables(self):
        cursor = self.connection.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS patients (
                patient_id TEXT PRIMARY KEY,
                full_name TEXT NOT NULL,
                age INTEGER NOT NULL CHECK(age BETWEEN 1 AND 120),
                created_at TEXT NOT NULL,
                phone TEXT DEFAULT '',
                location TEXT DEFAULT '',
                next_review_date TEXT DEFAULT '',
                weight REAL,
                bp TEXT DEFAULT '',
                fbs REAL,
                plbs REAL,
                hba1c REAL,
                height REAL,
                heart_rate INTEGER,
                bmi REAL,
                waist_circumference REAL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS readings (
                reading_id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id TEXT NOT NULL,
                reading_date TEXT NOT NULL,
                glucose REAL NOT NULL CHECK(glucose > 0 AND glucose <= 1000),
                FOREIGN KEY(patient_id) REFERENCES patients(patient_id)
                    ON DELETE CASCADE
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS custom_field_definitions (
                field_id INTEGER PRIMARY KEY AUTOINCREMENT,
                field_name TEXT NOT NULL UNIQUE,
                unit TEXT NOT NULL DEFAULT ''
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS patient_custom_values (
                patient_id TEXT NOT NULL,
                field_id INTEGER NOT NULL,
                field_value TEXT DEFAULT '',
                PRIMARY KEY (patient_id, field_id),
                FOREIGN KEY(patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
                FOREIGN KEY(field_id) REFERENCES custom_field_definitions(field_id) ON DELETE CASCADE
            )
        """)
        existing_columns = {
            row[1] for row in cursor.execute("PRAGMA table_info(patients)")
        }
        new_columns = {
            "phone": "TEXT DEFAULT ''",
            "location": "TEXT DEFAULT ''",
            "next_review_date": "TEXT DEFAULT ''",
            "photo_path": "TEXT DEFAULT ''",
            "weight": "REAL",
            "bp": "TEXT DEFAULT ''",
            "fbs": "REAL",
            "plbs": "REAL",
            "hba1c": "REAL",
            "height": "REAL",
            "heart_rate": "INTEGER",
            "bmi": "REAL",
            "waist_circumference": "REAL",
        }
        for column, definition in new_columns.items():
            if column not in existing_columns:
                cursor.execute(f"ALTER TABLE patients ADD COLUMN {column} {definition}")
        self.connection.commit()

    # ---------- INTERFACE ----------
    def configure_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        self.colors = {
            "page": "#F6F8FB",
            "panel": "#FFFFFF",
            "navy": "#263746",
            "blue": "#4967E8",
            "blue_hover": "#3D59D4",
            "text": "#243447",
            "muted": "#64748B",
            "border": "#E6EAF0",
            "success": "#15803D",
            "warning": "#B45309",
            "sidebar": "#F8FAFD",
            "sidebar_muted": "#596777",
            "sidebar_active": "#EAF0FF",
        }
        self.root.configure(bg=self.colors["page"])

        style.configure(".", font=("Segoe UI", 10))
        style.configure("TFrame", background=self.colors["page"])
        style.configure(
            "TLabel", background=self.colors["page"],
            foreground=self.colors["text"], font=("Segoe UI", 10)
        )
        style.configure(
            "Title.TLabel", background=self.colors["navy"],
            foreground="#FFFFFF", font=("Segoe UI", 22, "bold")
        )
        style.configure(
            "Subtitle.TLabel", background=self.colors["navy"],
            foreground="#D8E5F2", font=("Segoe UI", 10)
        )
        style.configure(
            "Heading.TLabel", background=self.colors["page"],
            foreground=self.colors["navy"], font=("Segoe UI", 14, "bold")
        )
        style.configure(
            "Muted.TLabel", background=self.colors["page"],
            foreground=self.colors["muted"], font=("Segoe UI", 9)
        )
        style.configure(
            "TLabelframe", background=self.colors["panel"],
            bordercolor=self.colors["border"], relief="solid"
        )
        style.configure(
            "TLabelframe.Label", background=self.colors["panel"],
            foreground=self.colors["navy"], font=("Segoe UI", 10, "bold")
        )
        style.configure(
            "TButton", padding=(12, 8), background="#E8EEF6",
            foreground=self.colors["navy"], bordercolor=self.colors["border"],
            font=("Segoe UI", 9, "bold")
        )
        style.map(
            "TButton",
            background=[("active", "#DCE7F4"), ("pressed", "#CBD9E9")],
            foreground=[("disabled", "#94A3B8")]
        )
        style.configure(
            "Accent.TButton", padding=(14, 9),
            background=self.colors["blue"], foreground="#FFFFFF",
            bordercolor=self.colors["blue"], font=("Segoe UI", 9, "bold")
        )
        style.map(
            "Accent.TButton",
            background=[("active", self.colors["blue_hover"]),
                        ("pressed", self.colors["navy"])],
            foreground=[("active", "#FFFFFF")]
        )
        style.configure(
            "TEntry", padding=7, fieldbackground="#FFFFFF",
            foreground=self.colors["text"], bordercolor=self.colors["border"]
        )
        style.configure(
            "TNotebook", background=self.colors["page"], borderwidth=0,
            tabmargins=(2, 6, 2, 0)
        )
        style.configure(
            "TNotebook.Tab", padding=(17, 10),
            background="#E7EDF5", foreground=self.colors["muted"],
            font=("Segoe UI", 9, "bold")
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", self.colors["panel"]),
                        ("active", "#DCE7F4")],
            foreground=[("selected", self.colors["blue"]),
                        ("active", self.colors["navy"])]
        )
        style.configure(
            "Treeview", rowheight=32, font=("Segoe UI", 9),
            background="#FFFFFF", fieldbackground="#FFFFFF",
            foreground=self.colors["text"], bordercolor=self.colors["border"]
        )
        style.configure(
            "Treeview.Heading", padding=(8, 9),
            background="#EAF0F7", foreground=self.colors["navy"],
            font=("Segoe UI", 9, "bold")
        )
        style.map(
            "Treeview",
            background=[("selected", "#DCEAFE")],
            foreground=[("selected", self.colors["navy"])]
        )

    def build_interface(self):
        shell = tk.Frame(self.root, bg=self.colors["page"])
        shell.pack(fill="both", expand=True)

        sidebar = tk.Frame(
            shell, bg=self.colors["sidebar"], width=226,
            highlightthickness=1, highlightbackground=self.colors["border"]
        )
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=self.colors["sidebar"], padx=20, pady=22)
        brand.pack(fill="x")
        tk.Label(
            brand, text="âœš", bg="#EAF0FF", fg=self.colors["blue"],
            font=("Segoe UI", 17, "bold"), width=3, pady=7
        ).pack(anchor="w", pady=(0, 12))
        tk.Label(
            brand, text="Dr Kiran's Diabetes Care", bg=self.colors["sidebar"],
            fg=self.colors["navy"], font=("Segoe UI", 15, "bold")
        ).pack(anchor="w")
        tk.Label(
            brand, text="PATIENT MONITORING SYSTEM", bg=self.colors["sidebar"],
            fg="#8995A3", font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", pady=(4, 0))

        clinic = tk.Frame(
            sidebar, bg="#FFFFFF", highlightthickness=1,
            highlightbackground=self.colors["border"], padx=12, pady=10
        )
        clinic.pack(fill="x", padx=12, pady=(12, 18))
        tk.Label(
            clinic, text="âŒ‚  Dr Kiran's Diabetes Care", bg="#FFFFFF",
            fg=self.colors["text"], font=("Segoe UI", 9, "bold")
        ).pack(anchor="w")
        tk.Label(
            clinic, text="Local patient records", bg="#FFFFFF",
            fg=self.colors["muted"], font=("Segoe UI", 8)
        ).pack(anchor="w", pady=(3, 0))

        tk.Label(
            sidebar, text="CLINIC", bg=self.colors["sidebar"],
            fg="#9AA4B1", font=("Segoe UI", 8, "bold"), padx=20
        ).pack(anchor="w", pady=(4, 8))

        self.nav_buttons = {}
        navigation = [
            ("â–¦   Dashboard", "dashboard"),
            ("â™™   Patients", "patients"),
            ("ï¼‹   Add Reading", "add"),
            ("â–¤   Patient Analysis", "analysis"),
            ("â—·   Reading History", "history"),
        ]
        for label, key in navigation:
            button = tk.Button(
                sidebar, text=label, anchor="w",
                command=lambda section=key: self.show_section(section),
                bg=self.colors["sidebar"], fg=self.colors["sidebar_muted"],
                activebackground=self.colors["sidebar_active"],
                activeforeground=self.colors["blue"], relief="flat", bd=0,
                padx=18, pady=11, font=("Segoe UI", 9),
                cursor="hand2", highlightthickness=0
            )
            button.pack(fill="x", padx=10, pady=2)
            self.nav_buttons[key] = button

        spacer = tk.Frame(sidebar, bg=self.colors["sidebar"])
        spacer.pack(fill="both", expand=True)
        tk.Frame(sidebar, bg=self.colors["border"], height=1).pack(fill="x")
        tk.Label(
            sidebar, text="â—  Local SQLite database",
            bg=self.colors["sidebar"], fg="#8995A3",
            font=("Segoe UI", 8), padx=18, pady=0
        ).pack(anchor="w", pady=(14, 3))
        tk.Label(
            sidebar, text="Built by Ganga Kaushal Raju",
            bg=self.colors["sidebar"], fg="#8995A3",
            font=("Segoe UI", 8), padx=18, pady=0
        ).pack(anchor="w", pady=(0, 16))

        main = tk.Frame(shell, bg=self.colors["page"])
        main.pack(side="left", fill="both", expand=True)

        topbar = tk.Frame(
            main, bg="#FFFFFF", padx=26, pady=16,
            highlightthickness=1, highlightbackground=self.colors["border"]
        )
        topbar.pack(fill="x")
        tk.Label(
            topbar, text="Dr Kiran's Diabetes Care Patient Monitoring System",
            bg="#FFFFFF", fg=self.colors["navy"],
            font=("Segoe UI", 16, "bold")
        ).pack(side="left")
        tk.Label(
            topbar, text="â—  LOCAL DATABASE", bg="#EAF7F0",
            fg="#23845A", font=("Segoe UI", 8, "bold"),
            padx=11, pady=7
        ).pack(side="right")

        self.page_container = tk.Frame(
            main, bg=self.colors["page"], padx=24, pady=20
        )
        self.page_container.pack(fill="both", expand=True)

        self.dashboard_tab = ttk.Frame(self.page_container, padding=2)
        self.patient_tab = ttk.Frame(self.page_container, padding=2)
        self.reading_tab = ttk.Frame(self.page_container, padding=2)
        self.analysis_tab = ttk.Frame(self.page_container, padding=2)
        self.history_tab = ttk.Frame(self.page_container, padding=2)

        self.build_dashboard()
        self.build_patient_tab()
        self.build_reading_tab()
        self.build_analysis_tab()
        self.build_history_tab()

        self.sections = {
            "dashboard": self.dashboard_tab,
            "patients": self.patient_tab,
            "add": self.reading_tab,
            "analysis": self.analysis_tab,
            "history": self.history_tab,
        }
        self.show_section("dashboard")


    def show_section(self, section):
        for frame in self.sections.values():
            frame.pack_forget()
        self.sections[section].pack(fill="both", expand=True)
        for key, button in self.nav_buttons.items():
            active = key == section
            button.configure(
                bg=self.colors["sidebar_active"] if active else self.colors["sidebar"],
                fg=self.colors["blue"] if active else self.colors["sidebar_muted"],
                font=("Segoe UI", 9, "bold" if active else "normal")
            )

    def build_dashboard(self):
        ttk.Label(self.dashboard_tab, text="Clinic Overview",
                  style="Heading.TLabel").pack(anchor="w", pady=(0, 12))

        cards = ttk.Frame(self.dashboard_tab)
        cards.pack(fill="x")
        self.total_patients_var = tk.StringVar(value="0")
        self.total_readings_var = tk.StringVar(value="0")
        self.high_risk_var = tk.StringVar(value="0")
        self.make_stat_card(cards, "Registered patients", self.total_patients_var, 0)
        self.make_stat_card(cards, "Total readings", self.total_readings_var, 1)
        self.make_stat_card(cards, "Elevated averages", self.high_risk_var, 2)

        ttk.Label(self.dashboard_tab, text="Patients with elevated average",
                  style="Heading.TLabel").pack(anchor="w", pady=(24, 8))
        columns = ("patient_id", "name", "average", "category", "trend")
        self.high_tree = ttk.Treeview(
            self.dashboard_tab, columns=columns, show="headings", height=9
        )
        self.high_tree.tag_configure("even", background="#FFFFFF")
        self.high_tree.tag_configure("odd", background="#F4F8FC")
        headings = {
            "patient_id": "Patient ID", "name": "Patient name",
            "average": "Average (mg/dL)", "category": "Screening category",
            "trend": "Trend"
        }
        widths = {"patient_id": 120, "name": 220, "average": 150,
                  "category": 190, "trend": 150}
        for col in columns:
            self.high_tree.heading(col, text=headings[col])
            self.high_tree.column(col, width=widths[col], anchor="center")
        self.high_tree.pack(fill="both", expand=True)

        ttk.Button(self.dashboard_tab, text="Refresh dashboard",
                   command=self.refresh_all).pack(anchor="e", pady=10)

    def make_stat_card(self, parent, label, variable, column):
        card = tk.Frame(
            parent, bg="#FFFFFF", highlightthickness=1,
            highlightbackground=self.colors["border"], padx=18, pady=14
        )
        card.grid(row=0, column=column, sticky="nsew", padx=(0, 12))
        tk.Label(
            card, text=label.upper(), bg="#FFFFFF",
            fg=self.colors["muted"], font=("Segoe UI", 8, "bold")
        ).pack(anchor="w")
        tk.Label(
            card, textvariable=variable, bg="#FFFFFF",
            fg=self.colors["navy"], font=("Segoe UI", 26, "bold")
        ).pack(anchor="w", pady=(5, 0))
        parent.columnconfigure(column, weight=1)

    def build_patient_tab(self):
        form = ttk.LabelFrame(self.patient_tab, text="Register a patient", padding=12)
        form.pack(fill="x", pady=(0, 14))

        self.patient_id_entry = self.add_labeled_entry(form, "Patient ID", 0, 0)
        self.name_entry = self.add_labeled_entry(form, "Full name", 0, 2)
        self.age_entry = self.add_labeled_entry(form, "Age", 0, 4)
        self.phone_entry = self.add_labeled_entry(form, "Phone number", 1, 0)
        self.location_entry = self.add_labeled_entry(form, "Location", 1, 2)
        self.review_entry = self.add_labeled_entry(form, "Next review (YYYY-MM-DD)", 1, 4)
        clinical = ttk.LabelFrame(self.patient_tab, text="Clinical measurements", padding=10)
        clinical.pack(fill="x", pady=(0, 12))
        self.clinical_entries = {}
        fields = [
            ("Weight (kg)", "weight"), ("BP (mmHg)", "bp"),
            ("FBS (mg/dL)", "fbs"), ("PLBS (mg/dL)", "plbs"),
            ("HbA1c (%)", "hba1c"), ("Height (cm)", "height"),
            ("Heart rate (bpm)", "heart_rate"), ("Waist circumference (cm)", "waist_circumference"),
        ]
        for index, (label, key) in enumerate(fields):
            row, col = divmod(index, 4)
            self.clinical_entries[key] = self.add_labeled_entry(
                clinical, label, row, col * 2
            )
        ttk.Label(clinical, text="BMI is calculated automatically from weight and height.",
                  style="Muted.TLabel").grid(row=2, column=0, columnspan=8, sticky="w", padx=8, pady=4)

        custom_box = ttk.LabelFrame(self.patient_tab, text="Additional client-defined fields", padding=10)
        custom_box.pack(fill="x", pady=(0, 12))
        custom_header = ttk.Frame(custom_box)
        custom_header.pack(fill="x")
        ttk.Label(custom_header, text="Add tests or measurements with your own units.",
                  style="Muted.TLabel").pack(side="left")
        ttk.Button(custom_header, text="Save values to selected patient",
                   command=self.save_custom_fields_to_selected_patient).pack(side="right", padx=(8, 0))
        ttk.Button(custom_header, text="Manage custom fields", command=self.manage_custom_fields).pack(side="right")
        self.custom_entries_frame = ttk.Frame(custom_box)
        self.custom_entries_frame.pack(fill="x", pady=(8, 0))
        self.custom_field_entries = {}
        self.refresh_custom_field_entries()

        ttk.Button(form, text="Register patient", style="Accent.TButton",
                   command=self.add_patient).grid(row=2, column=0, columnspan=2, padx=10, pady=8, sticky="w")

        search_frame = ttk.Frame(self.patient_tab)
        search_frame.pack(fill="x", pady=(0, 8))
        ttk.Label(search_frame, text="Search by patient ID or name:").pack(side="left")
        self.search_entry = ttk.Entry(search_frame, width=28)
        self.search_entry.pack(side="left", padx=8)
        ttk.Button(search_frame, text="Search", command=self.search_patients).pack(side="left")
        ttk.Button(search_frame, text="Show all / Sort by average", command=self.sort_patients).pack(side="left", padx=8)

        columns = ("patient_id", "name", "age", "phone", "location", "review", "readings", "average", "category")
        self.patient_tree = ttk.Treeview(self.patient_tab, columns=columns, show="headings", height=10)
        self.patient_tree.tag_configure("even", background="#FFFFFF")
        self.patient_tree.tag_configure("odd", background="#F4F8FC")
        headings = {
            "patient_id": "Patient ID", "name": "Full name", "age": "Age",
            "phone": "Phone", "location": "Location", "review": "Next review",
            "readings": "No. of readings", "average": "Average (mg/dL)",
            "category": "Screening category"
        }
        widths = {"patient_id": 100, "name": 150, "age": 48, "phone": 110,
                  "location": 105, "review": 105, "readings": 95, "average": 120, "category": 145}
        for col in columns:
            self.patient_tree.heading(col, text=headings[col])
            self.patient_tree.column(col, width=widths[col], anchor="center")
        self.patient_tree.pack(fill="both", expand=True)
        self.patient_tree.bind("<<TreeviewSelect>>", self.on_patient_select)

        management = ttk.Frame(self.patient_tab)
        management.pack(fill="x", pady=(10, 0))
        ttk.Label(management, text="Select a patient to manage their details.", style="Muted.TLabel").pack(side="left")
        ttk.Button(management, text="Delete patient", command=self.delete_patient).pack(side="right", padx=(8, 0))
        ttk.Button(management, text="Edit patient", style="Accent.TButton", command=self.edit_patient).pack(side="right")

    def build_reading_tab(self):
        form = ttk.LabelFrame(self.reading_tab, text="Record fasting glucose",
                              padding=16)
        form.pack(fill="x", anchor="n")

        self.reading_patient_entry = self.add_labeled_entry(
            form, "Patient ID", 0, 0
        )
        self.reading_date_entry = self.add_labeled_entry(
            form, "Date (YYYY-MM-DD)", 0, 2
        )
        self.reading_date_entry.insert(0, date.today().isoformat())
        self.glucose_entry = self.add_labeled_entry(
            form, "Fasting glucose (mg/dL)", 0, 4
        )
        ttk.Button(form, text="Save reading", style="Accent.TButton",
                   command=self.add_reading).grid(row=0, column=6, padx=10, pady=8)

        ttk.Label(
            self.reading_tab,
            text=("Enter one fasting reading for a registered patient. "
                  "Multiple readings can be recorded on different dates."),
            wraplength=800,
        ).pack(anchor="w", pady=18)

    def build_analysis_tab(self):
        breadcrumb = tk.Frame(self.analysis_tab, bg=self.colors["page"])
        breadcrumb.pack(fill="x", pady=(0, 12))
        tk.Label(
            breadcrumb, text="Patient list   â€º   ",
            bg=self.colors["page"], fg="#9AA4B1",
            font=("Segoe UI", 9)
        ).pack(side="left")
        tk.Label(
            breadcrumb, text="Patient detail",
            bg=self.colors["page"], fg=self.colors["blue"],
            font=("Segoe UI", 9, "bold")
        ).pack(side="left")

        profile = tk.Frame(
            self.analysis_tab, bg="#FFFFFF", padx=16, pady=14,
            highlightthickness=1, highlightbackground=self.colors["border"]
        )
        profile.pack(fill="x", pady=(0, 12))

        self.profile_initials = tk.StringVar(value="â€”")
        tk.Label(
            profile, textvariable=self.profile_initials,
            bg="#EAF0FF", fg=self.colors["blue"],
            font=("Segoe UI", 16, "bold"), width=4, height=2
        ).pack(side="left", padx=(0, 14))

        profile_text = tk.Frame(profile, bg="#FFFFFF")
        profile_text.pack(side="left", fill="x", expand=True)
        self.analysis_patient_var = tk.StringVar(value="Patient record")
        tk.Label(
            profile_text, textvariable=self.analysis_patient_var,
            bg="#FFFFFF", fg=self.colors["navy"],
            font=("Segoe UI", 14, "bold")
        ).pack(anchor="w")
        self.profile_subtitle = tk.StringVar(
            value="Enter a patient ID to open their record."
        )
        tk.Label(
            profile_text, textvariable=self.profile_subtitle,
            bg="#FFFFFF", fg=self.colors["muted"],
            font=("Segoe UI", 9)
        ).pack(anchor="w", pady=(4, 0))

        select = tk.Frame(profile, bg="#FFFFFF")
        select.pack(side="right")
        self.analysis_id_entry = ttk.Entry(select, width=15)
        self.analysis_id_entry.pack(side="left", padx=(0, 8))
        ttk.Button(
            select, text="Open record", style="Accent.TButton",
            command=self.analyse_patient
        ).pack(side="left")
        ttk.Button(
            select, text="ï¼‹ Add reading",
            command=lambda: self.show_section("add")
        ).pack(side="left", padx=(8, 0))

        tabs = tk.Frame(self.analysis_tab, bg=self.colors["page"])
        tabs.pack(fill="x", pady=(0, 12))
        for label in ("Patient information", "Glucose history", "Analysis"):
            tk.Label(
                tabs, text=label, bg=self.colors["page"],
                fg=self.colors["blue"] if label == "Patient information"
                else self.colors["muted"],
                font=("Segoe UI", 9, "bold" if label == "Patient information" else "normal"),
                padx=14, pady=9
            ).pack(side="left")

        body = tk.Frame(self.analysis_tab, bg=self.colors["page"])
        body.pack(fill="both", expand=True)

        left = tk.Frame(
            body, bg="#FFFFFF", width=270,
            highlightthickness=1, highlightbackground=self.colors["border"],
            padx=18, pady=18
        )
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)
        tk.Label(
            left, text="PATIENT INFORMATION", bg="#FFFFFF",
            fg="#929EAC", font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", pady=(0, 14))

        self.info_name = tk.StringVar(value="â€”")
        self.info_id = tk.StringVar(value="â€”")
        self.info_age = tk.StringVar(value="â€”")
        self.info_readings = tk.StringVar(value="â€”")
        self.info_average = tk.StringVar(value="â€”")
        for label, variable in [
            ("Full name", self.info_name),
            ("Patient ID", self.info_id),
            ("Age", self.info_age),
            ("Number of readings", self.info_readings),
            ("Average fasting glucose", self.info_average),
        ]:
            tk.Label(
                left, text=label, bg="#FFFFFF", fg=self.colors["muted"],
                font=("Segoe UI", 8)
            ).pack(anchor="w", pady=(8, 2))
            tk.Label(
                left, textvariable=variable, bg="#FFFFFF",
                fg=self.colors["text"], font=("Segoe UI", 10, "bold")
            ).pack(anchor="w")

        right = tk.Frame(
            body, bg="#FFFFFF",
            highlightthickness=1, highlightbackground=self.colors["border"],
            padx=18, pady=16
        )
        right.pack(side="left", fill="both", expand=True)

        top = tk.Frame(right, bg="#FFFFFF")
        top.pack(fill="x", pady=(0, 12))
        tk.Label(
            top, text="Medical record",
            bg="#FFFFFF", fg=self.colors["navy"],
            font=("Segoe UI", 12, "bold")
        ).pack(side="left")
        self.analysis_category_var = tk.StringVar(value="Not analysed")
        tk.Label(
            top, textvariable=self.analysis_category_var,
            bg="#EEF2FF", fg=self.colors["blue"],
            font=("Segoe UI", 8, "bold"), padx=10, pady=5
        ).pack(side="right")

        tk.Label(
            right, text="Fasting glucose readings",
            bg="#FFFFFF", fg=self.colors["navy"],
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", pady=(0, 7))

        self.timeline_tree = ttk.Treeview(
            right, columns=("date", "glucose", "category"),
            show="headings", height=6
        )
        self.timeline_tree.heading("date", text="READING DATE")
        self.timeline_tree.heading("glucose", text="FASTING GLUCOSE")
        self.timeline_tree.heading("category", text="SCREENING CATEGORY")
        self.timeline_tree.column("date", width=150, anchor="w")
        self.timeline_tree.column("glucose", width=160, anchor="center")
        self.timeline_tree.column("category", width=180, anchor="center")
        self.timeline_tree.pack(fill="x", pady=(0, 12))

        self.analysis_text = tk.Text(
            right, height=3, wrap="word",
            font=("Segoe UI", 9), state="disabled",
            background="#F8FAFD", foreground=self.colors["text"],
            relief="flat", borderwidth=0, padx=12, pady=10
        )
        self.analysis_text.pack(fill="x", pady=(0, 10))
        self.show_analysis_text(
            "Enter a patient ID and open the record to view their readings and summary."
        )

        chart_head = tk.Frame(right, bg="#FFFFFF")
        chart_head.pack(fill="x", pady=(0, 6))
        tk.Label(
            chart_head, text="Glucose trend",
            bg="#FFFFFF", fg=self.colors["navy"],
            font=("Segoe UI", 10, "bold")
        ).pack(side="left")
        ttk.Button(
            chart_head, text="Export report",
            command=self.export_patient_report
        ).pack(side="right")

        self.chart = tk.Canvas(
            right, height=170, background="#FFFFFF",
            highlightthickness=1, highlightbackground=self.colors["border"]
        )
        self.chart.pack(fill="both", expand=True)
        self.chart.bind("<Configure>", lambda event: self.redraw_current_chart())
        self.current_chart_rows = []
        self.draw_chart([])


    def make_analysis_card(self, parent, label, variable, column):
        card = tk.Frame(
            parent, bg="#FFFFFF", highlightthickness=1,
            highlightbackground=self.colors["border"], padx=12, pady=11
        )
        card.grid(row=0, column=column, sticky="nsew", padx=(0, 9))
        tk.Label(
            card, text=label, bg="#FFFFFF", fg=self.colors["muted"],
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w")
        tk.Label(
            card, textvariable=variable, bg="#FFFFFF",
            fg=self.colors["navy"], font=("Segoe UI", 15, "bold"),
            wraplength=175, justify="left"
        ).pack(anchor="w", pady=(7, 0))

    def add_labeled_entry(self, parent, label, row, column):
        ttk.Label(parent, text=label).grid(
            row=row, column=column, sticky="w", padx=(8, 4), pady=8
        )
        entry = ttk.Entry(parent, width=18)
        entry.grid(row=row, column=column + 1, sticky="w", padx=(0, 8), pady=8)
        return entry

    def build_history_tab(self):
        controls = ttk.LabelFrame(
            self.history_tab, text="View a patient's reading history", padding=12
        )
        controls.pack(fill="x", pady=(0, 12))

        ttk.Label(controls, text="Patient ID:").pack(side="left")
        self.history_id_entry = ttk.Entry(controls, width=22)
        self.history_id_entry.pack(side="left", padx=8)
        ttk.Button(
            controls, text="Load history", command=self.load_reading_history
        ).pack(side="left")

        self.history_summary_var = tk.StringVar(
            value="Enter a patient ID to view their recorded readings."
        )
        ttk.Label(
            self.history_tab, textvariable=self.history_summary_var,
            style="Heading.TLabel"
        ).pack(anchor="w", pady=(0, 8))

        columns = ("reading_id", "reading_date", "glucose")
        self.history_tree = ttk.Treeview(
            self.history_tab, columns=columns, show="headings", height=14
        )
        self.history_tree.tag_configure("even", background="#FFFFFF")
        self.history_tree.tag_configure("odd", background="#F4F8FC")
        self.history_tree.heading("reading_id", text="Record ID")
        self.history_tree.heading("reading_date", text="Reading date")
        self.history_tree.heading("glucose", text="Fasting glucose (mg/dL)")
        self.history_tree.column("reading_id", width=120, anchor="center")
        self.history_tree.column("reading_date", width=220, anchor="center")
        self.history_tree.column("glucose", width=240, anchor="center")
        self.history_tree.pack(fill="both", expand=True)

        history_actions = ttk.Frame(self.history_tab)
        history_actions.pack(fill="x", pady=(10, 0))
        ttk.Label(
            history_actions, text="Select a reading to edit or delete it.",
            style="Muted.TLabel"
        ).pack(side="left")
        ttk.Button(
            history_actions, text="Delete reading",
            command=self.delete_reading
        ).pack(side="right", padx=(8, 0))
        ttk.Button(
            history_actions, text="Edit reading",
            style="Accent.TButton", command=self.edit_reading
        ).pack(side="right")

    # ---------- VALIDATION AND ANALYSIS ----------
    @staticmethod
    def classify_glucose(value):
        if value <= NORMAL_UPPER:
            return "Normal range"
        if value <= PREDIABETES_UPPER:
            return "Prediabetes range"
        return "Diabetes range"

    @staticmethod
    def detect_trend(values):
        """Use the slope across all readings to estimate the overall trend."""
        if len(values) < 2:
            return "Insufficient data"

        x_values = list(range(len(values)))
        x_mean = sum(x_values) / len(x_values)
        y_mean = sum(values) / len(values)

        numerator = sum(
            (x - x_mean) * (y - y_mean)
            for x, y in zip(x_values, values)
        )
        denominator = sum((x - x_mean) ** 2 for x in x_values)

        if denominator == 0:
            return "Stable"

        slope = numerator / denominator
        if slope > TREND_TOLERANCE:
            return "Increasing"
        if slope < -TREND_TOLERANCE:
            return "Decreasing"
        return "Stable"

    def get_patient_analysis(self, patient_id):
        cursor = self.connection.cursor()
        cursor.execute(
            "SELECT reading_date, glucose FROM readings "
            "WHERE patient_id = ? ORDER BY reading_date, reading_id",
            (patient_id,),
        )
        rows = cursor.fetchall()
        if not rows:
            return None
        values = [float(row[1]) for row in rows]
        average = sum(values) / len(values)
        category = self.classify_glucose(average)
        trend = self.detect_trend(values)
        high_readings = [value for value in values
                         if value >= ELEVATED_READING_ALERT]
        return {
            "rows": rows, "values": values, "average": average,
            "category": category, "trend": trend,
            "high_readings": high_readings,
        }

    # ---------- CUSTOM CLINICAL FIELDS ----------
    def get_custom_fields(self):
        return self.connection.execute(
            "SELECT field_id, field_name, unit FROM custom_field_definitions ORDER BY field_name"
        ).fetchall()

    def refresh_custom_field_entries(self):
        for widget in self.custom_entries_frame.winfo_children():
            widget.destroy()
        self.custom_field_entries = {}
        fields = self.get_custom_fields()
        if not fields:
            ttk.Label(self.custom_entries_frame, text="No additional fields yet.",
                      style="Muted.TLabel").pack(anchor="w")
            return
        for index, (field_id, field_name, unit) in enumerate(fields):
            row, col = divmod(index, 3)
            label = f"{field_name} ({unit})" if unit else field_name
            entry = self.add_labeled_entry(self.custom_entries_frame, label, row, col * 2)
            self.custom_field_entries[field_id] = entry

    def save_custom_fields_to_selected_patient(self):
        selection = self.patient_tree.selection()
        if not selection:
            messagebox.showwarning(
                "Select a patient", "Select an existing patient from the patient list first."
            )
            return
        patient_id = selection[0]
        if not self.custom_field_entries:
            messagebox.showinfo("No custom fields", "Add a custom field first.")
            return
        for field_id, entry in self.custom_field_entries.items():
            self.connection.execute(
                "INSERT OR REPLACE INTO patient_custom_values (patient_id, field_id, field_value) VALUES (?, ?, ?)",
                (patient_id, field_id, entry.get().strip())
            )
        self.connection.commit()
        for entry in self.custom_field_entries.values():
            entry.delete(0, "end")
        messagebox.showinfo("Saved", f"Additional clinical values saved for patient {patient_id}.")

    def manage_custom_fields(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Manage additional clinical fields")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        panel = ttk.Frame(dialog, padding=18)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Add a custom field", style="Heading.TLabel").pack(anchor="w", pady=(0, 10))
        ttk.Label(panel, text="Field name (e.g. Iron, LDL, TGL)").pack(anchor="w")
        name_entry = ttk.Entry(panel, width=34)
        name_entry.pack(fill="x", pady=(3, 9))
        ttk.Label(panel, text="Unit (e.g. mg/dL, Âµg/dL, mmol/L)").pack(anchor="w")
        unit_entry = ttk.Entry(panel, width=34)
        unit_entry.pack(fill="x", pady=(3, 10))
        list_frame = ttk.LabelFrame(panel, text="Existing custom fields", padding=8)
        list_frame.pack(fill="x", pady=(0, 10))
        existing_list = tk.Listbox(list_frame, height=6, width=45)
        existing_list.pack(fill="x")

        def reload_list():
            existing_list.delete(0, "end")
            for field_id, field_name, unit in self.get_custom_fields():
                existing_list.insert("end", f"{field_name} ({unit or 'no unit'})")
        reload_list()

        def add_field():
            field_name = name_entry.get().strip()
            unit = unit_entry.get().strip()
            if not field_name:
                messagebox.showerror("Missing field name", "Enter a name for the field.", parent=dialog)
                return
            try:
                self.connection.execute(
                    "INSERT INTO custom_field_definitions (field_name, unit) VALUES (?, ?)",
                    (field_name, unit)
                )
                self.connection.commit()
            except sqlite3.IntegrityError:
                messagebox.showerror("Already exists", "A field with this name already exists.", parent=dialog)
                return
            name_entry.delete(0, "end")
            unit_entry.delete(0, "end")
            reload_list()
            self.refresh_custom_field_entries()

        def remove_field():
            selected = existing_list.curselection()
            if not selected:
                return
            field = self.get_custom_fields()[selected[0]]
            if messagebox.askyesno("Remove field", f"Remove {field[1]} and its saved values from all patient records?", parent=dialog):
                self.connection.execute("DELETE FROM custom_field_definitions WHERE field_id = ?", (field[0],))
                self.connection.commit()
                reload_list()
                self.refresh_custom_field_entries()

        buttons = ttk.Frame(panel)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Add field", command=add_field).pack(side="left")
        ttk.Button(buttons, text="Remove selected", command=remove_field).pack(side="left", padx=8)
        ttk.Button(buttons, text="Close", command=dialog.destroy).pack(side="right")

    # ---------- DATABASE ACTIONS ----------
    def add_patient(self):
        patient_id = self.patient_id_entry.get().strip()
        name = self.name_entry.get().strip()
        age_text = self.age_entry.get().strip()
        if not patient_id or not name or not age_text:
            messagebox.showerror("Missing information", "Patient ID, name and age are required.")
            return
        try:
            age = int(age_text)
            if not 1 <= age <= 120:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid age", "Age must be a whole number between 1 and 120.")
            return

        values = {key: entry.get().strip() for key, entry in self.clinical_entries.items()}
        numeric_fields = ("weight", "fbs", "plbs", "hba1c", "height", "heart_rate", "waist_circumference")
        converted = {}
        try:
            for key in numeric_fields:
                converted[key] = float(values[key]) if values[key] else None
                if converted[key] is not None and converted[key] <= 0:
                    raise ValueError
            heart_rate = converted["heart_rate"]
            if heart_rate is not None:
                if not heart_rate.is_integer():
                    raise ValueError
                converted["heart_rate"] = int(heart_rate)
            height = converted["height"]
            weight = converted["weight"]
            bmi = round(weight / ((height / 100) ** 2), 1) if weight and height else None
        except ValueError:
            messagebox.showerror("Invalid measurement", "Enter positive numbers for clinical measurements; heart rate must be a whole number.")
            return

        review_date = self.review_entry.get().strip()
        if review_date:
            try:
                datetime.strptime(review_date, "%Y-%m-%d")
            except ValueError:
                messagebox.showerror("Invalid review date", "Use YYYY-MM-DD for the next consultation date.")
                return

        columns = ["patient_id", "full_name", "age", "created_at", "phone", "location", "next_review_date",
                   "weight", "bp", "fbs", "plbs", "hba1c", "height", "heart_rate", "bmi", "waist_circumference"]
        row = [patient_id, name, age, date.today().isoformat(), self.phone_entry.get().strip(),
               self.location_entry.get().strip(), review_date,
               converted["weight"], values["bp"], converted["fbs"], converted["plbs"],
               converted["hba1c"], converted["height"], converted["heart_rate"], bmi,
               converted["waist_circumference"]]
        try:
            placeholders = ", ".join("?" for _ in columns)
            self.connection.execute(
                f"INSERT INTO patients ({', '.join(columns)}) VALUES ({placeholders})", row
            )
            self.connection.commit()
            for field_id, entry in self.custom_field_entries.items():
                self.connection.execute(
                    "INSERT OR REPLACE INTO patient_custom_values (patient_id, field_id, field_value) VALUES (?, ?, ?)",
                    (patient_id, field_id, entry.get().strip())
                )
            self.connection.commit()
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate patient ID", "This patient ID already exists.")
            return

        for entry in [self.patient_id_entry, self.name_entry, self.age_entry, self.phone_entry,
                      self.location_entry, self.review_entry, *self.clinical_entries.values(),
                      *self.custom_field_entries.values()]:
            entry.delete(0, "end")
        self.refresh_all()
        messagebox.showinfo("Success", "Patient registered successfully.")

    def edit_patient(self):
        selection = self.patient_tree.selection()
        if not selection:
            messagebox.showwarning(
                "Select a patient", "Choose a patient from the table first."
            )
            return

        patient_id = selection[0]
        cursor = self.connection.cursor()
        cursor.execute(
            "SELECT full_name, age FROM patients WHERE patient_id = ?",
            (patient_id,)
        )
        patient = cursor.fetchone()
        if patient is None:
            messagebox.showerror("Patient not found", "This patient no longer exists.")
            self.refresh_all()
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("Edit patient details")
        dialog.configure(bg=self.colors["page"])
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        dialog.geometry("420x260")

        panel = ttk.Frame(dialog, padding=20)
        panel.pack(fill="both", expand=True)
        ttk.Label(
            panel, text=f"Edit patient: {patient_id}",
            style="Heading.TLabel"
        ).pack(anchor="w", pady=(0, 14))

        ttk.Label(panel, text="Full name").pack(anchor="w")
        name_entry = ttk.Entry(panel)
        name_entry.pack(fill="x", pady=(4, 12))
        name_entry.insert(0, patient[0])

        ttk.Label(panel, text="Age").pack(anchor="w")
        age_entry = ttk.Entry(panel)
        age_entry.pack(fill="x", pady=(4, 14))
        age_entry.insert(0, str(patient[1]))

        def save_changes():
            name = name_entry.get().strip()
            age_text = age_entry.get().strip()
            if not name or not age_text:
                messagebox.showerror(
                    "Missing information", "Enter both name and age.", parent=dialog
                )
                return
            try:
                age = int(age_text)
                if not 1 <= age <= 120:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    "Invalid age", "Age must be a whole number from 1 to 120.",
                    parent=dialog
                )
                return

            self.connection.execute(
                "UPDATE patients SET full_name = ?, age = ? WHERE patient_id = ?",
                (name, age, patient_id)
            )
            self.connection.commit()
            dialog.destroy()
            self.refresh_all()
            messagebox.showinfo("Updated", "Patient details have been updated.")

        buttons = ttk.Frame(panel)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
        ttk.Button(
            buttons, text="Save changes", style="Accent.TButton",
            command=save_changes
        ).pack(side="right", padx=(0, 8))

    def delete_patient(self):
        selection = self.patient_tree.selection()
        if not selection:
            messagebox.showwarning(
                "Select a patient", "Choose a patient from the table first."
            )
            return

        patient_id = selection[0]
        cursor = self.connection.cursor()
        cursor.execute(
            "SELECT full_name FROM patients WHERE patient_id = ?", (patient_id,)
        )
        patient = cursor.fetchone()
        if patient is None:
            messagebox.showerror("Patient not found", "This patient no longer exists.")
            self.refresh_all()
            return

        cursor.execute(
            "SELECT COUNT(*) FROM readings WHERE patient_id = ?", (patient_id,)
        )
        reading_count = cursor.fetchone()[0]
        confirmed = messagebox.askyesno(
            "Confirm patient deletion",
            f"Delete {patient[0]} ({patient_id})?\\n\\n"
            f"This will also permanently delete {reading_count} associated "
            "glucose reading(s). This action cannot be undone.",
            icon="warning"
        )
        if not confirmed:
            return

        self.connection.execute(
            "DELETE FROM patients WHERE patient_id = ?", (patient_id,)
        )
        self.connection.commit()
        self.refresh_all()
        self.history_summary_var.set("Select a patient to view their reading history.")
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        self.show_analysis_text("Select a patient to generate an analysis.")
        self.analysis_patient_var.set("Patient record")
        self.profile_subtitle.set("Enter a patient ID to open their record.")
        self.profile_initials.set("â€”")
        self.info_name.set("â€”")
        self.info_id.set("â€”")
        self.info_age.set("â€”")
        self.info_readings.set("â€”")
        self.info_average.set("â€”")
        self.analysis_category_var.set("Not analysed")
        for item in self.timeline_tree.get_children():
            self.timeline_tree.delete(item)
        self.current_chart_rows = []
        self.draw_chart([])
        messagebox.showinfo("Patient deleted", "The patient and associated readings were deleted.")

    def edit_reading(self):
        selected = self.history_tree.selection()
        if not selected:
            messagebox.showwarning(
                "Select a reading", "Load a patient's history and select a reading first."
            )
            return

        reading_id = int(selected[0])
        cursor = self.connection.cursor()
        cursor.execute(
            "SELECT patient_id, reading_date, glucose FROM readings WHERE reading_id = ?",
            (reading_id,)
        )
        reading = cursor.fetchone()
        if reading is None:
            messagebox.showerror("Reading not found", "This reading no longer exists.")
            self.load_reading_history()
            return

        patient_id, old_date, old_glucose = reading
        dialog = tk.Toplevel(self.root)
        dialog.title("Edit glucose reading")
        dialog.configure(bg=self.colors["page"])
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        dialog.geometry("430x285")

        panel = ttk.Frame(dialog, padding=20)
        panel.pack(fill="both", expand=True)
        ttk.Label(
            panel, text=f"Edit reading #{reading_id}",
            style="Heading.TLabel"
        ).pack(anchor="w", pady=(0, 12))
        ttk.Label(panel, text=f"Patient ID: {patient_id}").pack(anchor="w", pady=(0, 10))

        ttk.Label(panel, text="Reading date (YYYY-MM-DD)").pack(anchor="w")
        date_entry = ttk.Entry(panel)
        date_entry.pack(fill="x", pady=(4, 12))
        date_entry.insert(0, old_date)

        ttk.Label(panel, text="Fasting glucose (mg/dL)").pack(anchor="w")
        glucose_entry = ttk.Entry(panel)
        glucose_entry.pack(fill="x", pady=(4, 14))
        glucose_entry.insert(0, str(old_glucose))

        def save_reading():
            new_date = date_entry.get().strip()
            glucose_text = glucose_entry.get().strip()
            try:
                datetime.strptime(new_date, "%Y-%m-%d")
            except ValueError:
                messagebox.showerror(
                    "Invalid date", "Use the date format YYYY-MM-DD.",
                    parent=dialog
                )
                return
            try:
                glucose = float(glucose_text)
                if not 1 <= glucose <= 1000:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    "Invalid glucose value",
                    "Enter a value greater than 0 and no more than 1000 mg/dL.",
                    parent=dialog
                )
                return

            self.connection.execute(
                "UPDATE readings SET reading_date = ?, glucose = ? WHERE reading_id = ?",
                (new_date, glucose, reading_id)
            )
            self.connection.commit()
            dialog.destroy()
            self.refresh_all()
            self.load_reading_history()
            self.analysis_id_entry.delete(0, "end")
            self.analysis_id_entry.insert(0, patient_id)
            self.analyse_patient()
            messagebox.showinfo("Updated", "Glucose reading has been updated.")

        buttons = ttk.Frame(panel)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
        ttk.Button(
            buttons, text="Save changes", style="Accent.TButton",
            command=save_reading
        ).pack(side="right", padx=(0, 8))

    def delete_reading(self):
        selected = self.history_tree.selection()
        if not selected:
            messagebox.showwarning(
                "Select a reading", "Load a patient's history and select a reading first."
            )
            return

        reading_id = int(selected[0])
        cursor = self.connection.cursor()
        cursor.execute(
            "SELECT patient_id, reading_date, glucose FROM readings WHERE reading_id = ?",
            (reading_id,)
        )
        reading = cursor.fetchone()
        if reading is None:
            messagebox.showerror("Reading not found", "This reading no longer exists.")
            self.load_reading_history()
            return

        patient_id, reading_date, glucose = reading
        confirmed = messagebox.askyesno(
            "Confirm reading deletion",
            f"Delete the glucose reading from {reading_date} "
            f"({glucose:.1f} mg/dL)? This action cannot be undone.",
            icon="warning"
        )
        if not confirmed:
            return

        self.connection.execute(
            "DELETE FROM readings WHERE reading_id = ?", (reading_id,)
        )
        self.connection.commit()
        self.refresh_all()
        self.load_reading_history()
        self.analysis_id_entry.delete(0, "end")
        self.analysis_id_entry.insert(0, patient_id)
        self.analyse_patient()
        messagebox.showinfo("Reading deleted", "The glucose reading was deleted.")

    def add_reading(self):
        patient_id = self.reading_patient_entry.get().strip()
        date_text = self.reading_date_entry.get().strip()
        glucose_text = self.glucose_entry.get().strip()

        if not patient_id or not date_text or not glucose_text:
            messagebox.showerror("Missing information",
                                 "Please complete all reading fields.")
            return
        try:
            datetime.strptime(date_text, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Invalid date",
                                 "Use the date format YYYY-MM-DD.")
            return
        try:
            glucose = float(glucose_text)
            if not 1 <= glucose <= 1000:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid glucose value",
                                 "Enter a numeric glucose value greater than 0 "
                                 "and no more than 1000 mg/dL.")
            return

        cursor = self.connection.cursor()
        cursor.execute("SELECT 1 FROM patients WHERE patient_id = ?",
                       (patient_id,))
        if cursor.fetchone() is None:
            messagebox.showerror("Patient not found",
                                 "Register this patient before adding readings.")
            return

        self.connection.execute(
            "INSERT INTO readings (patient_id, reading_date, glucose) "
            "VALUES (?, ?, ?)",
            (patient_id, date_text, glucose),
        )
        self.connection.commit()
        self.glucose_entry.delete(0, "end")
        self.refresh_all()
        messagebox.showinfo("Success", "Glucose reading saved.")

    # ---------- SEARCH, SORT AND DISPLAY ----------
    def fetch_patient_rows(self, search_term=""):
        cursor = self.connection.cursor()
        term = f"%{search_term}%"
        cursor.execute("""
            SELECT p.patient_id, p.full_name, p.age, p.phone, p.location,
                   p.next_review_date, COUNT(r.reading_id), AVG(r.glucose)
            FROM patients p
            LEFT JOIN readings r ON p.patient_id = r.patient_id
            WHERE p.patient_id LIKE ? OR p.full_name LIKE ?
            GROUP BY p.patient_id, p.full_name, p.age, p.phone, p.location, p.next_review_date
        """, (term, term))
        return cursor.fetchall()

    def refresh_patient_table(self, rows):
        for item in self.patient_tree.get_children():
            self.patient_tree.delete(item)
        for row_index, (patient_id, name, age, phone, location, review, count, average) in enumerate(rows):
            category = self.classify_glucose(average) if average is not None else "No readings"
            average_text = f"{average:.1f}" if average is not None else "â€”"
            self.patient_tree.insert(
                "", "end", iid=patient_id,
                values=(patient_id, name, age, phone or "â€”", location or "â€”", review or "â€”", count, average_text, category),
                tags=("even" if row_index % 2 == 0 else "odd",),
            )

    def search_patients(self):
        term = self.search_entry.get().strip()
        rows = self.fetch_patient_rows(term)
        self.refresh_patient_table(rows)
        if not rows:
            messagebox.showinfo("Search", "No matching patient was found.")

    def sort_patients(self):
        rows = self.fetch_patient_rows()
        # Patients without readings are placed after the others.
        rows.sort(key=lambda row: (
            row[7] is not None,
            row[7] if row[7] is not None else float("-inf")
        ), reverse=True)
        self.refresh_patient_table(rows)

    def on_patient_select(self, _event):
        selection = self.patient_tree.selection()
        if not selection:
            return
        patient_id = selection[0]
        self.reading_patient_entry.delete(0, "end")
        self.reading_patient_entry.insert(0, patient_id)
        self.analysis_id_entry.delete(0, "end")
        self.analysis_id_entry.insert(0, patient_id)
        self.history_id_entry.delete(0, "end")
        self.history_id_entry.insert(0, patient_id)

    def refresh_all(self):
        self.refresh_patient_table(self.fetch_patient_rows())
        self.refresh_dashboard()

    def refresh_dashboard(self):
        cursor = self.connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM patients")
        self.total_patients_var.set(str(cursor.fetchone()[0]))
        cursor.execute("SELECT COUNT(*) FROM readings")
        self.total_readings_var.set(str(cursor.fetchone()[0]))

        for item in self.high_tree.get_children():
            self.high_tree.delete(item)

        high_count = 0
        for patient in self.fetch_patient_rows():
            patient_id = patient[0]
            name = patient[1]
            average = patient[7]
            if average is None:
                continue
            category = self.classify_glucose(average)
            if average >= ELEVATED_READING_ALERT:
                high_count += 1
                analysis = self.get_patient_analysis(patient_id)
                self.high_tree.insert(
                    "", "end",
                    values=(patient_id, name, f"{average:.1f}",
                            category, analysis["trend"]),
                    tags=("even" if high_count % 2 == 0 else "odd",),
                )
        self.high_risk_var.set(str(high_count))

    # ---------- PATIENT ANALYSIS AND CHART ----------
    def load_reading_history(self):
        patient_id = self.history_id_entry.get().strip()
        if not patient_id:
            messagebox.showerror("Missing patient ID", "Enter a patient ID.")
            return

        cursor = self.connection.cursor()
        cursor.execute(
            "SELECT full_name FROM patients WHERE patient_id = ?",
            (patient_id,)
        )
        patient = cursor.fetchone()
        if patient is None:
            messagebox.showerror("Patient not found", "No patient exists with this ID.")
            return

        cursor.execute(
            "SELECT reading_id, reading_date, glucose FROM readings "
            "WHERE patient_id = ? ORDER BY reading_date, reading_id",
            (patient_id,)
        )
        rows = cursor.fetchall()

        for item in self.history_tree.get_children():
            self.history_tree.delete(item)

        for reading_id, reading_date, glucose in rows:
            self.history_tree.insert(
                "", "end", iid=str(reading_id),
                values=(reading_id, reading_date, f"{glucose:.1f}"),
                tags=("even" if len(self.history_tree.get_children()) % 2 == 0 else "odd",)
            )

        if rows:
            values = [float(row[2]) for row in rows]
            average = sum(values) / len(values)
            self.history_summary_var.set(
                f"{patient[0]} ({patient_id})  |  "
                f"{len(rows)} readings  |  Average: {average:.1f} mg/dL"
            )
        else:
            self.history_summary_var.set(
                f"{patient[0]} ({patient_id})  |  No readings recorded"
            )

    def analyse_patient(self):
        patient_id = self.analysis_id_entry.get().strip()
        self.history_id_entry.delete(0, "end")
        self.history_id_entry.insert(0, patient_id)
        if not patient_id:
            messagebox.showerror("Missing patient ID",
                                 "Enter or select a patient ID.")
            return

        cursor = self.connection.cursor()
        cursor.execute("SELECT full_name, age FROM patients WHERE patient_id = ?",
                       (patient_id,))
        patient = cursor.fetchone()
        if patient is None:
            messagebox.showerror("Patient not found",
                                 "No patient exists with this ID.")
            return

        self.profile_initials.set(
            "".join(part[0] for part in patient[0].split()[:2]).upper()
        )
        self.analysis_patient_var.set(patient[0])
        self.profile_subtitle.set(f"Patient ID: {patient_id}")
        self.info_name.set(patient[0])
        self.info_id.set(patient_id)
        self.info_age.set(str(patient[1]))

        result = self.get_patient_analysis(patient_id)
        if result is None:
            self.info_readings.set("0")
            self.info_average.set("â€”")
            self.analysis_category_var.set("No readings")
            for item in self.timeline_tree.get_children():
                self.timeline_tree.delete(item)
            self.show_analysis_text(
                "No glucose readings have been recorded for this patient yet. "
                "Use Add Reading to enter the first result."
            )
            self.current_chart_rows = []
            self.draw_chart([])
            return

        alert_text = (
            f"{len(result['high_readings'])} reading(s) at or above "
            f"{ELEVATED_READING_ALERT} mg/dL."
            if result["high_readings"] else "No reading at or above "
            f"{ELEVATED_READING_ALERT} mg/dL."
        )
        self.info_readings.set(str(len(result["values"])))
        self.info_average.set(f"{result['average']:.1f} mg/dL")
        self.analysis_category_var.set(result["category"])

        for item in self.timeline_tree.get_children():
            self.timeline_tree.delete(item)
        for reading_date, glucose in result["rows"]:
            self.timeline_tree.insert(
                "", "end",
                values=(
                    reading_date,
                    f"{glucose:.1f} mg/dL",
                    self.classify_glucose(glucose)
                )
            )

        report = (
            f"Average fasting glucose: {result['average']:.1f} mg/dL. "
            f"Overall trend: {result['trend']}. "
            f"Elevated-reading alert: {alert_text} "
            "These categories are educational screening indicators, not a diagnosis."
        )
        self.show_analysis_text(report)
        self.current_chart_rows = result["rows"]
        self.draw_chart(result["rows"])

    def show_analysis_text(self, text):
        self.analysis_text.configure(state="normal")
        self.analysis_text.delete("1.0", "end")
        self.analysis_text.insert("1.0", text)
        self.analysis_text.configure(state="disabled")

    def redraw_current_chart(self):
        if hasattr(self, "current_chart_rows"):
            self.draw_chart(self.current_chart_rows)

    def draw_chart(self, rows):
        self.chart.delete("all")
        width = max(self.chart.winfo_width(), 400)
        height = max(self.chart.winfo_height(), 180)
        left, right, top, bottom = 65, width - 25, 20, height - 45

        self.chart.create_line(left, top, left, bottom, fill="#333333")
        self.chart.create_line(left, bottom, right, bottom, fill="#333333")
        self.chart.create_text(12, top, text="mg/dL", anchor="w")
        self.chart.create_text((left + right) / 2, height - 12,
                               text="Reading date")

        if not rows:
            self.chart.create_text(width / 2, height / 2,
                                   text="No readings available\nAnalyse a patient with recorded readings to view the trend.", fill="#64748B", font=("Segoe UI", 10))
            return

        values = [float(row[1]) for row in rows]
        low = min(0, min(values) - 10)
        high = max(150, max(values) + 10)
        if high == low:
            high = low + 1

        for tick in range(0, 4):
            value = low + (high - low) * tick / 3
            y = bottom - (value - low) / (high - low) * (bottom - top)
            self.chart.create_line(left, y, right, y, fill="#e5e5e5")
            self.chart.create_text(left - 8, y, text=f"{value:.0f}",
                                   anchor="e")

        # Fasting glucose reference line for the normal-range upper boundary.
        reference_value = 100
        if low <= reference_value <= high:
            reference_y = bottom - (
                (reference_value - low) / (high - low) * (bottom - top)
            )
            self.chart.create_line(
                left, reference_y, right, reference_y,
                fill="#d97706", dash=(5, 3), width=2
            )
            self.chart.create_text(
                right - 2, reference_y - 9, text="100 mg/dL reference",
                fill="#a65300", anchor="e", font=("Segoe UI", 8, "bold")
            )

        points = []
        for index, (reading_date, glucose) in enumerate(rows):
            x = (left + right) / 2 if len(rows) == 1 else (
                left + index * (right - left) / (len(rows) - 1)
            )
            y = bottom - (float(glucose) - low) / (high - low) * (bottom - top)
            points.extend((x, y))
            self.chart.create_oval(x - 4, y - 4, x + 4, y + 4,
                                   fill="#1769aa", outline="")
            self.chart.create_text(x, bottom + 15,
                                   text=reading_date[5:], font=("Segoe UI", 8))

        if len(points) >= 4:
            self.chart.create_line(*points, fill="#1769aa", width=2)

    def export_patient_report(self):
        patient_id = self.analysis_id_entry.get().strip()
        if not patient_id:
            messagebox.showerror("Missing patient ID",
                                 "Select or analyse a patient before exporting a report.")
            return

        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT full_name, age, phone, location, next_review_date,
                   weight, bp, fbs, plbs, hba1c, height, heart_rate, bmi,
                   waist_circumference
            FROM patients WHERE patient_id = ?
        """, (patient_id,))
        patient = cursor.fetchone()
        if patient is None:
            messagebox.showerror("Patient not found", "No patient exists with this ID.")
            return

        result = self.get_patient_analysis(patient_id)

        output_path = filedialog.asksaveasfilename(
            title="Save patient report as PDF",
            defaultextension=".pdf",
            filetypes=[("PDF report", "*.pdf")],
            initialfile=f"{patient_id}_patient_report.pdf"
        )
        if not output_path:
            return

        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import mm
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

            document = SimpleDocTemplate(
                output_path, pagesize=A4,
                rightMargin=18 * mm, leftMargin=18 * mm,
                topMargin=16 * mm, bottomMargin=16 * mm
            )
            styles = getSampleStyleSheet()
            styles.add(ParagraphStyle(
                name="ClinicTitle", parent=styles["Title"],
                fontName="Helvetica-Bold", fontSize=17, leading=21,
                textColor=colors.HexColor("#263746"), alignment=0, spaceAfter=5
            ))
            styles.add(ParagraphStyle(
                name="SectionHeading", parent=styles["Heading2"],
                fontSize=11, leading=14, textColor=colors.HexColor("#263746"),
                spaceBefore=10, spaceAfter=5
            ))

            story = [
                Paragraph("Dr Kiran's Diabetes Care Patient Monitoring System", styles["ClinicTitle"]),
                Paragraph("Patient Clinical Summary", styles["Heading2"]),
                Paragraph(f"Report generated: {date.today().strftime('%d %B %Y')}", styles["Normal"]),
                Spacer(1, 8)
            ]

            def display(value, suffix=""):
                return f"{value}{suffix}" if value not in (None, "") else "â€”"

            story.append(Paragraph("Patient details", styles["SectionHeading"]))
            details = [
                ["Patient ID", patient_id, "Name", patient[0]],
                ["Age", display(patient[1], " years"), "Phone", display(patient[2])],
                ["Location", display(patient[3]), "Next review", display(patient[4])],
            ]
            details_table = Table(details, colWidths=[25*mm, 55*mm, 27*mm, 65*mm])
            details_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF0F7")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#EAF0F7")),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#263746")),
                ("TEXTCOLOR", (2, 0), (2, -1), colors.HexColor("#263746")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D7DEE8")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]))
            story.extend([details_table, Paragraph("Latest recorded clinical measurements", styles["SectionHeading"])])

            measurements = [
                ["Measurement", "Recorded value", "Measurement", "Recorded value"],
                ["Weight", display(patient[5], " kg"), "Blood pressure", display(patient[6], " mmHg")],
                ["FBS", display(patient[7], " mg/dL"), "PLBS", display(patient[8], " mg/dL")],
                ["HbA1c", display(patient[9], "%"), "Height", display(patient[10], " cm")],
                ["Heart rate", display(patient[11], " bpm"), "BMI", display(patient[12], " kg/mÂ²")],
                ["Waist circumference", display(patient[13], " cm"), "", ""],
            ]
            measure_table = Table(measurements, colWidths=[42*mm, 42*mm, 42*mm, 46*mm])
            measure_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#263746")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 1), (2, -1), colors.HexColor("#F1F5F9")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 1), (2, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D7DEE8")),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]))
            story.extend([measure_table])

            custom_rows = self.connection.execute("""
                SELECT d.field_name, d.unit, v.field_value
                FROM patient_custom_values v
                JOIN custom_field_definitions d ON d.field_id = v.field_id
                WHERE v.patient_id = ? AND v.field_value != ''
                ORDER BY d.field_name
            """, (patient_id,)).fetchall()
            if custom_rows:
                story.append(Paragraph("Additional clinical tests / measurements", styles["SectionHeading"]))
                custom_table_data = [["Field", "Recorded value", "Unit"]]
                custom_table_data.extend([[field_name, value, unit or "â€”"] for field_name, unit, value in custom_rows])
                custom_table = Table(custom_table_data, colWidths=[65*mm, 55*mm, 52*mm], repeatRows=1)
                custom_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#263746")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D7DEE8")),
                    ("PADDING", (0, 0), (-1, -1), 7),
                ]))
                story.append(custom_table)

            story.append(Paragraph("Fasting glucose summary", styles["SectionHeading"]))

            if result:
                summary = [
                    ["Number of readings", str(len(result["rows"]))],
                    ["Average fasting glucose", f"{result['average']:.1f} mg/dL"],
                    ["Average screening category", result["category"]],
                    ["Overall trend", result["trend"]],
                    ["Readings at or above 126 mg/dL", str(len(result["high_readings"]))],
                ]
                reading_rows = result["rows"]
            else:
                summary = [["Glucose history", "No readings recorded"]]
                reading_rows = []
            summary_table = Table(summary, colWidths=[75*mm, 97*mm])
            summary_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF0F7")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D7DEE8")),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]))
            story.extend([summary_table, Paragraph("Glucose reading history", styles["SectionHeading"])])

            history = [["Date", "Fasting glucose (mg/dL)", "Screening band"]]
            for reading_date, glucose in reading_rows:
                history.append([
                    reading_date, f"{float(glucose):.1f}",
                    self.classify_glucose(float(glucose))
                ])
            history_table = Table(history, repeatRows=1, colWidths=[55*mm, 60*mm, 57*mm])
            history_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#263746")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, colors.HexColor("#F5F8FC")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D7DEE8")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]))
            story.extend([history_table, Spacer(1, 10)])
            story.append(Paragraph(
                "This report is a record summary generated from data entered into the application. "
                "Clinical interpretation and treatment decisions should be made by the treating clinician.",
                styles["Italic"]
            ))
            document.build(story)
        except ImportError:
            messagebox.showerror(
                "PDF component missing",
                "PDF report generation requires ReportLab. In Thonny, open Tools â†’ Manage packages, "
                "search for reportlab, and install it before exporting."
            )
            return
        except Exception as error:
            messagebox.showerror("Export error", f"Could not create the PDF report: {error}")
            return

        messagebox.showinfo("Report exported",
                            f"Patient PDF report saved successfully:\n{output_path}")

    def close_app(self):
        self.connection.close()
        self.root.destroy()


if __name__ == "__main__":
    main_window = tk.Tk()
    app = DiabetesApp(main_window)
    main_window.mainloop()

