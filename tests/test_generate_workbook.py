from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from xlsxwriter.worksheet import Worksheet

from generate_workbook import BillWorkBookGenerator, TOTAL_SHEET_DESCRIPTION
from models import get_people_from_input, People


@pytest.fixture
def path(tmp_path) -> Path:
    return tmp_path / "test.xlsx"


@pytest.fixture
def generator(people: People, path: Path) -> BillWorkBookGenerator:
    return BillWorkBookGenerator(people, path)


@pytest.fixture
def ws(generator: BillWorkBookGenerator) -> Worksheet:
    return generator.wb.add_worksheet("Test")


def test_bill_workbook_generator(generator: BillWorkBookGenerator, path: Path):
    generator.generate()

    assert path.is_file()


def test_bill_workbook_generator_with_multiple_pairs(path: Path):
    people = get_people_from_input("1,2+3,4,5+6")
    generator = BillWorkBookGenerator(people, path)

    generator.generate()

    assert path.is_file()


def test_personal_table_keeps_totals_outside_filter_and_checks_all_participants(
    path: Path,
):
    people = get_people_from_input("Цена,О'Нил")
    BillWorkBookGenerator(people, path).generate()
    namespace = {"xlsx": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

    with ZipFile(path) as workbook:
        summary = ElementTree.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
        personal = ElementTree.fromstring(workbook.read("xl/worksheets/sheet2.xml"))
        table = ElementTree.fromstring(workbook.read("xl/tables/table1.xml"))

    assert table.get("ref") == "A2:I1000"
    assert table.find("xlsx:autoFilter", namespace).get("ref") == "A2:I1000"
    assert personal.find(".//xlsx:pane", namespace).get("topLeftCell") == "B3"
    assert personal.find(".//xlsx:conditionalFormatting", namespace).get("sqref") == (
        "A3:A1000"
    )

    columns = table.findall(".//xlsx:tableColumn", namespace)
    assert [column.get("name") for column in columns[1:5]] == [
        "Цена",
        "Проверка",
        "Цена (2)",
        "О'Нил",
    ]
    status = columns[2].findtext("xlsx:calculatedColumnFormula", namespaces=namespace)
    assert "COUNTIF([[#This Row],[Цена (2)]:[О''Нил]],TRUE)" in status
    for fragment in ("Никто не взял", "Не совпадает", "ОК", 'FIND("×"'):
        assert fragment in status
    assert (
        personal.findtext('.//xlsx:c[@r="C1000"]/xlsx:f', namespaces=namespace)
        == status
    )
    assert personal.find('.//xlsx:c[@r="E1000"]', namespace).get("t") == "b"
    assert (
        personal.findtext('.//xlsx:c[@r="D1"]/xlsx:f', namespaces=namespace)
        == f"SUM({table.get('name')}[Доля Цена])"
    )
    assert any(
        "'О''Нил'!$D$1" in formula.text
        for formula in summary.findall(".//xlsx:f", namespace)
    )


def test_bill_workbook_generator_merges_pair_cells(path: Path):
    people = get_people_from_input("1,2+3,4,5+6")
    generator = BillWorkBookGenerator(people, path)

    generator.generate()

    with ZipFile(path) as workbook:
        sheet_xml = workbook.read("xl/worksheets/sheet1.xml")
    sheet = ElementTree.fromstring(sheet_xml)
    namespace = {"xlsx": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    merged_ranges = {
        merge_cell.attrib["ref"]
        for merge_cell in sheet.findall(".//xlsx:mergeCell", namespace)
    }

    assert {
        "C5:C6",
        "D4:E4",
        "F5:F6",
        "D7:E7",
        "G5:H6",
        "D8:E9",
        "C8:C9",
        "G4:H4",
        "F8:F9",
        "G7:H7",
    }.issubset(merged_ranges)


def test_bill_workbook_generator_adds_description(path: Path):
    people = get_people_from_input("1,2,3")
    generator = BillWorkBookGenerator(people, path)

    generator.generate()

    with ZipFile(path) as workbook:
        shared_strings_xml = workbook.read("xl/sharedStrings.xml")
    shared_strings = ElementTree.fromstring(shared_strings_xml)
    namespace = {"xlsx": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    strings = [
        text.text
        for text in shared_strings.findall(".//xlsx:t", namespace)
        if text.text
    ]

    assert TOTAL_SHEET_DESCRIPTION in strings


@pytest.mark.parametrize("row, format_color", ((0, "FFFFFF"), (1, "E0F7FA")))
def test_get_ok_format_success(
    generator: BillWorkBookGenerator, row: int, format_color: str
):
    ok_format = generator.get_ok_format(row)

    assert format_color in str(ok_format.bg_color)


def test_get_ok_format_fails(generator: BillWorkBookGenerator):
    with pytest.raises(ValueError):
        generator.get_ok_format(-1)


@pytest.mark.parametrize(
    "row, col, expected",
    ((0, 0, "A1"), (50, 50, "AY51"), (327, 500, "SG328")),
)
def test_get_cell(generator: BillWorkBookGenerator, row: int, col: int, expected: str):
    cell = generator.get_cell(col, row)

    assert cell == expected


def test_get_cell_fails(generator: BillWorkBookGenerator):
    with pytest.raises(ValueError):
        generator.get_cell(-1, -1)
