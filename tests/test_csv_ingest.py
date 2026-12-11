from __future__ import annotations

import pytest

from emoscope.csv_ingest import (
    CsvRow,
    CsvValidationError,
    parse_csv,
    parse_pasted_comments,
)


class TestParseCsv:
    def test_valid_csv(self, sample_csv):
        rows = parse_csv(sample_csv)
        assert len(rows) == 2
        assert rows[0].id == "1"
        assert rows[1].text.startswith("Llevo 40")

    def test_utf8_bom(self):
        rows = parse_csv("\ufeffid,text\n1,Hola\n".encode("utf-8"))
        assert rows[0].id == "1"

    def test_uppercase_headers(self):
        rows = parse_csv(b"ID,TEXT\n1,Hola\n")
        assert rows[0].text == "Hola"

    def test_extra_columns_are_ignored(self):
        rows = parse_csv(b"id,text,source\n1,Hola,web\n")
        assert rows[0].id == "1"

    def test_reordered_columns(self):
        rows = parse_csv(b"text,id\nHola,1\n")
        assert rows[0].id == "1"

    def test_quoted_comma_and_newline(self):
        rows = parse_csv(b'id,text\n1,"Hola, mundo\ny gracias"\n')
        assert "Hola, mundo" in rows[0].text

    def test_empty_file(self):
        with pytest.raises(CsvValidationError, match="vacío"):
            parse_csv(b"")

    def test_whitespace_file(self):
        with pytest.raises(CsvValidationError, match="vacío"):
            parse_csv(b"   \n\n")

    def test_missing_headers(self):
        with pytest.raises(CsvValidationError, match="Faltan columnas"):
            parse_csv(b"a,b\n1,2\n")

    def test_missing_text_header(self):
        with pytest.raises(CsvValidationError, match="text"):
            parse_csv(b"id,comment\n1,Hola\n")

    def test_missing_id_header(self):
        with pytest.raises(CsvValidationError, match="id"):
            parse_csv(b"comment,text\n1,Hola\n")

    def test_duplicate_header(self):
        with pytest.raises(CsvValidationError, match="duplicada"):
            parse_csv(b"id,text,text\n1,Hola,Adios\n")

    def test_empty_id(self):
        with pytest.raises(CsvValidationError, match="id vacío"):
            parse_csv(b"id,text\n,Hola\n")

    def test_empty_text(self):
        with pytest.raises(CsvValidationError, match="text vacío"):
            parse_csv(b"id,text\n1,\n")

    def test_duplicate_id(self):
        with pytest.raises(CsvValidationError, match="duplicado"):
            parse_csv(b"id,text\n1,Hola\n1,Adios\n")

    def test_too_long_id(self):
        with pytest.raises(CsvValidationError, match="id demasiado"):
            parse_csv(b"id,text\n" + b"x" * 65 + b",Hola\n")

    def test_too_long_text(self):
        with pytest.raises(CsvValidationError, match="supera"):
            parse_csv(b"id,text\n1," + b"x" * 21 + b"\n", max_text_length=20)

    def test_max_rows(self):
        with pytest.raises(CsvValidationError, match="máximo"):
            parse_csv(b"id,text\n1,Uno\n2,Dos\n", max_rows=1)

    def test_max_rows_zero(self):
        with pytest.raises(CsvValidationError, match="max_rows"):
            parse_csv(b"id,text\n1,Uno\n", max_rows=0)

    def test_max_text_length_zero(self):
        with pytest.raises(CsvValidationError, match="max_text_length"):
            parse_csv(b"id,text\n1,Uno\n", max_text_length=0)

    def test_invalid_encoding(self):
        with pytest.raises(CsvValidationError, match="UTF-8"):
            parse_csv(b"id,text\n1,\xff\n")

    def test_nul_byte(self):
        with pytest.raises(CsvValidationError, match="NUL"):
            parse_csv(b"id,text\n1,Hola\x00mundo\n")

    def test_blank_rows_are_skipped(self):
        rows = parse_csv(b"id,text\n1,Hola\n\n2,Adios\n")
        assert [row.id for row in rows] == ["1", "2"]

    def test_no_data_rows(self):
        with pytest.raises(CsvValidationError, match="no contiene filas"):
            parse_csv(b"id,text\n")

    def test_text_input(self):
        rows = parse_csv("id,text\n1,Hola\n")
        assert rows[0].text == "Hola"

    def test_invalid_input_type(self):
        with pytest.raises(CsvValidationError, match="bytes o texto"):
            parse_csv(123)

    def test_custom_limits(self):
        rows = parse_csv(b"id,text\n1,Hola\n", max_rows=10, max_text_length=100)
        assert len(rows) == 1


class TestCsvRow:
    def test_empty_id(self):
        with pytest.raises(CsvValidationError):
            CsvRow("", "Hola")

    def test_empty_text(self):
        with pytest.raises(CsvValidationError):
            CsvRow("1", "   ")


class TestParsePastedComments:
    def test_keeps_order_and_skips_blank_lines(self):
        rows = parse_pasted_comments("Primero\n\n   \nSegundo\nTercero\n")

        assert [row.text for row in rows] == ["Primero", "Segundo", "Tercero"]

    def test_trims_each_line(self):
        rows = parse_pasted_comments("  Hola mundo  \n")

        assert rows[0].text == "Hola mundo"

    def test_generates_unique_non_empty_ids(self):
        rows = parse_pasted_comments("Uno\nDos\nTres\n")

        ids = [row.id for row in rows]
        assert all(ids)
        assert len(set(ids)) == len(ids)
        assert all(len(value) <= 64 for value in ids)

    def test_ids_differ_between_calls(self):
        first = parse_pasted_comments("Mismo texto\n")[0].id
        second = parse_pasted_comments("Mismo texto\n")[0].id

        assert first != second

    def test_empty_input(self):
        with pytest.raises(CsvValidationError, match="No hay comentarios"):
            parse_pasted_comments("\n   \n\t\n")

    def test_too_many_lines(self):
        with pytest.raises(CsvValidationError, match="máximo"):
            parse_pasted_comments("Uno\nDos\nTres\n", max_rows=2)

    def test_line_too_long(self):
        with pytest.raises(CsvValidationError, match="supera"):
            parse_pasted_comments("x" * 21, max_text_length=20)

    def test_nul_byte(self):
        with pytest.raises(CsvValidationError, match="NUL"):
            parse_pasted_comments("Hola\x00mundo\n")

    def test_invalid_input_type(self):
        with pytest.raises(CsvValidationError, match="texto"):
            parse_pasted_comments(123)

    def test_invalid_limits(self):
        with pytest.raises(CsvValidationError, match="max_rows"):
            parse_pasted_comments("Hola\n", max_rows=0)
        with pytest.raises(CsvValidationError, match="max_text_length"):
            parse_pasted_comments("Hola\n", max_text_length=0)
