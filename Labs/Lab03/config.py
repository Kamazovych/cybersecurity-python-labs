"""Параметри варіанта 10: облік навантаження серверних ресурсів."""

SERVICE_TITLE = "Сервіс обліку навантаження серверних ресурсів"
SERVICE_DESCRIPTION = (
    "Облік вимірювань використання серверних ресурсів (варіант 10). "
    "Категорія визначає ресурс (cpu, memory, disk), value — використання "
    "у відсотках від 0 до 100 включно, status — стан перевірки спостереження "
    "(new, in_progress, done). Поріг уваги — 80.0 %."
)

UNIT = "percent"
VALUE_MIN = 0.0
VALUE_MAX = 100.0
THRESHOLD = 80.0

CATEGORY_NAMES = ("cpu", "memory", "disk")
RECORD_TITLE = "Вимірювання сервера"
STATUSES = ("new", "in_progress", "done")

SEED_CATEGORY_COUNT = 3
SEED_RECORD_COUNT = 8
BULK_MIN_ITEMS = 1
BULK_MAX_ITEMS = 100
