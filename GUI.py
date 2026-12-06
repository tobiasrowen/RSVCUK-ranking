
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
from pathlib import Path

from pdf_export import build_rankings_pdf
from ranking_data import GRADE_POINTS, RankingData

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

        # Build the graphical interface.
        self.create_header()
        self.create_main_layout()
        self.refresh_saved_events()

    @property
    def events(self):
        return self.data.events

    @property
    def current_crews(self):
        return self.data.current_crews


    def refresh_saved_events(self):

        """Refresh the saved events table from the database records."""

        self.event_table.delete(*self.event_table.get_children())

        for event in self.events:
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

        tk.Button(
            header,
            text="Help",
            command=self.show_help,
            bg="white",
            fg="#16365c",
            padx=12
        ).pack(side="right", padx=14, pady=4)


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
                "or export a PDF, CSV, or JSON file. The JSON file is standalone: "
                "save national-rankings.json, review it, and upload it manually "
                "wherever you publish rankings. The calculator does not connect "
                "to or upload data to a website."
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
