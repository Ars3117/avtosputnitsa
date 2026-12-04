/*
 * Проект "Автоспутница" (ASIADA Core Engine) - Сенсорный модуль (Arduino)
 * Объединенный контур:
 * 1. "Уши" (MAX9814): автокалибровка нуля, измерение Peak-to-Peak с гистерезисом.
 * 2. "Глаза" (HC-SR04): неблокирующий контроль дистанции/присутствия.
 * Протокол вывода в Serial (9600 baud):
 *   SYS:READY / SOUND:LOW|MEDIUM|HIGH / PRESENCE:OUT_OF_RANGE|NEAR|CRITICAL
 */

// --- НАСТРОЙКА ПИНОВ ---
const int ULTRA_TRIG = 2;       // Триггер ультразвука ("Глаза")
const int ULTRA_ECHO = 3;       // Эхо ультразвука
const int MIC_PIN    = A0;      // Аналоговый микрофон MAX9814 ("Уши")

// --- КОНСТАНТЫ АКУСТИЧЕСКОГО КОНТУРА ---
const int SAMPLE_WINDOW_MS = 50;  // Окно замера звуковой волны (20 Гц)
const int HYSTERESIS       = 15;  // Порог отсечения фонового шума и дребезга
const int MEDIUM_DELTA     = 120; // Порог обычного голоса / разговора
const int HIGH_DELTA       = 300; // Порог резкого звука / хлопка / вздоха

// --- ТАЙМИНГИ НЕБЛОКИРУЮЩЕГО ОПРОСА ---
const unsigned long EYES_INTERVAL_MS = 500; // Частота опроса ультразвука
unsigned long lastEyesCheckTime = 0;

// --- ПЕРЕМЕННЫЕ СОСТОЯНИЯ (Антиспам в Serial) ---
unsigned long dynamicZero = 512;
String lastMicState  = "LOW";
String lastDistState = "OUT_OF_RANGE";

void setup() {
  Serial.begin(9600);
  pinMode(ULTRA_TRIG, OUTPUT);
  pinMode(ULTRA_ECHO, INPUT);

  // Калибровка динамического нуля фона (первые 3 секунды)
  Serial.println(F("SYS:CALIBRATING"));
  unsigned long startTime = millis();
  unsigned long sampleCount = 0;
  unsigned long totalSignal = 0;

  while (millis() - startTime < 3000) {
    totalSignal += analogRead(MIC_PIN);
    sampleCount++;
    delay(1);
  }

  if (sampleCount > 0) {
    dynamicZero = totalSignal / sampleCount;
  }

  Serial.print(F("SYS:READY;ZERO:"));
  Serial.println(dynamicZero);
}

void loop() {
  unsigned long currentTime = millis();

  // ==========================================
  // БЛОК 1: АКУСТИЧЕСКИЙ КОНТУР ("УШИ")
  // ==========================================
  unsigned long startMicMillis = millis();
  unsigned int signalMax = 0;
  unsigned int signalMin = 1023;

  while (millis() - startMicMillis < SAMPLE_WINDOW_MS) {
    unsigned int sample = analogRead(MIC_PIN);
    if (sample < 1023) {
      if (sample > signalMax) signalMax = sample;
      if (sample < signalMin) signalMin = sample;
    }
  }

  unsigned int peakToPeak = (signalMax >= signalMin) ? (signalMax - signalMin) : 0;
  String currentMicState = "LOW";

  // Применяем гистерезис для фильтрации фонового шума
  if (peakToPeak > HYSTERESIS) {
    int currentDelta = abs((int)signalMax - (int)dynamicZero);
    if (currentDelta >= HIGH_DELTA) {
      currentMicState = "HIGH";
    } else if (currentDelta >= MEDIUM_DELTA) {
      currentMicState = "MEDIUM";
    }
  }

  // Отправляем в Python только при изменении акустической зоны
  if (currentMicState != lastMicState) {
    lastMicState = currentMicState;
    Serial.print(F("SOUND:"));
    Serial.println(currentMicState);
  }

  // ==========================================
  // БЛОК 2: УЛЬТРАЗВУКОВЫЕ "ГЛАЗА" (Неблокирующий таймер)
  // ==========================================
  if (currentTime - lastEyesCheckTime >= EYES_INTERVAL_MS) {
    lastEyesCheckTime = currentTime;

    digitalWrite(ULTRA_TRIG, LOW);
    delayMicroseconds(2);
    digitalWrite(ULTRA_TRIG, HIGH);
    delayMicroseconds(10);
    digitalWrite(ULTRA_TRIG, LOW);

    long duration = pulseIn(ULTRA_ECHO, HIGH, 20000); // Таймаут 20 мс
    long cm = (duration > 0) ? (long)(duration / 29.1 / 2) : 0;

    String currentDistState = "OUT_OF_RANGE";
    if (cm > 0 && cm < 20) {
      currentDistState = "CRITICAL";
    } else if (cm >= 20 && cm < 80) {
      currentDistState = "NEAR";
    }

    if (currentDistState != lastDistState) {
      lastDistState = currentDistState;
      Serial.print(F("PRESENCE:"));
      Serial.println(currentDistState);
    }
  }
}
