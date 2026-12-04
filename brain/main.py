import os
import sys
import time
from typing import Dict, Optional
import serial

from llm_client import LLMClient
from memory import MemoryLibrarian

# --- НАСТРОЙКИ ПОДКЛЮЧЕНИЯ ---
# Автоматический выбор порта в зависимости от ОС (Windows или Linux)
DEFAULT_PORT = "COM3" if sys.platform.startswith("win") else "/dev/ttyUSB0"
SERIAL_PORT = os.getenv("SPUTNICA_PORT", DEFAULT_PORT)
BAUD_RATE = 9600  # Синхронизировано с новым скетчем sensors.ino

LOG_FILE = "sputnica.log"
AI_COOLDOWN_SEC = 7  # Минимальная пауза между запросами к нейросети


def log_and_print(message: str, is_ai_response: bool = False) -> None:
    """Выводит событие в консоль и дописывает его в файл лога с меткой времени."""
    timestamp = time.strftime("[%Y-%m-%d %H:%M:%S]")
    if is_ai_response:
        console_line = f"\n [СПУТНИЦА]: {message}\n"
        log_line = f"{timestamp} [СПУТНИЦА]: {message}\n"
    else:
        console_line = message
        log_line = f"{timestamp} {message}\n"

    print(console_line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(log_line)


class SputnicaSpine:
    """
    Контур 3.2: Динамический фильтр, обработка телеметрии Arduino и запуск сценариев.
    """

    def __init__(self) -> None:
        self.memory = MemoryLibrarian(memory_dir="car_memory")
        self.brain = LLMClient(
            api_url="http://localhost:1234/v1/chat/completions",
            model_name="gemma2-9b",
        )
        self.last_presence: Optional[str] = None
        self.last_sound: str = "LOW"
        self.last_request_time: float = 0.0

    def _can_trigger_ai(self) -> bool:
        """Проверяет, прошел ли кулдаун с момента последнего обращения к LLM."""
        return (time.time() - self.last_request_time) >= AI_COOLDOWN_SEC

    def _trigger_scenario(self, event_prompt: str, context_tag: str) -> None:
        """Собирает контекст из памяти и вызывает высший мозг (Gemma 2)."""
        self.last_request_time = time.time()
        log_and_print("[⚡ Рефлекс] Передача контекста высшему мозгу...")

        fact = self.memory.search(event_prompt)
        if fact:
            log_and_print("[ПАМЯТЬ] Найден релевантный факт на SSD.")

        reply = self.brain.generate_response(
            user_prompt=event_prompt,
            car_context=context_tag,
            memory_fact=fact,
        )
        if reply:
            log_and_print(reply, is_ai_response=True)

    def handle_serial_line(self, raw_line: str) -> None:
        """Разбирает входящую строку от Arduino (поддерживает и события, и пакеты)."""
        if not raw_line or ":" not in raw_line:
            return

        # 1. Обработка системных сообщений платы
        if raw_line.startswith("SYS:"):
            log_and_print(f"[ARDUINO] {raw_line}")
            return

        # 2. Обработка событийного протокола нового скетча (SOUND:HIGH / PRESENCE:NEAR)
        if ";" not in raw_line:
            key, val = raw_line.split(":", 1)
            key, val = key.strip(), val.strip()

            if key == "PRESENCE":
                self._process_presence(val, "[Салон Мустанга]")
            elif key == "SOUND":
                self._process_sound(val, "[Салон Мустанга]")
            return

        # 3. Обработка расширенного пакетного протокола (PRES:1;LIGHT:450;SOUND:120;ENG:0)
        sensors: Dict[str, str] = {}
        for pair in raw_line.split(";"):
            if ":" in pair:
                k, v = pair.split(":", 1)
                sensors[k.strip()] = v.strip()

        try:
            pres_val = sensors.get("PRES", "0")
            sound_val = int(sensors.get("SOUND", "0"))
            light_val = int(sensors.get("LIGHT", "500"))
            eng_val = sensors.get("ENG", "0")
        except ValueError:
            # Защита от битого пакета при помехах на линии
            return

        presence = "NEAR" if pres_val == "1" else "OUT_OF_RANGE"
        sound = "HIGH" if sound_val > 400 else ("MEDIUM" if sound_val > 250 else "LOW")
        env = "Ночь" if light_val < 300 else "День"
        motion = "В движении" if eng_val == "1" else "Парковка"
        context_tag = f"[{env}, {motion}]"

        self._process_presence(presence, context_tag)
        self._process_sound(sound, context_tag)

    def _process_presence(self, current_presence: str, context_tag: str) -> None:
        """Сценарии реакции на появление или уход водителя."""
        if current_presence == self.last_presence:
            return

        self.last_presence = current_presence
        if not self._can_trigger_ai():
            return

        if current_presence == "NEAR":
            log_and_print(f"[Датчик] Арс в салоне {context_tag}")
            self._trigger_scenario(
                "Арс сел в свой Мустанг, поприветствуй его с учетом обстановки.",
                context_tag,
            )
        elif current_presence == "CRITICAL":
            log_and_print(f"[Датчик] Критическое сближение с сенсором {context_tag}")
            self._trigger_scenario(
                "Арс наклонился совсем близко к панели приборов, отреагируй коротко.",
                context_tag,
            )
        elif current_presence == "OUT_OF_RANGE":
            log_and_print("[Датчик] Арс покинул салон.")
            self._trigger_scenario(
                "Арс вышел из машины, зафиксируй это короткой фразой.",
                context_tag,
            )

    def _process_sound(self, current_sound: str, context_tag: str) -> None:
        """Сценарии реакции на акустические триггеры."""
        if current_sound == "LOW":
            self.last_sound = "LOW"
            return

        if current_sound != self.last_sound and self._can_trigger_ai():
            self.last_sound = current_sound
            if current_sound == "HIGH":
                log_and_print(f"[Датчик] Резкий всплеск звука / вздох {context_tag}")
                self._trigger_scenario(
                    "В салоне Мустанга раздался резкий звук или тяжелый вздох. Отреагируй чутко и тихо.",
                    context_tag,
                )
            elif current_sound == "MEDIUM":
                log_and_print(f"[Датчик] Зафиксирован голос в салоне {context_tag}")
                self._trigger_scenario(
                    "В салоне Мустанга кто-то заговорил, поддержи диалог.",
                    context_tag,
                )

    def run(self) -> None:
        """Главный цикл опроса последовательного порта."""
        log_and_print("\n[СТАРТ] Активация Спинного Мозга Спутницы v3.2...")
        log_and_print(f"[ПАМЯТЬ] Загружено тем из SSD: {len(self.memory.index)}")
        arduino: Optional[serial.Serial] = None

        try:
            log_and_print(f"[ЖЕЛЕЗО] Подключение к {SERIAL_PORT} ({BAUD_RATE} baud)...")
            arduino = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
            time.sleep(2)  # Даем плате перезагрузиться после открытия порта
            log_and_print("[УСПЕХ] Контур замкнут. Слушаем датчики...\n")

            while True:
                if arduino.in_waiting > 0:
                    line = arduino.readline().decode("utf-8", errors="ignore").strip()
                    self.handle_serial_line(line)
                time.sleep(0.05)

        except KeyboardInterrupt:
            log_and_print("\n[СИСТЕМА] Остановка пользователем (Ctrl+C).")
        except Exception as e:
            log_and_print(f"\n[Критический сбой железа]: {e}")
        finally:
            if arduino and arduino.is_open:
                arduino.close()
                log_and_print(f"[СИСТЕМА] Порт {SERIAL_PORT} безопасно закрыт.")


if __name__ == "__main__":
    spine = SputnicaSpine()
    spine.run()
