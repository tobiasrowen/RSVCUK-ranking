
"""
=========================================================
RSVCUK RANKING CALCULATOR
=========================================================

Purpose:
    Provide the Tkinter GUI entry point for RSVCUK sailing rankings.
    Event data and ranking logic live in ranking_data.py.

Features:
    - Add multiple sailing events.
    - Assign an event grade.
    - Add crews and their finishing positions.
    - Record each event's start and end dates.
    - Save and remove events.
    - Persist saved events in the user's application data directory.
    - Calculate points for each crew.
    - Combine points across multiple events.
    - Display a final leaderboard.

Points Formula:
    Points = E * (N - P + 1) / N

Where:
    E = Starting points for the event grade.
    N = Number of competitors in the event.
    P = Finishing position.

Points are rounded to the nearest whole number.

=========================================================
"""

import tkinter as tk
from tkinter import filedialog, ttk, messagebox
from datetime import date, datetime
import json
from pathlib import Path

from pdf_export import build_rankings_pdf
from ranking_data import (
    DuplicateEventError,
    GRADE_POINTS,
    RankingData
)
from rankings_upload import RankingsUploadError, upload_rankings_json

def auto_insert_date_separators(event):

    """Insert slashes after the day and month while a date is typed."""

    entry = event.widget
    value = entry.get()
    cursor = entry.index(tk.INSERT)
    digits_before_cursor = sum(
        character.isdigit()
        for character in value[:cursor]
    )
    digits = "".join(
        character
        for character in value
        if character in "0123456789"
    )[:8]

    # Backspace over an auto-inserted slash should also remove the prior digit.
    if (
        event.keysym == "BackSpace"
        and value == digits
        and cursor == len(value)
        and len(digits) in (2, 4)
    ):
        digits = digits[:-1]
        digits_before_cursor = len(digits)

    if len(digits) >= 4:
        formatted = f"{digits[:2]}/{digits[2:4]}/{digits[4:]}"
    elif len(digits) >= 2:
        formatted = f"{digits[:2]}/{digits[2:]}"
    else:
        formatted = digits

    if value == formatted:
        return

    entry.delete(0, tk.END)
    entry.insert(0, formatted)

    cursor_position = 0
    digits_seen = 0
    digits_before_cursor = min(digits_before_cursor, len(digits))
    while cursor_position < len(formatted) and digits_seen < digits_before_cursor:
        if formatted[cursor_position].isdigit():
            digits_seen += 1
        cursor_position += 1

    if (
        digits_before_cursor in (2, 4)
        and cursor_position < len(formatted)
        and formatted[cursor_position] == "/"
    ):
        cursor_position += 1

    entry.icursor(cursor_position)


# ========================================================
# MAIN APPLICATION CLASS
# ========================================================

