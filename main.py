import os
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from generate_workbook import BillWorkBookGenerator
from models import get_people_from_input


OUTPUT_PATH = Path("people.xlsx")


class ParticipantRow:
    def __init__(self, app: "BillGeneratorApp", parent: ttk.Frame) -> None:
        self.app = app
        self.frame = ttk.Frame(parent)
        self.frame.columnconfigure(0, weight=1)
        self.frame.columnconfigure(2, weight=1)

        self.first_name = tk.StringVar()
        self.second_name = tk.StringVar()
        self.is_pair = tk.BooleanVar(value=False)

        self.first_entry = ttk.Entry(self.frame, textvariable=self.first_name)
        self.first_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=4)

        self.pair_checkbox = ttk.Checkbutton(
            self.frame,
            text="пара",
            variable=self.is_pair,
            command=self.toggle_pair,
        )
        self.pair_checkbox.grid(row=0, column=1, padx=(0, 8), pady=4)

        self.second_entry = ttk.Entry(self.frame, textvariable=self.second_name)

        self.remove_button = ttk.Button(
            self.frame,
            text="-",
            width=3,
            command=lambda: self.app.remove_row(self),
        )
        self.remove_button.grid(row=0, column=3, pady=4)

    def grid(self, row: int) -> None:
        self.frame.grid(row=row, column=0, sticky="ew")

    def focus(self) -> None:
        self.first_entry.focus_set()

    def toggle_pair(self) -> None:
        if self.is_pair.get():
            self.second_entry.grid(row=0, column=2, sticky="ew", padx=(0, 8), pady=4)
            self.second_entry.focus_set()
            return

        self.second_entry.grid_remove()
        self.second_name.set("")

    def get_value(self) -> str:
        first_name = self.first_name.get().strip()
        second_name = self.second_name.get().strip()

        if not self.is_pair.get():
            return first_name

        if not first_name or not second_name:
            raise ValueError("Для пары нужно заполнить оба имени.")

        return f"{first_name}+{second_name}"

    def destroy(self) -> None:
        self.frame.destroy()


class BillGeneratorApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Генератор таблицы")
        self.geometry("560x420")
        self.minsize(460, 300)

        self.rows: list[ParticipantRow] = []

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = ttk.Frame(self, padding=(16, 16, 16, 8))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        title = ttk.Label(header, text="Участники", font=("Segoe UI", 14, "bold"))
        title.grid(row=0, column=0, sticky="w")

        hint = ttk.Label(
            header,
            text="Добавьте каждого участника отдельной строкой. Для совместного счета отметьте пару.",
        )
        hint.grid(row=1, column=0, sticky="w", pady=(4, 0))

        rows_container = ttk.Frame(self, padding=(16, 0, 16, 8))
        rows_container.grid(row=1, column=0, sticky="nsew")
        rows_container.columnconfigure(0, weight=1)
        rows_container.rowconfigure(0, weight=1)

        self.rows_canvas = tk.Canvas(rows_container, highlightthickness=0)
        self.rows_canvas.grid(row=0, column=0, sticky="nsew")

        rows_scrollbar = ttk.Scrollbar(
            rows_container,
            orient="vertical",
            command=self.rows_canvas.yview,
        )
        rows_scrollbar.grid(row=0, column=1, sticky="ns")
        self.rows_canvas.configure(yscrollcommand=rows_scrollbar.set)

        self.rows_frame = ttk.Frame(self.rows_canvas)
        self.rows_frame.columnconfigure(0, weight=1)
        self.rows_window = self.rows_canvas.create_window(
            (0, 0),
            window=self.rows_frame,
            anchor="nw",
        )
        self.rows_frame.bind("<Configure>", self.update_scroll_region)
        self.rows_canvas.bind("<Configure>", self.resize_rows_window)

        actions = ttk.Frame(self, padding=(16, 8, 16, 16))
        actions.grid(row=2, column=0, sticky="ew")
        actions.columnconfigure(1, weight=1)

        add_button = ttk.Button(actions, text="+", width=4, command=self.add_row)
        add_button.grid(row=0, column=0, sticky="w")

        generate_button = ttk.Button(
            actions,
            text="Сгенерировать",
            command=self.generate_workbook,
        )
        generate_button.grid(row=0, column=2, sticky="e")

        self.bind("<Control-Return>", lambda _event: self.generate_workbook())
        self.bind("<Control-plus>", lambda _event: self.add_row())
        self.bind("<Control-equal>", lambda _event: self.add_row())

        self.add_row()

    def add_row(self) -> None:
        row = ParticipantRow(self, self.rows_frame)
        self.rows.append(row)
        self.render_rows()
        row.focus()

    def remove_row(self, row: ParticipantRow) -> None:
        if len(self.rows) == 1:
            row.first_name.set("")
            row.second_name.set("")
            row.is_pair.set(False)
            row.toggle_pair()
            row.focus()
            return

        self.rows.remove(row)
        row.destroy()
        self.render_rows()

    def render_rows(self) -> None:
        for index, row in enumerate(self.rows):
            row.grid(index)

    def update_scroll_region(self, _event: tk.Event) -> None:
        self.rows_canvas.configure(scrollregion=self.rows_canvas.bbox("all"))

    def resize_rows_window(self, event: tk.Event) -> None:
        self.rows_canvas.itemconfigure(self.rows_window, width=event.width)

    def collect_people_input(self) -> str:
        values = []
        for row in self.rows:
            value = row.get_value()
            if value:
                values.append(value)

        if not values:
            raise ValueError("Добавьте хотя бы одного участника.")

        return ",".join(values)

    def generate_workbook(self) -> None:
        try:
            people_input = self.collect_people_input()
            people = get_people_from_input(people_input)
            output_path = OUTPUT_PATH.resolve()
            generator = BillWorkBookGenerator(people, output_path)
            generator.generate()
        except ValueError as error:
            messagebox.showwarning("Проверьте участников", str(error), parent=self)
            return
        except Exception as error:
            messagebox.showerror(
                "Не удалось сгенерировать таблицу",
                str(error),
                parent=self,
            )
            return

        try:
            os.startfile(output_path)
        except OSError as error:
            messagebox.showerror(
                "Не удалось открыть файл",
                f"Таблица создана, но открыть ее не получилось:\n{error}",
                parent=self,
            )


if __name__ == "__main__":
    app = BillGeneratorApp()
    app.mainloop()
