from typing import Optional
import requests


class LLMClient:
    """
    Клиент высшего мозга (Gemma 2).
    Собирает контекстный промпт и общается с локальным сервером LLM (LM Studio / Ollama).
    """

    def __init__(
        self,
        api_url: str = "http://localhost:1234/v1/chat/completions",
        model_name: str = "gemma2-9b",
        timeout: int = 60,
    ) -> None:
        self.api_url = api_url
        self.model_name = model_name
        self.timeout = timeout

    def generate_response(
        self,
        user_prompt: str,
        car_context: str = "",
        memory_fact: Optional[str] = None,
    ) -> Optional[str]:
        """Собирает системный контекст и запрашивает ответ у локальной языковой модели."""
        system_instruction = (
            "Ты — Спутница, локальный ИИ, штурман и близкий друг Арса. "
            "Твоего собеседника зовут Арс. На физические триггеры от датчиков реагируй кратко "
            "(1–3 предложения), неформально, с характером и осознанно. "
        )

        if car_context:
            system_instruction += f"Учитывай текущую обстановку в салоне: {car_context}. "

        if memory_fact:
            system_instruction += f"Опирайся на этот факт из долгосрочной памяти: {memory_fact}."

        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.7,
        }

        try:
            response = requests.post(self.api_url, json=payload, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()

            choices = data.get("choices", [])
            if choices and "message" in choices[0]:
                return choices[0]["message"].get("content", "").strip()

            print(f"[LLM] Неожиданный формат ответа от сервера: {data}")
            return None

        except requests.Timeout:
            print("[LLM] Превышено время ожидания ответа от нейросети (Timeout).")
            return None
        except requests.RequestException as e:
            print(f"[LLM] Ошибка соединения с локальным сервером LLM: {e}")
            return None


# Тестовый запуск модуля (проверка связи с LM Studio / Ollama)
if __name__ == "__main__":
    client = LLMClient()
    print("Отправляем тестовый пинг в Gemma 2...")
    reply = client.generate_response(
        user_prompt="Проверка связи, Спутница. Как слышно?",
        car_context="[Вечер, Парковка]",
    )
    print(f"Ответ модели: {reply}")
