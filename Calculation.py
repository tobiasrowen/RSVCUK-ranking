
import tkinter as tk
from tkinter import ttk, messagebox

GRADE_POINTS = {
    "Grade 1 - Nationals": 200,
    "Grade 2 - Open Meeting": 100,
    "Grade 3 - Other": 50
}


class RankingCalculator:

    def __init__(self, root):
        self.root = root
        self.root.title("RSVCUK Ranking Calculator")
        self.root.configure(bg="#edf1f5")

        self.events = []
        self.current_crews = []

        # Fit the available screen without scrolling
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()

        width = min(1100, screen_w - 40)
        height = min(750, screen_h - 80)

        root.geometry(
            f"{width}x{height}+0+0"
        )

        root.minsize(
            min(650, screen_w),
            min(450, screen_h)
        )

        # Main responsive grid
        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(1, weight=1)

        # Header
        header = tk.Frame(
            root,
            bg="#16365c",
            pady=12
        )
        header.grid(
            row=0, column=0,
            sticky="ew"
        )

        tk.Label(
            header,
            text="RSVCUK RANKING CALCULATOR",
            font=("Arial", 21, "bold"),
            fg="white",
            bg="#16365c"
        ).pack()

        tk.Label(
            header,
            text="World Sailing Ranking Points System",
            font=("Arial", 10),
            fg="#dce6f1",
            bg="#16365c"
        ).pack()

        # Main content
        content = tk.Frame(
            root,
            bg="#edf1f5",
            padx=12,
            pady=12
        )

        content.grid(
            row=1, column=0,
            sticky="nsew"
        )

        content.grid_columnconfigure(0, weight=1)
        content.grid_columnconfigure(1, weight=1)
        content.grid_rowconfigure(1, weight=1)

        # LEFT SIDE: Event and crew entry
        left = tk.Frame(
            content,
            bg="#edf1f5"
        )

        left.grid(
            row=0, column=0,
            rowspan=2,
            sticky="nsew",
            padx=6
        )

        left.grid_columnconfigure(0, weight=1)

        # Event details
        event_frame = tk.LabelFrame(
            left,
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

        tk.Label(
            event_frame,
            text="Event Name",
            bg="white"
        ).grid(row=0, column=0, sticky="w", pady=5)

        self.event_name = tk.Entry(
            event_frame,
            font=("Arial", 11)
        )

        self.event_name.grid(
            row=0, column=1,
            sticky="ew",
            padx=8
        )

        tk.Label(
            event_frame,
            text="Event Grade",
            bg="white"
        ).grid(row=1, column=0, sticky="w", pady=5)

        self.event_grade = ttk.Combobox(
            event_frame,
            values=list(GRADE_POINTS.keys()),
            state="readonly"
        )

        self.event_grade.current(0)

        self.event_grade.grid(
            row=1, column=1,
            sticky="ew",
            padx=8
        )

        event_frame.grid_columnconfigure(1, weight=1)

        # Crew input
        crew_frame = tk.LabelFrame(
            left,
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

        self.crew_name = tk.Entry(crew_frame)
        self.crew_name.grid(
            row=1, column=0,
            sticky="ew",
            padx=(0, 5),
            pady=5
        )

        self.position = tk.Entry(
            crew_frame,
            width=8
        )

        self.position.grid(
            row=1, column=1,
            padx=5
        )

        tk.Button(
            crew_frame,
            text="Add Crew",
            command=self.add_crew,
            bg="#2471a3",
            fg="white"
        ).grid(
            row=1, column=2,
            padx=5
        )

        # Crew table
        self.crew_table = ttk.Treeview(
            crew_frame,
            columns=("crew", "position"),
            show="headings",
            height=7
        )

        self.crew_table.heading("crew", text="Crew Name")
        self.crew_table.heading("position", text="Position")

        self.crew_table.column("crew", width=180)
        self.crew_table.column("position", width=80)

        self.crew_table.grid(
            row=3, column=0,
            columnspan=3,
            sticky="nsew",
            pady=8
        )

        tk.Button(
            crew_frame,
            text="Remove Selected Crew",
            command=self.remove_crew,
            bg="#c0392b",
            fg="white"
        ).grid(
            row=4, column=0,
            columnspan=3,
            pady=5
        )

        tk.Button(
            crew_frame,
            text="SAVE EVENT",
            command=self.save_event,
            bg="#218838",
            fg="white",
            font=("Arial", 11, "bold"),
            pady=7
        ).grid(
            row=5, column=0,
            columnspan=3,
            sticky="ew",
            pady=5
        )

        # RIGHT SIDE: Saved events
        right = tk.Frame(
            content,
            bg="#edf1f5"
        )

        right.grid(
            row=0, column=1,
            sticky="nsew",
            padx=6
        )

        right.grid_columnconfigure(0, weight=1)

        saved_frame = tk.LabelFrame(
            right,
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

        self.event_table = ttk.Treeview(
            saved_frame,
            columns=("event", "grade", "crews"),
            show="headings",
            height=8
        )

        self.event_table.heading("event", text="Event")
        self.event_table.heading("grade", text="Grade")
        self.event_table.heading("crews", text="Crews")

        self.event_table.column("event", width=150)
        self.event_table.column("grade", width=65)
        self.event_table.column("crews", width=55)

        self.event_table.pack(
            fill="both",
            expand=True
        )

        # Delete event button
        tk.Button(
            right,
            text="Remove Selected Event",
            command=self.remove_event,
            bg="#c0392b",
            fg="white"
        ).pack(
            fill="x",
            pady=5
        )

        # Calculate rankings
        tk.Button(
            right,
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

        tk.Label(
            right,
            text="Points = E × (N - P + 1) / N",
            font=("Arial", 10, "italic"),
            bg="#edf1f5",
            fg="#555555"
        ).pack(pady=5)

        tk.Label(
            right,
            text="Points rounded to nearest whole number",
            font=("Arial", 9),
            bg="#edf1f5",
            fg="#555555"
        ).pack(pady=3)

    def add_crew(self):

        crew = self.crew_name.get().strip()
        position = self.position.get().strip()

        if not crew or not position:
            messagebox.showerror(
                "Error",
                "Enter crew name and position."
            )
            return

        try:
            position = int(position)
            if position < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Error",
                "Position must be a positive whole number."
            )
            return

        if any(
            c["crew"].lower() == crew.lower()
            for c in self.current_crews
        ):
            messagebox.showerror(
                "Error",
                "Crew already added."
            )
            return

        self.current_crews.append({
            "crew": crew,
            "position": position
        })

        self.refresh_crews()

        self.crew_name.delete(0, tk.END)
        self.position.delete(0, tk.END)
        self.crew_name.focus()

    def refresh_crews(self):

        for item in self.crew_table.get_children():
            self.crew_table.delete(item)

        for crew in sorted(
            self.current_crews,
            key=lambda x: x["position"]
        ):
            self.crew_table.insert(
                "",
                "end",
                values=(
                    crew["crew"],
                    crew["position"]
                )
            )

    def remove_crew(self):

        selected = self.crew_table.selection()

        if not selected:
            messagebox.showwarning(
                "Error",
                "Select a crew first."
            )
            return

        for item in selected:
            name = self.crew_table.item(
                item, "values"
            )[0]

            self.current_crews = [
                c for c in self.current_crews
                if c["crew"] != name
            ]

        self.refresh_crews()

    def save_event(self):

        name = self.event_name.get().strip()
        grade = self.event_grade.get()

        if not name or not self.current_crews:
            messagebox.showerror(
                "Error",
                "Enter event name and add crews."
            )
            return

        if any(
            e["name"].lower() == name.lower()
            for e in self.events
        ):
            messagebox.showerror(
                "Error",
                "Event already saved."
            )
            return

        positions = [
            c["position"] for c in self.current_crews
        ]

        count = len(self.current_crews)

        if sorted(positions) != list(range(1, count + 1)):
            messagebox.showerror(
                "Error",
                f"Positions must run from 1 to {count}."
            )
            return

        self.events.append({
            "name": name,
            "grade": grade,
            "crews": self.current_crews.copy()
        })

        self.event_table.insert(
            "",
            "end",
            values=(
                name,
                grade.split(" - ")[0],
                count
            )
        )

        self.current_crews.clear()
        self.refresh_crews()

        self.event_name.delete(0, tk.END)
        self.event_grade.current(0)

        messagebox.showinfo(
            "Saved",
            f"{name} saved successfully."
        )

    def remove_event(self):

        selected = self.event_table.selection()

        if not selected:
            messagebox.showwarning(
                "Error",
                "Select an event first."
            )
            return

        for item in selected:
            name = self.event_table.item(
                item, "values"
            )[0]

            self.events = [
                e for e in self.events
                if e["name"] != name
            ]

            self.event_table.delete(item)

    def calculate(self):

        if not self.events:
            messagebox.showerror(
                "Error",
                "Save at least one event."
            )
            return

        totals = {}

        for event in self.events:

            numcomp = len(event["crews"])
            event_points = GRADE_POINTS[event["grade"]]

            for crew in event["crews"]:

                name = crew["crew"]
                position = crew["position"]

                points = round(
                    event_points *
                    (numcomp - position + 1)
                    / numcomp
                )

                totals[name] = (
                    totals.get(name, 0) + points
                )

        ranking = sorted(
            totals.items(),
            key=lambda x: x[1],
            reverse=True
        )

        window = tk.Toplevel(self.root)
        window.title("RSVCUK Leaderboard")

        screen_w = window.winfo_screenwidth()
        screen_h = window.winfo_screenheight()

        window.geometry(
            f"{min(800, screen_w-40)}x"
            f"{min(600, screen_h-80)}"
        )

        try:
            window.state("zoomed")
        except tk.TclError:
            pass

        window.configure(bg="#edf1f5")

        tk.Label(
            window,
            text="RSVCUK LEADERBOARD",
            font=("Arial", 23, "bold"),
            bg="#16365c",
            fg="white",
            pady=15
        ).pack(fill="x")

        table = ttk.Treeview(
            window,
            columns=("rank", "crew", "points"),
            show="headings"
        )

        table.heading("rank", text="Rank")
        table.heading("crew", text="Crew")
        table.heading("points", text="Total Points")

        table.column("rank", width=100, anchor="center")
        table.column("crew", width=350)
        table.column("points", width=150, anchor="center")

        table.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=20
        )

        for rank, (crew, points) in enumerate(
            ranking, 1
        ):
            table.insert(
                "",
                "end",
                values=(rank, crew, points)
            )

        tk.Label(
            window,
            text=f"Total events: {len(self.events)}",
            font=("Arial", 12, "bold"),
            bg="#edf1f5"
        ).pack(pady=10)


if __name__ == "__main__":
    root = tk.Tk()
    app = RankingCalculator(root)
    root.mainloop()
