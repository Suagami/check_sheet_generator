from pathlib import Path

from xlsxwriter.format import Format
from xlsxwriter.utility import quote_sheetname
from xlsxwriter.worksheet import Worksheet

from models import People, Person
import xlsxwriter

MAX_PERSONAL_SHEET_ROWS = 1000
TOTAL_SHEET_DESCRIPTION = (
    "Каждый заполняет свои чеки в своём листе\n"
    "(в том, который назван его именем), потом\n"
    "тот кто потреблял так сказать товар или\n"
    "услугу, ставит в этом чеке галочку на\n"
    "пересечении себя и этой позиции\n\n"
    "И в итоге, если все все проставят, на данном\n"
    "листе будет указано кто кому сколько должен"
)


class BillWorkBookGenerator:
    def __init__(self, people: People, path: Path):
        self.people = people

        self.wb = xlsxwriter.Workbook(path)

        self.header_format = self.wb.add_format(
            {
                "bg_color": "#BDBDBD",
                "bold": True,
                "align": "center",
                "valign": "vcenter",
            }
        )
        self.header_format_blue = self.wb.add_format(
            {
                "bg_color": "#4DD0E1",
                "bold": True,
                "align": "center",
                "valign": "vcenter",
            }
        )
        self.bold_format = self.wb.add_format(
            {
                "bold": True,
                "align": "center",
                "valign": "vcenter",
                "font_size": 30,
                "border": 1,
            }
        )
        self.bold_rotated_format = self.wb.add_format(
            {
                "bold": True,
                "align": "center",
                "valign": "vcenter",
                "font_size": 30,
                "border": 1,
                "rotation": 90,
            }
        )
        self.debt_format = self.wb.add_format(
            {
                "bg_color": "#FCE8B2",
            }
        )
        self.ok_format_0 = self.wb.add_format(
            {
                "bg_color": "#FFFFFF",
                "border": 1,
                "align": "center",
                "valign": "vcenter",
            }
        )
        self.ok_format_1 = self.wb.add_format(
            {
                "bg_color": "#E0F7FA",
                "border": 1,
                "align": "center",
                "valign": "vcenter",
            }
        )
        self.default_format = self.wb.add_format(
            {
                "bg_color": "#FFFFFF",
                "border": 1,
                "align": "center",
                "valign": "vcenter",
            }
        )
        self.green_format = self.wb.add_format(
            {
                "bg_color": "#B7E1CD",
                "border": 1,
                "align": "center",
                "valign": "vcenter",
            }
        )
        self.red_format = self.wb.add_format(
            {
                "bg_color": "#F4C7C3",
                "border": 1,
                "align": "center",
                "valign": "vcenter",
            }
        )
        self.description_format = self.wb.add_format(
            {
                "align": "left",
                "valign": "top",
                "text_wrap": True,
            }
        )

    def generate(self) -> None:
        """Создание и заполнение книги Excel для расчета чеков"""

        ws = self.wb.add_worksheet("Свод")

        for person in self.people.people_mapping.values():
            self.generate_personal_sheet(person)
        self.generate_total_sheet(ws)

        self.wb.close()

    def get_ok_format(self, row_number: int) -> Format:
        """Получение формата для таблицы Кто/Кому для чередования цветов строк"""
        if row_number < 0:
            raise ValueError("row_number must be >= 0")
        return self.ok_format_0 if row_number % 2 == 0 else self.ok_format_1

    def generate_total_sheet(self, ws: Worksheet) -> None:
        """Заполнение листа Свод"""

        ws.set_default_row(25)

        self.fill_total_table(ws)
        self.fill_calculated_table(ws)
        self.fill_description(ws)

    def fill_description(self, ws: Worksheet) -> None:
        description_col = self.people.count() + 3

        ws.set_column(description_col, description_col + 3, width=18)
        ws.merge_range(
            5,
            description_col,
            11,
            description_col + 3,
            TOTAL_SHEET_DESCRIPTION,
            self.description_format,
        )

    def fill_total_table(self, ws: Worksheet) -> None:
        """Заполнение таблицы Кто/Кому"""

        ws.merge_range(1, 1, 1, self.people.count() + 1, "КОМУ", self.bold_format)

        ws.merge_range(
            2, 0, self.people.count() + 2, 0, "КТО", self.bold_rotated_format
        )

        for i, i_person in enumerate(self.people.people_mapping.values()):
            ws.write(2, 2 + i, i_person.name, self.header_format)
            ws.write(3 + i, 1, i_person.name, self.get_ok_format(i))

            if self.people.is_person_first_in_pair(i_person.id):
                self.fill_pair_cells(ws, i, i_person)
            elif self.people.is_person_second_in_pair(i_person.id):
                continue
            else:
                self.fill_common_cells(ws, i, i_person)

    def fill_calculated_table(self, ws: Worksheet):
        """Заполнение таблицы Чеки"""

        # фикс, что слово Поделено не влезает в колонку
        ws.set_column("C:C", width=11)

        ws.merge_range(
            2 + self.people.count() + 2,
            0,
            2 + self.people.count() + 2,
            3,
            "ЧЕКИ",
            self.bold_format,
        )
        ws.write_string(2 + self.people.count() + 3, 1, "Сумма", self.header_format)
        ws.write_string(2 + self.people.count() + 3, 2, "Поделено", self.header_format)
        ws.write_string(2 + self.people.count() + 3, 3, "Осталось", self.header_format)

        last_bill_column = self.number_to_column_name(3 + self.people.count())
        for i, i_person in enumerate(self.people.people_mapping.values()):
            row = 2 + self.people.count() + 4 + i

            ws.write_string(row, 0, i_person.name, self.default_format)

            sheet = quote_sheetname(i_person.name)
            cost_formula = f"={sheet}!$B$1"
            calculated_formula = f"=SUM({sheet}!$D$1:${last_bill_column}$1)"
            not_calculated_formula = f"=ROUND($B{row + 1}-$C{row + 1}, 2)"

            ws.write_formula(row, 1, cost_formula, self.ok_format_0)
            ws.write_formula(row, 2, calculated_formula, self.ok_format_0)
            ws.write_formula(row, 3, not_calculated_formula, self.ok_format_0)

            self.fill_conditional_not_calculated_format(ws, row)

    def fill_conditional_debt_format(self, ws: Worksheet, row: int, col: int) -> None:
        """Условное форматирование для таблицы Кто/Кому"""

        ws.conditional_format(
            self.get_cell(col, row),
            {"type": "cell", "criteria": ">", "value": 0, "format": self.debt_format},
        )

    def fill_conditional_not_calculated_format(self, ws: Worksheet, row: int):
        """Условное форматирование для таблицы Чеки"""

        range_str = f"{self.get_cell(0, row)}:{self.get_cell(3, row)}"
        ws.conditional_format(
            range_str,
            {
                "type": "formula",
                "criteria": f"=$D${row + 1}=0",
                "format": self.green_format,
            },
        )
        ws.conditional_format(
            range_str,
            {
                "type": "formula",
                "criteria": f"=$D${row + 1}>0",
                "format": self.red_format,
            },
        )

    def fill_common_cells(self, ws: Worksheet, i: int, i_person: Person):
        """Заполнение ячеек таблицы Кто/Кому для стандартных случаев"""

        i_sheet = quote_sheetname(i_person.name)
        for j, j_person in enumerate(self.people.people_mapping.values()):
            if j < i:
                continue
            if i == j:
                ws.write(3 + i, 2 + i, "-", self.get_ok_format(i))
                continue
            if self.people.is_person_in_pair(j_person.id):
                continue
            i_bill_col = self.number_to_column_name(3 + i + 1)
            j_bill_col = self.number_to_column_name(3 + j + 1)
            j_sheet = quote_sheetname(j_person.name)

            row_subformula = f"{j_sheet}!${i_bill_col}$1-{i_sheet}!${j_bill_col}$1"
            ws.write_formula(
                3 + i,
                2 + j,
                f"=IF(({row_subformula})<0,0,{row_subformula})",
                self.get_ok_format(i),
            )
            self.fill_conditional_debt_format(ws, 3 + i, 2 + j)

            col_subformula = f"{i_sheet}!${j_bill_col}$1-{j_sheet}!${i_bill_col}$1"
            ws.write_formula(
                3 + j,
                2 + i,
                f"=IF(({col_subformula})<0,0,{col_subformula})",
                self.get_ok_format(j),
            )
            self.fill_conditional_debt_format(ws, 3 + j, 2 + i)

    def fill_pair_cells(self, ws: Worksheet, i: int, i_person: Person):
        """Заполнение ячеек таблицы Кто/Кому для пар с общим бюджетом"""

        first_bill_col = self.number_to_column_name(3 + i + 1)
        second_bill_col = self.number_to_column_name(3 + i + 1 + 1)
        second_person = self.people.get_second_from_pair(i_person.id)
        first_sheet = quote_sheetname(i_person.name)
        second_sheet = quote_sheetname(second_person.name)
        for j, j_person in enumerate(self.people.people_mapping.values()):
            if i == j:
                ws.merge_range(
                    3 + i, 2 + i, 3 + i + 1, 2 + i + 1, "-", self.get_ok_format(i)
                )
                continue
            if j == i + 1:
                continue
            if j < i and self.people.is_person_in_pair(j_person.id):
                continue

            j_bill_col = self.number_to_column_name(3 + j + 1)
            if self.people.is_person_second_in_pair(j_person.id):
                continue

            j_sheet = quote_sheetname(j_person.name)
            if self.people.is_person_first_in_pair(j_person.id):
                j_second_bill_col = self.number_to_column_name(3 + j + 1 + 1)
                j_second_person = self.people.get_second_from_pair(j_person.id)
                j_second_sheet = quote_sheetname(j_second_person.name)

                row_subformula = (
                    f"{j_sheet}!${first_bill_col}$1+{j_sheet}!${second_bill_col}$1"
                    f"+{j_second_sheet}!${first_bill_col}$1+{j_second_sheet}!${second_bill_col}$1"
                    f"-{first_sheet}!${j_bill_col}$1-{first_sheet}!${j_second_bill_col}$1"
                    f"-{second_sheet}!${j_bill_col}$1-{second_sheet}!${j_second_bill_col}$1"
                )
                ws.merge_range(
                    3 + i,
                    2 + j,
                    3 + i + 1,
                    2 + j + 1,
                    f"=IF(({row_subformula})<0,0,{row_subformula})",
                    self.get_ok_format(i),
                )
                self.fill_conditional_debt_format(ws, 3 + i, 2 + j)

                col_subformula = (
                    f"{first_sheet}!${j_bill_col}$1+{first_sheet}!${j_second_bill_col}$1"
                    f"+{second_sheet}!${j_bill_col}$1+{second_sheet}!${j_second_bill_col}$1"
                    f"-{j_sheet}!${first_bill_col}$1-{j_sheet}!${second_bill_col}$1"
                    f"-{j_second_sheet}!${first_bill_col}$1-{j_second_sheet}!${second_bill_col}$1"
                )
                ws.merge_range(
                    3 + j,
                    2 + i,
                    3 + j + 1,
                    2 + i + 1,
                    f"=IF(({col_subformula})<0,0,{col_subformula})",
                    self.get_ok_format(j),
                )
                self.fill_conditional_debt_format(ws, 3 + j, 2 + i)
                continue

            row_subformula = (
                f"{j_sheet}!${first_bill_col}$1+{j_sheet}!${second_bill_col}$1"
                f"-{first_sheet}!${j_bill_col}$1-{second_sheet}!${j_bill_col}$1"
            )
            ws.merge_range(
                3 + i,
                2 + j,
                3 + i + 1,
                2 + j,
                f"=IF(({row_subformula})<0,0,{row_subformula})",
                self.get_ok_format(i),
            )
            self.fill_conditional_debt_format(ws, 3 + i, 2 + j)

            col_subformula = (
                f"{first_sheet}!${j_bill_col}$1+{second_sheet}!${j_bill_col}$1"
                f"-{j_sheet}!${first_bill_col}$1-{j_sheet}!${second_bill_col}$1"
            )
            ws.merge_range(
                3 + j,
                2 + i,
                3 + j,
                2 + i + 1,
                f"=IF(({col_subformula})<0,0,{col_subformula})",
                self.get_ok_format(j),
            )
            self.fill_conditional_debt_format(ws, 3 + j, 2 + i)

    def generate_personal_sheet(self, person: Person) -> None:
        """Заполнение персонального листа"""

        ws = self.wb.add_worksheet(person.name)
        table_name = f"Bill_{person.id.hex}"
        participants = [member.name for member in self.people.people_mapping.values()]
        headers = self.personal_table_headers(participants)
        first_checkbox = 3
        after_checkboxes = first_checkbox + len(participants)
        first_share = after_checkboxes + 2
        checkbox_refs = [
            self.table_column_ref(header)
            for header in headers[first_checkbox:after_checkboxes]
        ]
        checkbox_range = checkbox_refs[0]
        if len(checkbox_refs) > 1:
            checkbox_range += f":{checkbox_refs[-1]}"
        checked = f"COUNTIF([[#This Row],{checkbox_range}],TRUE)"
        price = "[[#This Row],[Цена]]"
        title = "[[#This Row],[Название]]"
        expected = f'IFERROR(--LEFT({title},FIND("×",{title})-1),1)'
        unassigned = "⚠️ Никто не взял"
        status = (
            f'=IF(OR({price}="",AND({title}="",{price}=0)),"",'
            f'IF({checked}=0,"{unassigned}",IF({checked}={expected},"✅ ОК",'
            f'"⚠️ Не совпадает: надо "&{expected}&" отмечено "&{checked})))'
        )

        columns = [{"header": header} for header in headers]
        columns[2]["formula"] = status
        for offset, checkbox_ref in enumerate(checkbox_refs):
            columns[first_share + offset]["formula"] = (
                f"=IF([[#This Row],{checkbox_ref}],{price}/{checked},0)"
            )
        ws.add_table(
            1,
            0,
            MAX_PERSONAL_SHEET_ROWS - 1,
            len(columns) - 1,
            {"name": table_name, "style": "Table Style Light 1", "columns": columns},
        )

        ws.write_string(0, 0, "Итого", self.header_format)
        ws.write_formula(0, 1, f"=SUM({table_name}[Цена])", self.header_format)
        for offset, header in enumerate(headers[first_share:]):
            share_ref = self.table_column_ref(header)
            ws.write_formula(
                0,
                first_checkbox + offset,
                f"=SUM({table_name}{share_ref})",
                self.header_format,
            )
        for row in range(2, MAX_PERSONAL_SHEET_ROWS):
            ws.write_number(row, 1, 0)
            ws.write_formula(row, 2, status, value="")
            for col in range(first_checkbox, after_checkboxes):
                ws.insert_checkbox(row, col, False)

        ws.set_column(0, 0, width=44)
        ws.set_column(1, 1, width=14)
        ws.set_column(2, 2, width=47)
        checkbox_headers = headers[first_checkbox:after_checkboxes]
        for col, header in enumerate(checkbox_headers, start=first_checkbox):
            ws.set_column(col, col, width=max(12, len(header) + 4))
        ws.set_column(after_checkboxes, first_share - 1, options={"hidden": True})
        ws.freeze_panes(2, 1)
        ws.conditional_format(
            2,
            0,
            MAX_PERSONAL_SHEET_ROWS - 1,
            0,
            {
                "type": "formula",
                "criteria": f'=$C3="{unassigned}"',
                "format": self.red_format,
            },
        )

    @staticmethod
    def personal_table_headers(participants: list[str]) -> list[str]:
        """Заголовки столбцов таблицы Excel должны быть уникальными."""
        headers = ["Название", "Цена", "Проверка"]
        used = {header.casefold() for header in headers}
        extra_headers = ["Столбец 1", "Столбец 2"]
        share_headers = [f"Доля {name}" for name in participants]
        for label in [*participants, *extra_headers, *share_headers]:
            header = label
            suffix = 2
            while header.casefold() in used:
                header = f"{label} ({suffix})"
                suffix += 1
            headers.append(header)
            used.add(header.casefold())
        return headers

    @staticmethod
    def table_column_ref(header: str) -> str:
        escaped = "".join(f"'{char}" if char in "[]#'@" else char for char in header)
        return f"[{escaped}]"

    @staticmethod
    def number_to_column_name(n: int) -> str:
        """Преобразует номер колонки (1,2,3,..) в название (A,B,...,AA,..)."""

        result = []

        while n > 0:
            n, remainder = divmod(n - 1, 26)
            result.append(chr(65 + remainder))

        return "".join(reversed(result))

    def get_cell(self, col: int, row: int) -> str:
        """Получение названия ячейки для формул из численного представления строки и колонки"""

        if col < 0 or row < 0:
            raise ValueError("row_number and col_number must be > 0")

        return f"{self.number_to_column_name(col + 1)}{row + 1}"
