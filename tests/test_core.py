import os
import sys
from unittest.mock import patch

# Добавляем папку brain в пути поиска модулей Python
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../brain")))

from memory import MemoryLibrarian
from main import SputnicaSpine


def test_memory_finds_fact_by_tag(tmp_path):
    """Проверяем, что библиотекарь находит факт по ключевому слову без учета регистра."""
    test_file = tmp_path / "mustang.txt"
    test_file.write_text("# tags: мустанг, форд\nДвигатель V8 в отличном состоянии.", encoding="utf-8")

    librarian = MemoryLibrarian(memory_dir=str(tmp_path))
    result = librarian.search("Как там мой МУСТАНГ?")

    assert result == "Двигатель V8 в отличном состоянии."


def test_memory_returns_none_if_no_match(tmp_path):
    """Проверяем, что при отсутствии совпадений возвращается None."""
    librarian = MemoryLibrarian(memory_dir=str(tmp_path))
    assert librarian.search("Какая сегодня погода?") is None


def test_spine_ignores_corrupted_packet():
    """Проверяем, что парсер не падает при получении битых данных с COM-порта."""
    spine = SputnicaSpine()
    # Передаем мусор вместо числа — тест пройдет, если программа не выбросит ошибку
    spine.handle_serial_line("PRES:1;SOUND:broken_data;LIGHT:500")


def test_spine_triggers_scenario_on_presence():
    """Проверяем, что при появлении водителя (PRESENCE:NEAR) вызывается сценарий."""
    spine = SputnicaSpine()
    with patch.object(spine, "_trigger_scenario") as mock_trigger:
        spine.handle_serial_line("PRESENCE:NEAR")
        mock_trigger.assert_called_once()
