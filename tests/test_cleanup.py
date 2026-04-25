from pathlib import Path

from config.settings import settings
from services.file_cleanup import cleanup_input, cleanup_output, cleanup_temp_files


def test_cleanup_temp_files_removes_files(tmp_path):
    original_temp = settings.temp_dir
    settings.temp_dir = str(tmp_path)
    try:
        a = tmp_path / "a.tmp"
        b = tmp_path / "b.tmp"
        a.write_text("x", encoding="utf-8")
        b.write_text("y", encoding="utf-8")
        cleanup_temp_files()
        assert not a.exists()
        assert not b.exists()
    finally:
        settings.temp_dir = original_temp


def test_cleanup_input_and_output_remove_files(tmp_path):
    input_file = tmp_path / "input.ogg"
    output_file = tmp_path / "output.ogg"
    input_file.write_text("in", encoding="utf-8")
    output_file.write_text("out", encoding="utf-8")

    cleanup_input(str(input_file))
    cleanup_output(str(output_file))

    assert not input_file.exists()
    assert not output_file.exists()