class RankingCalculator:

    def __init__(self, root):

        """
        Initialise the application.

        This function creates the main window, sets up
        the data storage and builds the graphical interface.
        """

        self.root = root

        # Window settings
        self.root.title("RSVCUK Ranking Calculator")
        self.root.configure(bg="#edf1f5")

        # ------------------------------------------------
        # DATA STORAGE
        # ------------------------------------------------

        self.data = RankingData()
        self._theme_mode = "system"
        self._ttk_style = ttk.Style(root)
        self._original_ttk_theme = self._ttk_style.theme_use()

        # ------------------------------------------------
        # WINDOW SIZE
        # ------------------------------------------------

        # Find the available screen dimensions.
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()

        # Set the window size to fit the screen.
        width = min(1100, screen_w - 40)
        height = min(750, screen_h - 80)

        self.root.geometry(
            f"{width}x{height}+0+0"
        )

        # Set a minimum window size.
        self.root.minsize(
            min(650, screen_w),
            min(450, screen_h)
        )

        # ------------------------------------------------
        # MAIN WINDOW GRID
        # ------------------------------------------------

        # Allow the main content to expand with the window.
        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(1, weight=1)
        root.grid_rowconfigure(2, weight=0)

        # Build the graphical interface.
        self.create_header()
        self.create_main_layout()
        self.create_status_bar()
        self.refresh_saved_events()
        self.root.bind("<Control-z>", lambda event: self.undo())
        self.root.bind("<Control-Shift-Z>", lambda event: self.redo())
        self.root.bind("<Control-f>", lambda event: self.event_search.focus_set())
        self.root.bind("<F1>", lambda event: self.show_help())
        self.root.bind_all("<Map>", self._apply_theme_on_map, add="+")

    @property
    def events(self):
        return self.data.events

    @property
    def current_crews(self):
        return self.data.current_crews


    def refresh_saved_events(self, query=None):

        """Refresh the saved events table from the database records."""

        self.event_table.delete(*self.event_table.get_children())
        if query is None and hasattr(self, "event_search"):
            query = self.event_search.get().strip().casefold()
        else:
            query = (query or "").strip().casefold()

        for event in self.events:
            searchable = " ".join((
                event["name"],
                event["grade"],
                event.get("start_date", ""),
                event.get("end_date", ""),
                " ".join(crew["crew"] for crew in event["crews"])
            )).casefold()
            if query and query not in searchable:
                continue
            self.event_table.insert(
                "",
                "end",
                values=(
                    event["name"],
                    event["grade"].split(" - ")[0],
                    event.get("start_date") or "N/A",
                    event.get("end_date") or "N/A",
                    len(event["crews"])
                )
            )


    # ====================================================
    # 3. CREATE APPLICATION HEADER
    # ====================================================

    def create_header(self):

        """
        Creates the title and subtitle at the top
        of the application.
        """

        header = tk.Frame(
            self.root,
            bg="#16365c",
            pady=12
        )

        header.grid(
            row=0,
            column=0,
            sticky="ew"
        )

        # Main application title.
        tk.Label(
            header,
            text="RS Venture Connect UK RANKING CALCULATOR",
            font=("Arial", 21, "bold"),
            fg="white",
            bg="#16365c"
        ).pack()

        # Application subtitle.
        tk.Label(
            header,
            text="World Sailing Ranking Points System",
            font=("Arial", 10),
            fg="#dce6f1",
            bg="#16365c"
        ).pack()

        tools = tk.Frame(header, bg="#16365c")
        tools.pack(side="right", padx=14, pady=4)
        for text, command in (
            ("Undo", self.undo),
            ("Redo", self.redo),
            ("Tools", self.show_tools_menu),
            ("Dark Mode", self.toggle_dark_mode),
            ("Help", self.show_help)
        ):
            tk.Button(
                tools,
                text=text,
                command=command,
                bg="white",
                fg="#16365c",
                padx=8
            ).pack(side="left", padx=(0, 5))

    def create_status_bar(self):
        """Create a persistent status line with keyboard-friendly controls."""

        self.status_label = tk.Label(
            self.root,
            text="Ready",
            anchor="w",
            bg="#dfe7ee",
            fg="#16365c",
            padx=10,
            pady=4
        )
        self.status_label.grid(row=2, column=0, sticky="ew")

    def set_status(self, message):
        if hasattr(self, "status_label"):
            self.status_label.configure(text=message)

    def show_tools_menu(self):
        """Open the feature tools menu."""

        window = tk.Toplevel(self.root)
        window.title("Ranking Tools")
        window.transient(self.root)
        window.configure(bg="#edf1f5")
        window.geometry("390x520")
        window.resizable(False, False)

        tk.Label(
            window,
            text="Ranking Tools",
            font=("Arial", 16, "bold"),
            bg="#16365c",
            fg="white",
            pady=10
        ).pack(fill="x")

        tools = (
            ("Event Calendar", self.show_event_calendar),
            ("Crew Profiles", self.show_crew_profiles),
            ("Ranking Chart", self.show_ranking_chart),
            ("Configure Grade Points", self.show_grade_settings),
            ("Check Data Integrity", self.show_integrity_check),
            ("Backup Database", self.backup_database),
            ("Restore Database", self.restore_database),
            ("System Theme", self.use_system_theme),
            ("High Contrast Mode", self.toggle_high_contrast),
        )
        container = tk.Frame(window, bg="#edf1f5", padx=24, pady=14)
        container.pack(fill="both", expand=True)
        for text, command in tools:
            tk.Button(
                container,
                text=text,
                command=lambda c=command, w=window: (w.destroy(), c()),
                bg="white",
                fg="#16365c",
                font=("Arial", 11),
                pady=7
            ).pack(fill="x", pady=4)

        tk.Button(
            window,
            text="Close",
            command=window.destroy
        ).pack(pady=(0, 12))

    def show_duplicate_event_dialog(self, candidate, matches, parent=None):
        """Ask how to resolve a potential duplicate event."""

        window = tk.Toplevel(parent or self.root)
        window.title("Potential Duplicate Event")
        window.transient(parent or self.root)
        window.configure(bg="#edf1f5")
        window.resizable(False, False)

        tk.Label(
            window,
            text="Possible duplicate event found",
            font=("Arial", 15, "bold"),
            bg="#16365c",
            fg="white",
            pady=10
        ).pack(fill="x")

        body = tk.Frame(window, padx=18, pady=14, bg="#edf1f5")
        body.pack(fill="both", expand=True)

        incoming_dates = (
            f"{candidate.get('start_date') or 'Undated'} to "
            f"{candidate.get('end_date') or 'Undated'}"
        )
        tk.Label(
            body,
            text=(
                f"Incoming event: {candidate['name']}\n"
                f"{candidate['grade']}  |  {incoming_dates}\n"
                f"{len(candidate['crews'])} crew result(s)"
            ),
            justify="left",
            anchor="w",
            bg="#edf1f5"
        ).pack(fill="x", pady=(0, 10))

        tk.Label(
            body,
            text="Matches:",
            font=("Arial", 10, "bold"),
            bg="#edf1f5"
        ).pack(anchor="w")
        match_choice = ttk.Combobox(
            body,
            state="readonly",
            width=58
        )
        match_choice["values"] = tuple(
            f"{match['event']['name']} - {'; '.join(match['reasons'])}"
            for match in matches
        )
        match_choice.current(0)
        match_choice.pack(fill="x", pady=(4, 10))

        resolution = {"action": None}

        def choose(action):
            selected_index = match_choice.current()
            if selected_index < 0:
                selected_index = 0
            resolution["action"] = action
            resolution["duplicate_event"] = matches[selected_index]["event"]
            window.destroy()

        actions = tk.Frame(body, bg="#edf1f5")
        actions.pack(fill="x", pady=(4, 0))
        tk.Button(
            actions,
            text="Keep Both",
            command=lambda: choose("keep"),
            bg="#2471a3",
            fg="white",
            width=12
        ).pack(side="left", padx=(0, 5))
        tk.Button(
            actions,
            text="Merge",
            command=lambda: choose("merge"),
            width=12
        ).pack(side="left", padx=5)
        tk.Button(
            actions,
            text="Replace",
            command=lambda: choose("replace"),
            width=12
        ).pack(side="left", padx=5)
        tk.Button(
            actions,
            text="Cancel",
            command=lambda: choose("cancel"),
            width=12
        ).pack(side="right")

        window.geometry("620x260")
        window.grab_set()
        window.wait_window()
        return resolution

    def undo(self, event=None):
        if self.data.undo():
            self.refresh_saved_events()
            self.refresh_crews()
            self.set_status("Undid saved event change.")
        else:
            self.set_status("Nothing to undo.")
        return "break"

    def redo(self, event=None):
        if self.data.redo():
            self.refresh_saved_events()
            self.refresh_crews()
            self.set_status("Redid saved event change.")
        else:
            self.set_status("Nothing to redo.")
        return "break"

    def toggle_high_contrast(self):
        """Toggle the high-contrast palette across the application."""

        if self._theme_mode == "high_contrast":
            self._theme_mode = "system"
            self.set_status("Standard contrast enabled.")
        else:
            self._theme_mode = "high_contrast"
            self.set_status("High contrast enabled.")
        self._apply_color_theme()

    def toggle_dark_mode(self):
        """Toggle the dark color theme across the application's windows."""

        if self._theme_mode == "dark":
            self._theme_mode = "system"
            self.set_status("System theme enabled.")
        else:
            self._theme_mode = "dark"
            self.set_status("Dark mode enabled.")
        self._apply_color_theme()

    def use_system_theme(self):
        """Restore the platform's default Tk theme and original widget colors."""

        self._theme_mode = "system"
        self._apply_color_theme()
        self.set_status("System theme enabled.")

    def _apply_theme_on_map(self, event):
        """Theme widgets as they appear, including dialogs opened later."""

        if self._theme_mode != "system":
            self._apply_color_theme(event.widget)

    def _apply_color_theme(self, widget=None):
        """Apply the selected palette while retaining each widget's original colors."""

        dark = self._theme_mode == "dark"
        high_contrast = self._theme_mode == "high_contrast"
        if dark or high_contrast:
            if "clam" in self._ttk_style.theme_names():
                self._ttk_style.theme_use("clam")
            self._configure_dark_ttk_styles(high_contrast)
        else:
            self._ttk_style.theme_use(self._original_ttk_theme)

        if widget is None:
            widget = self.root
        self._apply_color_theme_to_widget(widget, dark, high_contrast)

    def _apply_color_theme_to_widget(self, widget, dark, high_contrast):
        """Set colors from the original widget palette, not its previous theme."""

        if isinstance(widget, ttk.Widget):
            if not hasattr(widget, "_ranking_original_style"):
                widget._ranking_original_style = widget.cget("style")
            if dark or high_contrast:
                widget_class = widget.winfo_class()
                if widget_class in {
                    "TButton", "TCheckbutton", "TCombobox", "TEntry",
                    "TFrame", "TLabel", "TScrollbar", "Treeview"
                }:
                    widget.configure(style=f"Dark.{widget_class}")
            else:
                widget.configure(style=widget._ranking_original_style)
        else:
            color_options = (
                "background", "foreground", "activebackground",
                "activeforeground", "disabledforeground", "highlightbackground",
                "highlightcolor", "insertbackground", "selectbackground",
                "selectforeground"
            )
            if not hasattr(widget, "_ranking_original_colors"):
                original_colors = {}
                for option in color_options:
                    try:
                        original_colors[option] = widget.cget(option)
                    except tk.TclError:
                        continue
                widget._ranking_original_colors = original_colors

            for option, original_color in widget._ranking_original_colors.items():
                color = self._theme_color(option, original_color, dark, high_contrast)
                try:
                    widget.configure(**{option: color})
                except tk.TclError:
                    continue

        for child in widget.winfo_children():
            self._apply_color_theme_to_widget(child, dark, high_contrast)

    def _theme_color(self, option, original_color, dark, high_contrast):
        if high_contrast:
            if option == "selectbackground":
                return "white"
            if option == "selectforeground":
                return "black"
            return "black" if "background" in option else "white"

        if not dark:
            return original_color

        if option == "selectbackground":
            return "#33495b"
        if option == "selectforeground":
            return "#e2e4e6"

        normalized = original_color.lower()
        if "background" in option:
            return {
                "#edf1f5": "#111214",
                "#dfe7ee": "#191b1e",
                "white": "#34373b",
                "#16365c": "#0b1c2b",
                "#2471a3": "#16405c",
                "#218838": "#164625",
                "#c0392b": "#63231f",
                "black": "#000000"
            }.get(normalized, original_color)
        return {
            "#16365c": "#c9cdd1",
            "#555555": "#aeb4bb",
            "#dce6f1": "#b7c0c8",
            "white": "#c9cdd1",
            "#ffffff": "#c9cdd1",
            "black": "#c9cdd1"
        }.get(normalized, original_color)

    def _configure_dark_ttk_styles(self, high_contrast):
        """Configure ttk styles used by the app while a dark palette is active."""

        background = "black" if high_contrast else "#111214"
        foreground = "white" if high_contrast else "#c9cdd1"
        field_background = "black" if high_contrast else "#34373b"
        button_background = "black" if high_contrast else "#24272b"
        selected_background = "white" if high_contrast else "#33495b"
        selected_foreground = "black" if high_contrast else "#e2e4e6"

        style = self._ttk_style
        style.configure("Dark.TFrame", background=background)
        style.configure(
            "Dark.TLabel",
            background=background,
            foreground=foreground
        )
        style.configure(
            "Dark.TButton",
            background=button_background,
            foreground=foreground
        )
        style.map(
            "Dark.TButton",
            background=[("active", selected_background), ("pressed", selected_background)],
            foreground=[("disabled", "#888888")]
        )
        style.configure(
            "Dark.TEntry",
            fieldbackground=field_background,
            foreground=foreground,
            insertcolor=foreground
        )
        style.configure(
            "Dark.TCombobox",
            fieldbackground=field_background,
            background=button_background,
            foreground=foreground,
            arrowcolor=foreground
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", field_background)],
            foreground=[("readonly", foreground)]
        )
        style.configure(
            "Dark.Treeview",
            background=field_background,
            fieldbackground=field_background,
            foreground=foreground
        )
        style.map(
            "Dark.Treeview",
            background=[("selected", selected_background)],
            foreground=[("selected", selected_foreground)]
        )
        style.configure(
            "Dark.Treeview.Heading",
            background=button_background,
            foreground=foreground
        )
        style.configure("Dark.TScrollbar", background=button_background)


    def show_help(self):

        """Display help for event entry, ranking, imports, and exports."""

        window = tk.Toplevel(self.root)
        window.title("RSVCUK Ranking Calculator Help")
        window.transient(self.root)
        window.configure(bg="#edf1f5")

        screen_width = window.winfo_screenwidth()
        screen_height = window.winfo_screenheight()
        window.geometry(
            f"{min(760, screen_width - 40)}x{min(620, screen_height - 60)}"
        )
        window.minsize(min(520, screen_width), min(400, screen_height))

        tk.Label(
            window,
            text="Using the Ranking Calculator",
            font=("Arial", 17, "bold"),
            bg="#16365c",
            fg="white",
            pady=12
        ).pack(fill="x")

        content = tk.Frame(window, padx=12, pady=12)
        content.pack(fill="both", expand=True)
        text = tk.Text(
            content,
            wrap="word",
            font=("Arial", 10),
            padx=12,
            pady=10,
            relief="flat"
        )
        scrollbar = ttk.Scrollbar(
            content,
            orient="vertical",
            command=text.yview
        )
        text.configure(yscrollcommand=scrollbar.set)
        text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        text.tag_configure(
            "heading",
            font=("Arial", 11, "bold"),
            foreground="#16365c",
            spacing1=8
        )

        sections = (
            (
                "1. Add an event",
                "Enter the event name, select its grade, and enter the start and "
                "end dates as DD/MM/YYYY. Add each crew with its finishing place, "
                "then select Save Event. Places must be unique and run from 1 to "
                "the number of crews. Saved events are stored locally on this "
                "computer."
            ),
            (
                "2. Edit or remove results",
                "Select a saved event to view or edit its event details and crew "
                "results. Use Remove Selected Event to delete saved events."
            ),
            (
                "3. Import results",
                "The standard event CSV import expects one row per crew with these "
                "columns: event_name, grade, start_date, end_date, crew, position. "
                "Sailwave import is for final series standings CSV files; you will "
                "be asked to enter the event name, grade, and dates. It does not "
                "read .blw files or combine raw multi-race results."
            ),
            (
                "4. How rankings are calculated",
                "Calculate Rankings uses events whose end dates fall within the "
                "latest 24 months, including the cutoff date and today. Grade 1 "
                "(Nationals) is worth 200 points, Grade 2 (Open Meeting) 100, and "
                "Grade 3 (Other) 50. For each event, points are calculated as "
                "E * (N - P + 1) / N and rounded to the nearest whole number. "
                "Here, E is the grade value, N is the number of crews, and P is "
                "the finishing place. Event points are added across the period."
            ),
            (
                "5. Equal-point tie-breaks",
                "When crews have equal total points, the newest event is compared "
                "first, then earlier events. A crew entered in the newer event "
                "takes precedence over one that was not; if both entered the same "
                "event, the better finishing place takes precedence. Any tie still "
                "unresolved shares the same rank."
            ),
            (
                "6. Preview and export",
                "After calculating, the leaderboard is the preview of the current "
                "ranking. From that window you can view a crew's score breakdown "
                "or export a PDF, CSV, or JSON file. Upload Rankings to Website "
                "sends the same versioned JSON document to a configurable HTTP(S) "
                "API using POST, PUT, or PATCH. Enter any required authentication "
                "or other headers as a JSON object; these values are not saved. "
                "This works with websites whose API accepts this JSON format. "
                "A website that requires a different payload or a special upload "
                "flow needs a site-specific adapter."
            ),
            (
                "7. Appearance",
                "By default, the calculator uses the platform's Tk widget theme "
                "and its standard color palette. Open Tools to select Dark Mode "
                "or High Contrast Mode. Select System Theme to restore the default "
                "appearance."
            )
        )
        for heading, description in sections:
            text.insert("end", f"{heading}\n", "heading")
            text.insert("end", f"{description}\n\n")
        text.configure(state="disabled")

        tk.Button(
            window,
            text="Close",
            command=window.destroy,
            bg="#16365c",
            fg="white",
            padx=12,
            pady=6
        ).pack(pady=(0, 12))


    # ====================================================
    # 4. CREATE MAIN APPLICATION LAYOUT
    # ====================================================

    def create_main_layout(self):

        """
        Creates the main application layout.

        The interface is split into two columns:

        LEFT:
            Event details and crew entry.

        RIGHT:
            Saved events and ranking controls.

        This layout reduces the need for scrolling.
        """

        content = tk.Frame(
            self.root,
            bg="#edf1f5",
            padx=12,
            pady=12
        )

        content.grid(
            row=1,
            column=0,
            sticky="nsew"
        )

        # Make both columns expand equally.
        content.grid_columnconfigure(0, weight=1)
        content.grid_columnconfigure(1, weight=1)

        content.grid_rowconfigure(1, weight=1)

        # ------------------------------------------------
        # LEFT COLUMN
        # ------------------------------------------------

        left = tk.Frame(
            content,
            bg="#edf1f5"
        )

        left.grid(
            row=0,
            column=0,
            rowspan=2,
            sticky="nsew",
            padx=6
        )

        left.grid_columnconfigure(0, weight=1)

        # Create the event and crew input sections.
        self.create_event_details(left)
        self.create_crew_section(left)

        # ------------------------------------------------
        # RIGHT COLUMN
        # ------------------------------------------------

        right = tk.Frame(
            content,
            bg="#edf1f5"
        )

        right.grid(
            row=0,
            column=1,
            sticky="nsew",
            padx=6
        )

        right.grid_columnconfigure(0, weight=1)

        # Create saved events and ranking controls.
        self.create_saved_events(right)
        self.create_ranking_controls(right)


    # ====================================================
    # 5. EVENT DETAILS SECTION
    # ====================================================

    def create_event_details(self, parent):

        """
        Creates the event information input section.

        The event name and grade are entered once,
        regardless of how many crews participate.
        """

        event_frame = tk.LabelFrame(
            parent,
            text="Event Details",
            font=("Arial", 11, "bold"),
            bg="white",
            padx=12,
            pady=10
        )

        event_frame.pack(
            fill="x",
            pady=6
        )

        # Event name label.
        tk.Label(
            event_frame,
            text="Event Name",
            bg="white"
        ).grid(
            row=0,
            column=0,
            sticky="w",
            pady=5
        )

        # Event name input.
        self.event_name = tk.Entry(
            event_frame,
            font=("Arial", 11)
        )

        self.event_name.grid(
            row=0,
            column=1,
            sticky="ew",
            padx=8
        )

        # Event grade label.
        tk.Label(
            event_frame,
            text="Event Grade",
            bg="white"
        ).grid(
            row=1,
            column=0,
            sticky="w",
            pady=5
        )

        # Dropdown for selecting event grade.
        self.event_grade = ttk.Combobox(
            event_frame,
            values=list(GRADE_POINTS.keys()),
            state="readonly"
        )

        self.event_grade.current(0)

        self.event_grade.grid(
            row=1,
            column=1,
            sticky="ew",
            padx=8
        )

        tk.Label(
            event_frame,
            text="Start Date (DD/MM/YYYY)",
            bg="white"
        ).grid(
            row=2,
            column=0,
            sticky="w",
            pady=5
        )

        self.event_start_date = tk.Entry(
            event_frame,
            font=("Arial", 11)
        )
        self.event_start_date.bind(
            "<KeyRelease>",
            auto_insert_date_separators
        )
        self.event_start_date.grid(
            row=2,
            column=1,
            sticky="ew",
            padx=8
        )

        tk.Label(
            event_frame,
            text="End Date (DD/MM/YYYY)",
            bg="white"
        ).grid(
            row=3,
            column=0,
            sticky="w",
            pady=5
        )

        self.event_end_date = tk.Entry(
            event_frame,
            font=("Arial", 11)
        )
        self.event_end_date.bind(
            "<KeyRelease>",
            auto_insert_date_separators
        )
        self.event_end_date.grid(
            row=3,
            column=1,
            sticky="ew",
            padx=8
        )

        # Allow the input column to expand.
        event_frame.grid_columnconfigure(
            1,
            weight=1
        )


    # ====================================================
    # 6. CREW ENTRY SECTION
    # ====================================================

    def create_crew_section(self, parent):

        """
        Creates the section where crews and positions
        are entered for the current event.

        Crews are stored temporarily until Save Event
        is pressed.
        """

        crew_frame = tk.LabelFrame(
            parent,
            text="Crew Results",
            font=("Arial", 11, "bold"),
            bg="white",
            padx=12,
            pady=10
        )

        crew_frame.pack(
            fill="both",
            expand=True,
            pady=6
        )

        crew_frame.grid_columnconfigure(0, weight=1)
        crew_frame.grid_rowconfigure(3, weight=1)

        # Input headings.
        tk.Label(
            crew_frame,
            text="Crew Name",
            bg="white"
        ).grid(row=0, column=0, sticky="w")

        tk.Label(
            crew_frame,
            text="Position",
            bg="white"
        ).grid(row=0, column=1, sticky="w")

        # Crew name input.
        self.crew_name = tk.Entry(crew_frame)

        self.crew_name.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=(0, 5),
            pady=5
        )

        # Finishing position input.
        self.position = tk.Entry(
            crew_frame,
            width=8
        )

        self.position.grid(
            row=1,
            column=1,
            padx=5
        )

        # Button to add a crew.
        tk.Button(
            crew_frame,
            text="Add Crew",
            command=self.add_crew,
            bg="#2471a3",
            fg="white"
        ).grid(
            row=1,
            column=2,
            padx=5
        )

        # ------------------------------------------------
        # CREW RESULTS TABLE
        # ------------------------------------------------

        self.crew_table = ttk.Treeview(
            crew_frame,
            columns=("crew", "position"),
            show="headings",
            height=7
        )

        self.crew_table.heading(
            "crew",
            text="Crew Name"
        )

        self.crew_table.heading(
            "position",
            text="Position"
        )

        self.crew_table.column(
            "crew",
            width=180
        )

        self.crew_table.column(
            "position",
            width=80
        )

        self.crew_table.grid(
            row=3,
            column=0,
            columnspan=3,
            sticky="nsew",
            pady=8
        )

        # Remove crew button.
        tk.Button(
            crew_frame,
            text="Remove Selected Crew",
            command=self.remove_crew,
            bg="#c0392b",
            fg="white"
        ).grid(
            row=4,
            column=0,
            columnspan=3,
            pady=5
        )

        # Save event button.
        tk.Button(
            crew_frame,
            text="SAVE EVENT",
            command=self.save_event,
            bg="#218838",
            fg="white",
            font=("Arial", 11, "bold"),
            pady=7
        ).grid(
            row=5,
            column=0,
            columnspan=3,
            sticky="ew",
            pady=5
        )


    # ====================================================
    # 7. SAVED EVENTS SECTION
    # ====================================================

    def create_saved_events(self, parent):

        """
        Creates the table showing all events which
        have been successfully saved.
        """

        saved_frame = tk.LabelFrame(
            parent,
            text="Saved Events",
            font=("Arial", 11, "bold"),
            bg="white",
            padx=10,
            pady=10
        )

        saved_frame.pack(
            fill="both",
            expand=True,
            pady=6
        )

        search_frame = tk.Frame(saved_frame, bg="white")
        search_frame.pack(fill="x", pady=(0, 6))
        tk.Label(
            search_frame,
            text="Search:",
            bg="white"
        ).pack(side="left", padx=(0, 6))
        self.event_search = tk.Entry(search_frame)
        self.event_search.pack(side="left", fill="x", expand=True)
        self.event_search.bind(
            "<KeyRelease>",
            lambda event: self.refresh_saved_events()
        )

        # Table displaying saved event information.
        self.event_table = ttk.Treeview(
            saved_frame,
            columns=("event", "grade", "start_date", "end_date", "crews"),
            show="headings",
            height=8
        )

        self.event_table.heading(
            "event",
            text="Event"
        )

        self.event_table.heading(
            "grade",
            text="Grade"
        )

        self.event_table.heading(
            "start_date",
            text="Start Date"
        )

        self.event_table.heading(
            "end_date",
            text="End Date"
        )

        self.event_table.heading(
            "crews",
            text="Crews"
        )

        self.event_table.column(
            "event",
            width=125
        )

        self.event_table.column(
            "grade",
            width=60
        )

        self.event_table.column(
            "start_date",
            width=95
        )

        self.event_table.column(
            "end_date",
            width=95
        )

        self.event_table.column(
            "crews",
            width=45
        )

        self.event_table.pack(
            fill="both",
            expand=True
        )
        self.event_table.bind("<Double-1>", self.edit_event)

        # Open the selected event to review or correct its results.
        tk.Button(
            parent,
            text="View / Edit Selected Event",
            command=self.edit_event,
            bg="#2471a3",
            fg="white"
        ).pack(
            fill="x",
            pady=5
        )

        # Button to remove a saved event.
        tk.Button(
            parent,
            text="Remove Selected Event",
            command=self.remove_event,
            bg="#c0392b",
            fg="white"
        ).pack(
            fill="x",
            pady=5
        )

        tk.Button(
            parent,
            text="Import Event Results from CSV",
            command=self.import_events_csv
        ).pack(fill="x", pady=5)

        tk.Button(
            parent,
            text="Import Sailwave Results CSV",
            command=self.import_sailwave_results_csv
        ).pack(fill="x", pady=5)

        tk.Button(
            parent,
            text="Export Saved Event Results as CSV",
            command=self.export_events_csv
        ).pack(fill="x", pady=5)


    # ====================================================
    # 8. RANKING CONTROLS
    # ====================================================

    def create_ranking_controls(self, parent):

        """
        Creates the main Calculate Rankings button
        and displays the points formula.
        """

        tk.Button(
            parent,
            text="CALCULATE RANKINGS",
            command=self.calculate,
            bg="#16365c",
            fg="white",
            font=("Arial", 14, "bold"),
            pady=15
        ).pack(
            fill="x",
            pady=12
        )

        # Display the formula used by the application.
        tk.Label(
            parent,
            text="Points = E * (N - P + 1) / N",
            font=("Arial", 10, "italic"),
            bg="#edf1f5",
            fg="#555555"
        ).pack(pady=5)

        tk.Label(
            parent,
            text="Points rounded to nearest whole number",
            font=("Arial", 9),
            bg="#edf1f5",
            fg="#555555"
        ).pack(pady=3)


    # ====================================================
    # 9. ADD A CREW
    # ====================================================

    def add_crew(self):

        """
        Reads the crew name and finishing position.

        Checks that the information is valid before
        adding the crew to the current event.
        """

        try:
            insertion_index, crew_result = self.data.add_current_crew(
                self.crew_name.get(),
                self.position.get()
            )
        except ValueError as error:
            messagebox.showerror(
                "Error",
                str(error)
            )
            return

        self.crew_table.insert(
            "",
            insertion_index,
            values=(crew_result["crew"], crew_result["position"])
        )
        selected = self.crew_table.selection()
        if selected:
            self.crew_table.selection_remove(*selected)

        # Clear the input boxes for the next crew.
        self.crew_name.delete(0, tk.END)
        self.position.delete(0, tk.END)

        # Return focus to the crew name field.
        self.crew_name.focus()


    # ====================================================
    # 10. REFRESH CREW TABLE
    # ====================================================

    def refresh_crews(self):

        """
        Refreshes the current crew table.

        Crews are displayed in finishing-position order.
        """

        # Remove all existing rows.
        self.crew_table.delete(*self.crew_table.get_children())

        # Insert the updated crew information.
        for crew in self.current_crews:

            self.crew_table.insert(
                "",
                "end",
                values=(
                    crew["crew"],
                    crew["position"]
                )
            )


    # ====================================================
    # 11. REMOVE A CREW
    # ====================================================

    def remove_crew(self):

        """
        Removes a selected crew from the current event.
        """

        selected = self.crew_table.selection()

        if not selected:

            messagebox.showwarning(
                "Error",
                "Select a crew first."
            )

            return

        removed_names = {
            self.crew_table.item(item, "values")[0]
            for item in selected
        }
        self.data.remove_current_crews(removed_names)
        self.crew_table.delete(*selected)


    # ====================================================
    # 12. SAVE AN EVENT
    # ====================================================

    def save_event(self):

        """
        Saves the current event and its crews.

        Before saving, the application checks that:
            - An event name has been entered.
            - A valid start date and end date have been entered.
            - At least one crew has been added.
            - The event name is not already saved.
            - Every finishing position is unique.
            - Positions run from 1 to the crew count.
        """

        name = self.event_name.get().strip()
        grade = self.event_grade.get()
        start_date = self.event_start_date.get().strip()
        end_date = self.event_end_date.get().strip()

        try:
            self.data.save_current_event(
                name,
                grade,
                start_date,
                end_date
            )
        except DuplicateEventError as error:
            resolution = self.show_duplicate_event_dialog(
                error.candidate,
                error.matches,
                parent=self.root
            )
            action = resolution["action"]
            if action == "cancel":
                return
            try:
                saved_event = self.data.save_current_event(
                    name,
                    grade,
                    start_date,
                    end_date,
                    duplicate_action=action,
                    duplicate_event=resolution.get("duplicate_event")
                )
            except (DuplicateEventError, ValueError) as resolution_error:
                messagebox.showerror(
                    "Duplicate Event",
                    str(resolution_error),
                    parent=self.root
                )
                return
            except OSError as resolution_error:
                messagebox.showerror(
                    "Database Error",
                    f"Could not save the ranking database:\n{resolution_error}",
                    parent=self.root
                )
                return

            self.refresh_saved_events()
            self.refresh_crews()
            self.event_name.delete(0, tk.END)
            self.event_grade.current(0)
            self.event_start_date.delete(0, tk.END)
            self.event_end_date.delete(0, tk.END)
            messagebox.showinfo(
                "Event Saved",
                f"{saved_event['name']} saved successfully.",
                parent=self.root
            )
            return
        except ValueError as error:
            messagebox.showerror(
                "Invalid Event",
                str(error)
            )
            return
        except OSError as error:
            messagebox.showerror(
                "Database Error",
                f"Could not save the ranking database:\n{error}"
            )
            return

        self.refresh_saved_events()
        self.refresh_crews()

        # Reset the event input fields.
        self.event_name.delete(0, tk.END)
        self.event_grade.current(0)
        self.event_start_date.delete(0, tk.END)
        self.event_end_date.delete(0, tk.END)

        messagebox.showinfo(
            "Saved",
            f"{name} saved successfully."
        )


    # ====================================================
    # 13. REMOVE A SAVED EVENT
    # ====================================================

    def edit_event(self, event=None):

        """Open an editor for a saved event and its crew results."""

        if event is not None:
            clicked_item = self.event_table.identify_row(event.y)
            if not clicked_item:
                return
            self.event_table.selection_set(clicked_item)
            self.event_table.focus(clicked_item)

        selected = self.event_table.selection()
        if len(selected) != 1:
            messagebox.showwarning(
                "Select Event",
                "Select one event to view or edit."
            )
            return

        selected_name = self.event_table.item(selected[0], "values")[0]
        event = self.data.get_event(selected_name)
        if event is None:
            messagebox.showerror(
                "Event Not Found",
                "The selected event could not be found."
            )
            return

        editor = tk.Toplevel(self.root)
        editor.title(f"View / Edit Event: {event['name']}")
        editor.transient(self.root)
        editor.geometry("680x620")
        editor.minsize(550, 500)

        details = tk.LabelFrame(
            editor,
            text="Event Details",
            padx=10,
            pady=8
        )
        details.pack(fill="x", padx=12, pady=(12, 6))
        details.grid_columnconfigure(1, weight=1)

        tk.Label(details, text="Event Name").grid(
            row=0, column=0, sticky="w", pady=4
        )
        name_entry = tk.Entry(details)
        name_entry.grid(row=0, column=1, sticky="ew", padx=8, pady=4)
        name_entry.insert(0, event["name"])

        tk.Label(details, text="Event Grade").grid(
            row=1, column=0, sticky="w", pady=4
        )
        grade_choice = ttk.Combobox(
            details,
            values=list(GRADE_POINTS.keys()),
            state="readonly"
        )
        grade_choice.set(event["grade"])
        grade_choice.grid(row=1, column=1, sticky="ew", padx=8, pady=4)

        tk.Label(details, text="Start Date (DD/MM/YYYY)").grid(
            row=2, column=0, sticky="w", pady=4
        )
        start_date_entry = tk.Entry(details)
        start_date_entry.bind("<KeyRelease>", auto_insert_date_separators)
        start_date_entry.grid(row=2, column=1, sticky="ew", padx=8, pady=4)
        start_date_entry.insert(0, event.get("start_date", ""))

        tk.Label(details, text="End Date (DD/MM/YYYY)").grid(
            row=3, column=0, sticky="w", pady=4
        )
        end_date_entry = tk.Entry(details)
        end_date_entry.bind("<KeyRelease>", auto_insert_date_separators)
        end_date_entry.grid(row=3, column=1, sticky="ew", padx=8, pady=4)
        end_date_entry.insert(0, event.get("end_date", ""))

        results_frame = tk.LabelFrame(
            editor,
            text="Crew Results",
            padx=10,
            pady=8
        )
        results_frame.pack(fill="both", expand=True, padx=12, pady=6)
        results_frame.grid_columnconfigure(0, weight=1)
        results_frame.grid_rowconfigure(0, weight=1)

        result_table = ttk.Treeview(
            results_frame,
            columns=("crew", "position"),
            show="headings",
            selectmode="extended"
        )
        result_table.heading("crew", text="Crew Name")
        result_table.heading("position", text="Position")
        result_table.column("crew", width=360)
        result_table.column("position", width=100, anchor="center")
        result_table.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(
            results_frame,
            orient="vertical",
            command=result_table.yview
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        result_table.configure(yscrollcommand=scrollbar.set)

        draft_crews = self.data.copy_event_crews(event)

        def refresh_results():
            result_table.delete(*result_table.get_children())

            for crew in draft_crews:
                result_table.insert(
                    "",
                    "end",
                    values=(crew["crew"], crew["position"])
                )

        input_frame = tk.Frame(editor, padx=12, pady=5)
        input_frame.pack(fill="x")
        input_frame.grid_columnconfigure(0, weight=1)

        tk.Label(input_frame, text="Crew Name").grid(
            row=0, column=0, sticky="w"
        )
        tk.Label(input_frame, text="Position").grid(
            row=0, column=1, sticky="w", padx=8
        )
        crew_entry = tk.Entry(input_frame)
        crew_entry.grid(row=1, column=0, sticky="ew", padx=(0, 5), pady=4)
        position_entry = tk.Entry(input_frame, width=8)
        position_entry.grid(row=1, column=1, padx=8, pady=4)

        def read_result_inputs():
            return crew_entry.get(), position_entry.get()

        def clear_result_inputs():
            crew_entry.delete(0, tk.END)
            position_entry.delete(0, tk.END)

        def add_result():
            crew_name, position = read_result_inputs()
            try:
                insertion_index, crew_result = self.data.add_crew_result(
                    draft_crews,
                    crew_name,
                    position
                )
            except ValueError as error:
                messagebox.showerror(
                    "Invalid Result",
                    str(error),
                    parent=editor
                )
                return

            result_table.insert(
                "",
                insertion_index,
                values=(crew_result["crew"], crew_result["position"])
            )
            selected_items = result_table.selection()
            if selected_items:
                result_table.selection_remove(*selected_items)
            clear_result_inputs()

        def update_result():
            selected_results = result_table.selection()
            if len(selected_results) != 1:
                messagebox.showwarning(
                    "Select Result",
                    "Select one crew result to update.",
                    parent=editor
                )
                return

            previous_name = result_table.item(
                selected_results[0], "values"
            )[0]
            crew_to_update = next(
                crew for crew in draft_crews
                if crew["crew"] == previous_name
            )
            crew_name, position = read_result_inputs()

            try:
                insertion_index, crew_to_update = self.data.update_crew_result(
                    draft_crews,
                    crew_to_update,
                    crew_name,
                    position
                )
            except ValueError as error:
                messagebox.showerror(
                    "Invalid Result",
                    str(error),
                    parent=editor
                )
                return

            result_table.delete(selected_results[0])
            result_table.insert(
                "",
                insertion_index,
                values=(crew_to_update["crew"], crew_to_update["position"])
            )
            clear_result_inputs()

        def remove_results():
            selected_results = result_table.selection()
            if not selected_results:
                messagebox.showwarning(
                    "Select Result",
                    "Select at least one crew result to remove.",
                    parent=editor
                )
                return

            removed_names = {
                result_table.item(item, "values")[0]
                for item in selected_results
            }
            self.data.remove_crew_results(draft_crews, removed_names)
            result_table.delete(*selected_results)
            clear_result_inputs()

        def load_selected_result(event):
            selected_results = event.widget.selection()
            if len(selected_results) != 1:
                return

            crew_name, position = event.widget.item(
                selected_results[0], "values"
            )
            clear_result_inputs()
            crew_entry.insert(0, crew_name)
            position_entry.insert(0, position)

        result_table.bind("<<TreeviewSelect>>", load_selected_result)

        result_actions = tk.Frame(editor, padx=12)
        result_actions.pack(fill="x", pady=4)
        tk.Button(
            result_actions,
            text="Add Result",
            command=add_result,
            bg="#2471a3",
            fg="white"
        ).pack(side="left", padx=(0, 5))
        tk.Button(
            result_actions,
            text="Update Selected",
            command=update_result,
            bg="#2471a3",
            fg="white"
        ).pack(side="left", padx=5)
        tk.Button(
            result_actions,
            text="Remove Selected",
            command=remove_results,
            bg="#c0392b",
            fg="white"
        ).pack(side="left", padx=5)

        def save_changes():
            name = name_entry.get().strip()
            grade = grade_choice.get()
            start_date = start_date_entry.get().strip()
            end_date = end_date_entry.get().strip()

            try:
                self.data.save_event_changes(
                    event,
                    name,
                    grade,
                    start_date,
                    end_date,
                    draft_crews
                )
            except ValueError as error:
                messagebox.showerror(
                    "Invalid Event",
                    str(error),
                    parent=editor
                )
                return
            except OSError as error:
                messagebox.showerror(
                    "Database Error",
                    f"Could not update the ranking database:\n{error}",
                    parent=editor
                )
                return

            self.refresh_saved_events()
            editor.destroy()
            messagebox.showinfo(
                "Saved",
                f"{name} updated successfully.",
                parent=self.root
            )

        event_actions = tk.Frame(editor, padx=12, pady=10)
        event_actions.pack(fill="x")
        tk.Button(
            event_actions,
            text="Save Changes",
            command=save_changes,
            bg="#218838",
            fg="white",
            font=("Arial", 10, "bold")
        ).pack(side="right", padx=5)
        tk.Button(
            event_actions,
            text="Cancel",
            command=editor.destroy
        ).pack(side="right", padx=5)

        refresh_results()
        editor.grab_set()

    def show_event_calendar(self):
        """Display saved events in a navigable month calendar."""

        window = tk.Toplevel(self.root)
        window.title("Event Calendar")
        window.transient(self.root)
        window.geometry("760x560")
        window.minsize(600, 440)
        window.configure(bg="#edf1f5")

        state = {"year": date.today().year, "month": date.today().month}
        title = tk.Label(
            window,
            font=("Arial", 16, "bold"),
            bg="#16365c",
            fg="white",
            pady=10
        )
        title.pack(fill="x")
        calendar_frame = tk.Frame(window, padx=12, pady=12, bg="#edf1f5")
        calendar_frame.pack(fill="both", expand=True)

        def shift_month(offset):
            month = state["month"] + offset
            state["year"] += (month - 1) // 12
            state["month"] = (month - 1) % 12 + 1
            render()

        nav = tk.Frame(window, bg="#edf1f5")
        nav.pack(fill="x")
        tk.Button(nav, text="< Previous", command=lambda: shift_month(-1)).pack(
            side="left", padx=12
        )
        tk.Button(nav, text="Next >", command=lambda: shift_month(1)).pack(
            side="right", padx=12
        )

        def render():
            for widget in calendar_frame.winfo_children():
                widget.destroy()
            title.configure(
                text=f"Event Calendar - {date(state['year'], state['month'], 1):%B %Y}"
            )
            for column, heading in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")):
                tk.Label(
                    calendar_frame,
                    text=heading,
                    font=("Arial", 9, "bold"),
                    bg="#dfe7ee"
                ).grid(row=0, column=column, sticky="nsew", padx=1, pady=1)

            first = date(state["year"], state["month"], 1)
            start_column = first.weekday()
            next_month = (
                date(state["year"], state["month"] + 1, 1)
                if state["month"] < 12
                else date(state["year"] + 1, 1, 1)
            )
            days_in_month = (next_month - first).days

            events_by_day = {}
            for event in self.events:
                end_date = event.get("end_date")
                if not end_date:
                    continue
                try:
                    parsed = datetime.strptime(end_date, "%d/%m/%Y").date()
                except ValueError:
                    continue
                if parsed.year == state["year"] and parsed.month == state["month"]:
                    events_by_day.setdefault(parsed.day, []).append(event["name"])

            for index in range(days_in_month):
                day = index + 1
                row = 1 + (start_column + index) // 7
                column = (start_column + index) % 7
                names = events_by_day.get(day, [])
                text = str(day)
                if names:
                    text += "\n" + "\n".join(names[:3])
                label = tk.Label(
                    calendar_frame,
                    text=text,
                    justify="left",
                    anchor="nw",
                    relief="solid",
                    borderwidth=1,
                    bg="#fff7c2" if names else "white",
                    padx=4,
                    pady=4
                )
                label.grid(row=row, column=column, sticky="nsew", padx=1, pady=1)
            for column in range(7):
                calendar_frame.grid_columnconfigure(column, weight=1)
            for row in range(1, 7):
                calendar_frame.grid_rowconfigure(row, weight=1)

        render()

    def show_crew_profiles(self):
        """Display a summary and event history for selected crews."""

        crew_names = sorted({
            result["crew"]
            for event in self.events
            for result in event["crews"]
        }, key=str.casefold)
        if not crew_names:
            messagebox.showwarning("No Crews", "Add event results before viewing profiles.")
            return

        window = tk.Toplevel(self.root)
        window.title("Crew Profiles")
        window.transient(self.root)
        window.geometry("760x520")
        window.configure(bg="#edf1f5")

        tk.Label(
            window,
            text="Crew Profiles",
            font=("Arial", 16, "bold"),
            bg="#16365c",
            fg="white",
            pady=10
        ).pack(fill="x")

        controls = tk.Frame(window, padx=12, pady=10, bg="#edf1f5")
        controls.pack(fill="x")
        tk.Label(controls, text="Crew:", bg="#edf1f5").pack(side="left")
        crew_choice = ttk.Combobox(
            controls,
            values=crew_names,
            state="readonly",
            width=40
        )
        crew_choice.set(crew_names[0])
        crew_choice.pack(side="left", padx=8)

        table = ttk.Treeview(
            window,
            columns=("event", "date", "grade", "position", "competitors", "points"),
            show="headings"
        )
        for column, heading, width in (
            ("event", "Event", 220),
            ("date", "End Date", 100),
            ("grade", "Grade", 120),
            ("position", "Place", 70),
            ("competitors", "Competitors", 90),
            ("points", "Points", 80)
        ):
            table.heading(column, text=heading)
            table.column(
                column,
                width=width,
                anchor="center" if column != "event" else "w"
            )
        table.pack(fill="both", expand=True, padx=12, pady=12)

        summary = tk.Label(window, bg="#edf1f5", font=("Arial", 11, "bold"))
        summary.pack(pady=(0, 12))

        def render_profile(event=None):
            table.delete(*table.get_children())
            history = self.data.get_crew_profile(crew_choice.get())
            total_points = sum(
                row["points"] or 0
                for row in history
            )
            best_place = min(
                (row["position"] for row in history),
                default="-"
            )
            for row in history:
                table.insert("", "end", values=(
                    row["name"],
                    row["date"],
                    row["grade"].split(" - ")[-1],
                    row["position"],
                    row["competitors"],
                    row["points"] if row["points"] is not None else "N/A"
                ))
            summary.configure(
                text=f"Events: {len(history)}   |   Career event points: {total_points}   |   Best place: {best_place}"
            )

        crew_choice.bind("<<ComboboxSelected>>", render_profile)
        render_profile()

    def show_ranking_chart(self):
        """Draw a bar chart for the top crews in the 24-month ranking."""

        if not self.events:
            messagebox.showwarning("No Data", "Save event results before charting rankings.")
            return
        ranking = self.data.calculate_rankings()
        if not ranking[2]:
            messagebox.showwarning("No Recent Events", "No events fall in the ranking period.")
            return

        window = tk.Toplevel(self.root)
        window.title("Top Crew Ranking Chart")
        window.transient(self.root)
        window.geometry("900x520")
        window.configure(bg="#edf1f5")

        tk.Label(
            window,
            text="Top Crews by Total Points",
            font=("Arial", 16, "bold"),
            bg="#16365c",
            fg="white",
            pady=10
        ).pack(fill="x")

        canvas = tk.Canvas(window, bg="white", highlightthickness=0)
        canvas.pack(fill="both", expand=True, padx=20, pady=20)

        def draw_chart(event=None):
            canvas.delete("all")
            width = max(canvas.winfo_width(), 500)
            height = max(canvas.winfo_height(), 300)
            data = ranking[0][:12]
            if not data:
                return
            maximum = max(points for crew, points in data) or 1
            left = 170
            right = 40
            top = 30
            bottom = 30
            chart_width = width - left - right
            chart_height = height - top - bottom
            row_height = chart_height / len(data)

            for index, (crew, points) in enumerate(data):
                y = top + index * row_height + row_height * 0.18
                bar_height = row_height * 0.64
                bar_width = chart_width * points / maximum
                canvas.create_text(
                    left - 8,
                    y + bar_height / 2,
                    text=crew,
                    anchor="e",
                    font=("Arial", 9)
                )
                canvas.create_rectangle(
                    left,
                    y,
                    left + bar_width,
                    y + bar_height,
                    fill="#2471a3",
                    outline=""
                )
                canvas.create_text(
                    left + bar_width + 8,
                    y + bar_height / 2,
                    text=str(points),
                    anchor="w",
                    font=("Arial", 9, "bold")
                )

        canvas.bind("<Configure>", draw_chart)

    def show_grade_settings(self):
        """Edit and persist configurable grade starting points."""

        window = tk.Toplevel(self.root)
        window.title("Grade Point Settings")
        window.transient(self.root)
        window.geometry("520x280")
        window.resizable(False, False)

        tk.Label(
            window,
            text="Configure Grade Starting Points",
            font=("Arial", 15, "bold"),
            bg="#16365c",
            fg="white",
            pady=10
        ).pack(fill="x")

        form = tk.Frame(window, padx=18, pady=16)
        form.pack(fill="both", expand=True)
        form.grid_columnconfigure(1, weight=1)
        entries = {}
        for row, (grade, points) in enumerate(GRADE_POINTS.items()):
            tk.Label(form, text=grade).grid(row=row, column=0, sticky="w", pady=8)
            entry = tk.Entry(form, width=12)
            entry.grid(row=row, column=1, sticky="e", pady=8)
            entry.insert(0, str(points))
            entries[grade] = entry

        def save_settings():
            try:
                values = {grade: int(entry.get().strip()) for grade, entry in entries.items()}
                self.data.save_grade_points(values)
            except (ValueError, OSError) as error:
                messagebox.showerror(
                    "Invalid Settings",
                    str(error),
                    parent=window
                )
                return
            window.destroy()
            messagebox.showinfo(
                "Settings Saved",
                "Grade starting points updated.",
                parent=self.root
            )
            self.set_status("Grade point settings saved.")

        tk.Button(
            window,
            text="Save Settings",
            command=save_settings,
            bg="#218838",
            fg="white",
            pady=6
        ).pack(pady=(0, 14))

    def show_integrity_check(self):
        """Report database integrity problems or a clean result."""

        issues = self.data.find_integrity_issues()
        window = tk.Toplevel(self.root)
        window.title("Data Integrity Check")
        window.transient(self.root)
        window.geometry("620x420")

        tk.Label(
            window,
            text="Data Integrity Report",
            font=("Arial", 15, "bold"),
            bg="#16365c",
            fg="white",
            pady=10
        ).pack(fill="x")
        text = tk.Text(window, wrap="word", padx=16, pady=16)
        text.pack(fill="both", expand=True, padx=12, pady=12)
        for issue in issues:
            text.insert("end", f"- {issue}\n")
        text.configure(state="disabled")

    def backup_database(self):
        """Save a copy of the ranking database."""

        output_path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Backup Ranking Database",
            initialfile="RSVCUK-ranking-backup.json",
            defaultextension=".json",
            filetypes=(("JSON files", "*.json"), ("All files", "*.*"))
        )
        if not output_path:
            return
        try:
            self.data.create_backup(output_path)
        except OSError as error:
            messagebox.showerror(
                "Backup Error",
                f"Could not create the backup:\n{error}",
                parent=self.root
            )
            return
        messagebox.showinfo(
            "Backup Created",
            f"Saved backup to:\n{output_path}",
            parent=self.root
        )

    def restore_database(self):
        """Restore a validated backup and refresh the interface."""

        if not messagebox.askyesno(
            "Restore Backup",
            "Restore the selected backup? Current events will be replaced.",
            parent=self.root
        ):
            return
        input_path = filedialog.askopenfilename(
            parent=self.root,
            title="Restore Ranking Database",
            filetypes=(("JSON files", "*.json"), ("All files", "*.*"))
        )
        if not input_path:
            return
        try:
            count = self.data.restore_backup(input_path)
        except (OSError, json.JSONDecodeError, ValueError) as error:
            messagebox.showerror(
                "Restore Error",
                f"Could not restore the backup:\n{error}",
                parent=self.root
            )
            return
        self.refresh_saved_events()
        self.refresh_crews()
        messagebox.showinfo(
            "Database Restored",
            f"Restored {count} event(s).",
            parent=self.root
        )


    def remove_event(self):

        """
        Removes a selected event from the saved events
        list and from the application's stored data.
        """

        selected = self.event_table.selection()

        if not selected:

            messagebox.showwarning(
                "Error",
                "Select an event first."
            )

            return

        selected_names = {
            self.event_table.item(item, "values")[0]
            for item in selected
        }
        try:
            self.data.remove_events(selected_names)
        except OSError as error:
            messagebox.showerror(
                "Database Error",
                f"Could not update the ranking database:\n{error}"
            )
            return

        self.refresh_saved_events()


    def import_events_csv(self):

        """Validate and import all events from a one-row-per-crew CSV file."""

        input_path = filedialog.askopenfilename(
            parent=self.root,
            title="Import Event Results from CSV",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*"))
        )
        if not input_path:
            return

        try:
            imported_count = self.data.import_events_csv(input_path)
        except DuplicateEventError as error:
            resolution = self.show_duplicate_event_dialog(
                error.candidate,
                error.matches,
                parent=self.root
            )
            action = resolution["action"]
            if action == "cancel":
                return
            try:
                imported_count = self.data.import_events_csv(
                    input_path,
                    duplicate_action=action
                )
            except (DuplicateEventError, ValueError) as resolution_error:
                messagebox.showerror(
                    "CSV Import Error",
                    str(resolution_error),
                    parent=self.root
                )
                return
            except OSError as resolution_error:
                messagebox.showerror(
                    "CSV Import Error",
                    f"Could not import event results:\n{resolution_error}",
                    parent=self.root
                )
                return
            self.refresh_saved_events()
            messagebox.showinfo(
                "CSV Import Complete",
                f"Imported {imported_count} event(s).",
                parent=self.root
            )
            return
        except (OSError, ValueError) as error:
            messagebox.showerror(
                "CSV Import Error",
                f"Could not import event results:\n{error}",
                parent=self.root
            )
            return

        self.refresh_saved_events()
        messagebox.showinfo(
            "CSV Import Complete",
            f"Imported {imported_count} event(s).",
            parent=self.root
        )


    def import_sailwave_results_csv(self):

        """Import final Sailwave series standings and request missing event details."""

        input_path = filedialog.askopenfilename(
            parent=self.root,
            title="Import Sailwave Series Results",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*"))
        )
        if not input_path:
            return

        try:
            crews = self.data.read_sailwave_results(input_path)
        except (OSError, ValueError) as error:
            messagebox.showerror(
                "Sailwave CSV Import Error",
                f"Could not read the Sailwave results:\n{error}",
                parent=self.root
            )
            return

        self.show_sailwave_event_details(
            crews,
            Path(input_path).stem
        )


    def show_sailwave_event_details(self, crews, suggested_name):

        """Collect event metadata missing from Sailwave's results standings."""

        editor = tk.Toplevel(self.root)
        editor.title("Import Sailwave Results")
        editor.transient(self.root)
        editor.resizable(False, False)

        form = tk.Frame(editor, padx=16, pady=14)
        form.pack(fill="both", expand=True)
        tk.Label(
            form,
            text="Enter this event's details to import its final standings.",
            anchor="w"
        ).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        tk.Label(form, text="Event name").grid(row=1, column=0, sticky="w", pady=4)
        name_entry = tk.Entry(form, width=38)
        name_entry.grid(row=1, column=1, sticky="ew", pady=4)
        name_entry.insert(0, suggested_name)

        tk.Label(form, text="Event grade").grid(row=2, column=0, sticky="w", pady=4)
        grade_choice = ttk.Combobox(
            form,
            values=list(GRADE_POINTS),
            state="readonly",
            width=35
        )
        grade_choice.grid(row=2, column=1, sticky="ew", pady=4)

        tk.Label(form, text="Start date (DD/MM/YYYY)").grid(
            row=3, column=0, sticky="w", pady=4
        )
        start_date_entry = tk.Entry(form)
        start_date_entry.grid(row=3, column=1, sticky="ew", pady=4)
        start_date_entry.bind("<KeyRelease>", auto_insert_date_separators)

        tk.Label(form, text="End date (DD/MM/YYYY)").grid(
            row=4, column=0, sticky="w", pady=4
        )
        end_date_entry = tk.Entry(form)
        end_date_entry.grid(row=4, column=1, sticky="ew", pady=4)
        end_date_entry.bind("<KeyRelease>", auto_insert_date_separators)

        def save_results():
            name = name_entry.get().strip()
            grade = grade_choice.get()
            start_date = start_date_entry.get().strip()
            end_date = end_date_entry.get().strip()

            try:
                self.data.save_imported_event(
                    name,
                    grade,
                    start_date,
                    end_date,
                    crews
                )
            except DuplicateEventError as error:
                resolution = self.show_duplicate_event_dialog(
                    error.candidate,
                    error.matches,
                    parent=editor
                )
                action = resolution["action"]
                if action == "cancel":
                    return
                try:
                    imported_count = self.data.save_imported_event(
                        name,
                        grade,
                        start_date,
                        end_date,
                        crews,
                        duplicate_action=action
                    )
                except (DuplicateEventError, ValueError) as resolution_error:
                    messagebox.showerror(
                        "Sailwave Import Error",
                        str(resolution_error),
                        parent=editor
                    )
                    return
                except OSError as resolution_error:
                    messagebox.showerror(
                        "Sailwave Import Error",
                        f"Could not save the Sailwave results:\n{resolution_error}",
                        parent=editor
                    )
                    return
                self.refresh_saved_events()
                editor.destroy()
                messagebox.showinfo(
                    "Sailwave Import Complete",
                    f"Imported {imported_count} crew result(s) for '{name}'.",
                    parent=self.root
                )
                return
            except (OSError, ValueError) as error:
                messagebox.showerror(
                    "Sailwave Import Error",
                    f"Could not save the Sailwave results:\n{error}",
                    parent=editor
                )
                return

            self.refresh_saved_events()
            editor.destroy()
            messagebox.showinfo(
                "Sailwave Import Complete",
                f"Imported {len(crews)} crew results for '{name}'.",
                parent=self.root
            )

        actions = tk.Frame(form)
        actions.grid(row=5, column=0, columnspan=2, sticky="e", pady=(12, 0))
        tk.Button(
            actions,
            text="Import Results",
            command=save_results,
            bg="#218838",
            fg="white"
        ).pack(side="right", padx=(6, 0))
        tk.Button(
            actions,
            text="Cancel",
            command=editor.destroy
        ).pack(side="right")

        name_entry.focus_set()
        editor.grab_set()


    def export_events_csv(self):

        """Export all saved events and crew results to CSV."""

        if not self.events:
            messagebox.showwarning(
                "No Events",
                "There are no saved event results to export.",
                parent=self.root
            )
            return

        output_path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export Saved Event Results as CSV",
            initialfile="RSVCUK-event-results.csv",
            defaultextension=".csv",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*"))
        )
        if not output_path:
            return

        try:
            self.data.export_events_csv(output_path)
        except OSError as error:
            messagebox.showerror(
                "CSV Export Error",
                f"Could not export event results:\n{error}",
                parent=self.root
            )
            return

        messagebox.showinfo(
            "CSV Export Complete",
            f"Saved event results to:\n{output_path}",
            parent=self.root
        )


    # ====================================================
    # 14. CALCULATE RANKINGS
    # ====================================================

    def calculate(self):

        """
        Calculates the points for every crew across
        all saved events.

        Points from different events are added together
        to produce each crew's overall score.

        The final leaderboard is sorted from highest
        points to lowest points.
        """

        # Ensure that at least one event has been saved.
        if not self.events:

            messagebox.showerror(
                "Error",
                "Save at least one event."
            )

            return

        (
            ranking,
            rank_positions,
            recent_events,
            period_start,
            period_end,
            score_breakdowns
        ) = self.data.calculate_rankings()
        if not recent_events:
            messagebox.showerror(
                "No Recent Events",
                (
                    "No events ended between "
                    f"{period_start:%d/%m/%Y} and {period_end:%d/%m/%Y}."
                )
            )
            return

        # Display the results in a separate window.
        self.show_leaderboard(
            ranking,
            len(recent_events),
            period_start,
            period_end,
            recent_events,
            score_breakdowns,
            rank_positions
        )


    def export_rankings_pdf(
        self,
        ranking,
        event_count,
        period_start,
        period_end,
        recent_events,
        score_breakdowns,
        parent,
        rank_positions=None
    ):

        """Ask where to save the current leaderboard and write it as a PDF."""

        output_path = filedialog.asksaveasfilename(
            parent=parent,
            title="Save National Rankings as PDF",
            initialfile="RSVCUK-national-rankings.pdf",
            defaultextension=".pdf",
            filetypes=(("PDF files", "*.pdf"), ("All files", "*.*"))
        )
        if not output_path:
            return

        try:
            pdf_data = build_rankings_pdf(
                ranking,
                event_count,
                period_start,
                period_end,
                recent_events,
                score_breakdowns,
                rank_positions
            )
            Path(output_path).write_bytes(pdf_data)
        except (OSError, UnicodeEncodeError) as error:
            messagebox.showerror(
                "PDF Export Error",
                f"Could not save the national rankings PDF:\n{error}",
                parent=parent
            )
            return

        messagebox.showinfo(
            "PDF Exported",
            f"National rankings saved to:\n{output_path}",
            parent=parent
        )


    def export_rankings_csv(
        self,
        ranking,
        recent_events,
        score_breakdowns,
        parent,
        rank_positions=None
    ):

        """Export the current rankings and event-by-event points as CSV."""

        output_path = filedialog.asksaveasfilename(
            parent=parent,
            title="Export National Rankings as CSV",
            initialfile="RSVCUK-national-rankings.csv",
            defaultextension=".csv",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*"))
        )
        if not output_path:
            return

        try:
            self.data.export_rankings_csv(
                output_path,
                ranking,
                recent_events,
                score_breakdowns,
                rank_positions
            )
        except OSError as error:
            messagebox.showerror(
                "CSV Export Error",
                f"Could not export the national rankings:\n{error}",
                parent=parent
            )
            return

        messagebox.showinfo(
            "CSV Export Complete",
            f"Saved national rankings to:\n{output_path}",
            parent=parent
        )

    def export_rankings_json(
        self,
        ranking,
        rank_positions,
        recent_events,
        score_breakdowns,
        period_start,
        period_end,
        parent
    ):

        """Validate and export the previewed rankings as a portable JSON file."""

        try:
            document = self.data.build_rankings_json(
                ranking,
                rank_positions,
                recent_events,
                score_breakdowns,
                period_start,
                period_end
            )
        except ValueError as error:
            messagebox.showerror(
                "Ranking Export Validation Error",
                f"Could not prepare the rankings file:\n{error}",
                parent=parent
            )
            return

        output_path = filedialog.asksaveasfilename(
            parent=parent,
            title="Export Rankings JSON for Upload",
            initialfile="national-rankings.json",
            defaultextension=".json",
            filetypes=(("JSON files", "*.json"), ("All files", "*.*"))
        )
        if not output_path:
            return

        try:
            self.data.write_rankings_json(output_path, document)
        except (OSError, UnicodeEncodeError) as error:
            messagebox.showerror(
                "JSON Export Error",
                f"Could not save the rankings file:\n{error}",
                parent=parent
            )
            return

        messagebox.showinfo(
            "Rankings File Ready",
            (
                f"Saved rankings to:\n{output_path}\n\n"
                "Review the preview above, then upload this file manually."
            ),
            parent=parent
        )

    def upload_rankings_to_website(
        self,
        ranking,
        rank_positions,
        recent_events,
        score_breakdowns,
        period_start,
        period_end,
        parent
    ):
        """Upload the previewed rankings to a user-provided JSON API."""

        try:
            document = self.data.build_rankings_json(
                ranking,
                rank_positions,
                recent_events,
                score_breakdowns,
                period_start,
                period_end
            )
        except ValueError as error:
            messagebox.showerror(
                "Ranking Upload Validation Error",
                f"Could not prepare the rankings for upload:\n{error}",
                parent=parent
            )
            return

        window = tk.Toplevel(parent)
        window.title("Upload Rankings to Website")
        window.transient(parent)
        window.resizable(False, False)
        frame = tk.Frame(window, padx=16, pady=14)
        frame.pack(fill="both", expand=True)

        tk.Label(
            frame,
            text="API endpoint URL",
            anchor="w"
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))
        url_entry = ttk.Entry(frame, width=64)
        url_entry.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        tk.Label(
            frame,
            text="HTTP method",
            anchor="w"
        ).grid(row=2, column=0, sticky="w", pady=(0, 4))
        method_choice = ttk.Combobox(
            frame,
            values=("POST", "PUT", "PATCH"),
            state="readonly",
            width=12
        )
        method_choice.set("POST")
        method_choice.grid(row=3, column=0, sticky="w", pady=(0, 10))

        tk.Label(
            frame,
            text='Optional request headers as JSON, e.g. {"Authorization":"Bearer token"}',
            anchor="w"
        ).grid(row=4, column=0, sticky="w", pady=(0, 4))
        headers_input = tk.Text(frame, width=64, height=5, wrap="word")
        headers_input.grid(row=5, column=0, sticky="ew", pady=(0, 4))
        tk.Label(
            frame,
            text="Headers are only used for this upload and are not saved.",
            anchor="w",
            fg="#555555"
        ).grid(row=6, column=0, sticky="w", pady=(0, 12))

        def send_upload():
            header_text = headers_input.get("1.0", "end").strip()
            try:
                headers = json.loads(header_text) if header_text else {}
                if not isinstance(headers, dict):
                    raise ValueError("Custom headers must be a JSON object.")
                status, response_body = upload_rankings_json(
                    url_entry.get(),
                    method_choice.get(),
                    document,
                    headers
                )
            except (ValueError, RankingsUploadError) as error:
                messagebox.showerror(
                    "Rankings Upload Failed",
                    str(error),
                    parent=window
                )
                return

            confirmation = f"Rankings uploaded successfully (HTTP {status})."
            if response_body.strip():
                confirmation += f"\n\nWebsite response:\n{response_body[:500]}"
            messagebox.showinfo(
                "Rankings Upload Complete",
                confirmation,
                parent=window
            )
            window.destroy()

        button_row = tk.Frame(frame)
        button_row.grid(row=7, column=0, sticky="e")
        ttk.Button(
            button_row,
            text="Cancel",
            command=window.destroy
        ).pack(side="right", padx=(8, 0))
        ttk.Button(
            button_row,
            text="Upload",
            command=send_upload
        ).pack(side="right")
        url_entry.focus_set()


    # ====================================================
    # 15. DISPLAY THE LEADERBOARD
    # ====================================================

    def show_leaderboard(
        self,
        ranking,
        event_count,
        period_start,
        period_end,
        recent_events,
        score_breakdowns,
        rank_positions
    ):

        """
        Creates a separate leaderboard window.

        Displays:
            - Overall position.
            - Crew name.
            - Total points.
        """

        window = tk.Toplevel(self.root)

        window.title("RSVCUK Leaderboard")
        window.configure(bg="#edf1f5")

        # Set leaderboard window dimensions.
        screen_w = window.winfo_screenwidth()
        screen_h = window.winfo_screenheight()

        window.geometry(

            f"{min(800, screen_w-40)}x"
            f"{min(600, screen_h-80)}"

        )

        # Attempt to maximise the leaderboard.
        try:

            window.state("zoomed")

        except tk.TclError:

            pass

        # Leaderboard title.
        tk.Label(

            window,
            text="RSVCUK LEADERBOARD",
            font=("Arial", 23, "bold"),
            bg="#16365c",
            fg="white",
            pady=15

        ).pack(fill="x")

        # -----------------------------------------------
        # LEADERBOARD TABLE
        # -----------------------------------------------

        table = ttk.Treeview(

            window,
            columns=("rank", "crew", "points"),
            show="headings"

        )

        table.heading(
            "rank",
            text="Rank"
        )

        table.heading(
            "crew",
            text="Crew"
        )

        table.heading(
            "points",
            text="Total Points"
        )

        table.column(
            "rank",
            width=100,
            anchor="center"
        )

        table.column(
            "crew",
            width=350
        )

        table.column(
            "points",
            width=150,
            anchor="center"
        )

        table.pack(

            fill="both",
            expand=True,
            padx=20,
            pady=20

        )

        # Insert each crew into the leaderboard.
        for crew, points in ranking:

            table.insert(

                "",
                "end",

                values=(

                    rank_positions[crew],
                    crew,
                    points

                )

            )

        def show_selected_breakdown():
            selected = table.selection()
            if not selected:
                messagebox.showwarning(
                    "Select Crew",
                    "Select a crew to view its score breakdown.",
                    parent=window
                )
                return

            crew = table.item(selected[0], "values")[1]
            self.show_score_breakdown(
                crew,
                score_breakdowns[crew],
                recent_events,
                dict(ranking)[crew],
                window
            )

        tk.Button(
            window,
            text="View Selected Crew Breakdown",
            command=show_selected_breakdown,
            bg="#2471a3",
            fg="white",
            font=("Arial", 10, "bold"),
            padx=10,
            pady=6
        ).pack(pady=(0, 8))

        # Show the period used to calculate the rankings.
        tk.Label(

            window,
            text=(
                f"Events in last 24 months: {event_count}\n"
                f"End dates: {period_start:%d/%m/%Y} to {period_end:%d/%m/%Y}\n"
                "Equal points: latest event first, then finishing place"
            ),
            font=("Arial", 12, "bold"),
            bg="#edf1f5"

        ).pack(pady=10)

        tk.Button(
            window,
            text="Upload Rankings to Website",
            command=lambda: self.upload_rankings_to_website(
                ranking,
                rank_positions,
                recent_events,
                score_breakdowns,
                period_start,
                period_end,
                window
            ),
            bg="#16365c",
            fg="white",
            font=("Arial", 11, "bold"),
            padx=12,
            pady=8
        ).pack(pady=(0, 15))

        tk.Button(
            window,
            text="Export Rankings as PDF",
            command=lambda: self.export_rankings_pdf(
                ranking,
                event_count,
                period_start,
                period_end,
                recent_events,
                score_breakdowns,
                window,
                rank_positions
            ),
            bg="#16365c",
            fg="white",
            font=("Arial", 11, "bold"),
            padx=12,
            pady=8
        ).pack(pady=(0, 15))

        tk.Button(
            window,
            text="Export Rankings as CSV",
            command=lambda: self.export_rankings_csv(
                ranking,
                recent_events,
                score_breakdowns,
                window,
                rank_positions
            ),
            bg="#2471a3",
            fg="white",
            font=("Arial", 11, "bold"),
            padx=12,
            pady=8
        ).pack(pady=(0, 15))

        tk.Button(
            window,
            text="Export Rankings JSON for Upload",
            command=lambda: self.export_rankings_json(
                ranking,
                rank_positions,
                recent_events,
                score_breakdowns,
                period_start,
                period_end,
                window
            ),
            bg="#2471a3",
            fg="white",
            font=("Arial", 11, "bold"),
            padx=12,
            pady=8
        ).pack(pady=(0, 15))


    def show_score_breakdown(self, crew, breakdown, recent_events, total, parent):

        """Display the selected crew's points from each event in the ranking period."""

        window = tk.Toplevel(parent)
        window.title(f"Score Breakdown: {crew}")
        window.transient(parent)
        window.geometry("760x480")
        window.minsize(580, 360)

        tk.Label(
            window,
            text=f"{crew} — {total} total points",
            font=("Arial", 16, "bold"),
            bg="#16365c",
            fg="white",
            pady=12
        ).pack(fill="x")

        table_frame = tk.Frame(window, padx=12, pady=12)
        table_frame.pack(fill="both", expand=True)
        table = ttk.Treeview(
            table_frame,
            columns=("event", "date", "grade", "position", "points"),
            show="headings"
        )
        for column, heading, width in (
            ("event", "Event", 230),
            ("date", "End Date", 100),
            ("grade", "Grade", 160),
            ("position", "Place", 70),
            ("points", "Points", 80)
        ):
            table.heading(column, text=heading)
            table.column(
                column,
                width=width,
                anchor="center" if column in ("date", "position", "points") else "w"
            )
        table.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=table.yview
        )
        scrollbar.pack(side="right", fill="y")
        table.configure(yscrollcommand=scrollbar.set)

        for event in recent_events:
            result = breakdown.get(event["name"])
            table.insert(
                "",
                "end",
                values=(
                    event["name"],
                    event.get("end_date") or "Undated",
                    event["grade"].split(" - ", 1)[-1],
                    result["position"] if result else "No result",
                    result["points"] if result else 0
                )
            )

        tk.Label(
            window,
            text="Events without a crew result contribute 0 points.",
            font=("Arial", 9),
            bg="#edf1f5"
        ).pack(pady=(0, 10))


# ========================================================
# 16. START THE APPLICATION
# ========================================================

if __name__ == "__main__":

    # Create the main Tkinter window.
    root = tk.Tk()

    try:
        # Create the ranking calculator.
        app = RankingCalculator(root)
    except (OSError, ValueError) as error:
        messagebox.showerror(
            "Database Error",
            f"Could not load the ranking database:\n{error}",
            parent=root
        )
        root.destroy()
    else:
        # Start the application event loop.
        root.mainloop()
