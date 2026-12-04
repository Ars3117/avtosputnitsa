import os
from typing import Dict, List, Optional


class MemoryLibrarian:
    """
    Контур 3.1: Библиотекарь долгосрочной памяти.
    Сканирует текстовые файлы на SSD и подбирает исторический контекст по триггерам.
    """

    def __init__(self, memory_dir: str = "car_memory") -> None:
        self.memory_dir = memory_dir
        # Словарь вида: {("мустанг", "форд"): "путь_к_файлу.txt"}
        self.index: Dict[tuple, str] = {}
        self._ensure_memory_dir()
        self.reload_index()

    def _ensure_memory_dir(self) -> None:
        """Создает папку памяти и демонстрационный файл, если их еще нет."""
        if not os.path.exists(self.memory_dir):
            os.makedirs(self.memory_dir)
            demo_file = os.path.join(self.memory_dir, "car_info.txt")
            with open(demo_file, "w", encoding="utf-8") as f:
                f.write("# tags: машина, мустанг, форд, mustang, тачка, авто\n")
                f.write("Автомобиль Арса — Ford Mustang. Надежный зверь с характером.\n")

    def reload_index(self) -> None:
        """Сканирует папку памяти и собирает индекс триггерных слов из первых строк файлов."""
        self.index.clear()
        if not os.path.isdir(self.memory_dir):
            return

        for filename in os.listdir(self.memory_dir):
            if not filename.endswith(".txt"):
                continue

            file_path = os.path.join(self.memory_dir, filename)
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    first_line = f.readline().strip().lower()
                    if first_line.startswith("# tags:"):
                        raw_tags = first_line.replace("# tags:", "").split(",")
                        tags = tuple(t.strip() for t in raw_tags if t.strip())
                        if tags:
                            self.index[tags] = file_path
            except OSError as e:
                print(f"[ПАМЯТЬ] Ошибка чтения заголовка {filename}: {e}")

    def search(self, prompt_text: str) -> Optional[str]:
        """Ищет совпадения по триггерам в запросе и возвращает текст факта без строки тегов."""
        prompt_lower = prompt_text.lower()

        for keywords, file_path in self.index.items():
            if any(word in prompt_lower for word in keywords):
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        lines = f.readlines()
                        # Пропускаем первую техническую строку с тегами (# tags:)
                        content_lines = [
                            line for line in lines if not line.strip().lower().startswith("# tags:")
                        ]
                        return "".join(content_lines).strip()
                except OSError as e:
                    print(f"[ПАМЯТЬ] Не удалось прочитать файл {file_path}: {e}")
                    return None

        return None


# Небольшой блок для быстрой проверки модуля отдельно от всей системы
if __name__ == "__main__":
    librarian = MemoryLibrarian()
    print(f"Загружено тем в память: {len(librarian.index)}")
    fact = librarian.search("Как там мой Мустанг сегодня?")
    print(f"Найденный факт: {fact}")
