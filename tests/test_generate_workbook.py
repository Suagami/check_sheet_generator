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
