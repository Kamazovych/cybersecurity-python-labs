# Лабораторна робота №4 — NVD API та автоматизоване тестування

Консольна утиліта шукає запис про вразливість у National Vulnerability Database
(NVD CVE API 2.0) за ідентифікатором CVE, перевіряє відповідь, застосовує правило
варіанта і друкує JSON-звіт. Тести перевіряють програму без звернень до мережі.

**Варіант:** 25 у списку групи → 10 у таблиці ЛР №4 (`VARIANT_NUMBER = 10` у `shared/student.py`).

## Правило варіанта 10

`score >= 6.0` і `cvssData.privilegesRequired == "LOW"` у **тій самій** вибраній оцінці CVSS v3.1.

`privilegesRequired` (PR) описує рівень привілеїв, які зловмисник повинен мати
до початку атаки: `NONE` — не потрібні, `LOW` — базові права звичайного
користувача, `HIGH` — адміністративні права. Стан `review` означає лише
відповідність навчальному правилу, а не готовий пріоритет усунення.

## Встановлення

З кореня репозиторію в активованому віртуальному середовищі (Python 3.12+):

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
```

Версії, з якими перевірено роботу: requests 2.34.2, pytest 9.1.1, ruff 0.16.9.

## Запуск

Усі команди виконуються з кореня репозиторію. Папки в репозиторії названо
`Labs/Lab04` (як і попередні роботи), тому модуль запускається як `Labs.Lab04.main`.

Локальний режим (без мережі):

```powershell
python -m Labs.Lab04.main --cve CVE-2099-10001 --input Labs/Lab04/data/nvd_sample.json
```

Запит до NVD (лише поодинокі ручні запити):

```powershell
python -m Labs.Lab04.main --cve CVE-2021-44228
```

Необов'язковий ключ NVD передається через змінну середовища і надсилається
лише в заголовку `apiKey` (не в URL). Ключ у файли проєкту не записується:

```powershell
$env:NVD_API_KEY = "ваш-ключ"
```

### Коди завершення

| Код | Значення |
|-----|----------|
| 0 | Звіт сформовано (зокрема `not_found` або `insufficient_data`) |
| 1 | Помилка мережі, HTTP, читання файла, JSON або структури даних |
| 2 | Неправильні аргументи або номер варіанта |

## Формат звіту

У stdout друкується один JSON-об'єкт; повідомлення про помилки — у stderr.

| Ключ | Значення |
|------|----------|
| `cve_id` | Запитаний ідентифікатор |
| `variant` | Номер варіанта (10) |
| `description` | Перший непорожній англійський опис або `null` |
| `vuln_status` | Статус NVD або `null` |
| `cvss_version` | `"3.1"` або `null` |
| `score` | `baseScore` вибраної оцінки або `null` |
| `score_source` | Джерело вибраної оцінки або `null` |
| `vector` | `vectorString` вибраної оцінки або `null` |
| `rule` | `{"threshold": 6.0, "field": "privilegesRequired", "expected": "LOW"}` |
| `observed` | Значення `privilegesRequired` у вибраній оцінці або `null` |
| `decision` | `not_found`, `rejected`, `insufficient_data`, `review` або `other` |

Вибирається перша оцінка `cvssMetricV31` з `type = "Primary"`, а якщо такої
немає — перша оцінка списку. Для синтетичного файла варіант 10 дає `other`
(`privilegesRequired = "NONE"`).

## Перевірка

```powershell
python -m pytest Labs/Lab04/tests -q
ruff check Labs/Lab04
ruff format --check Labs/Lab04
```

`tests/conftest.py` перед кожним тестом видаляє `NVD_API_KEY` і забороняє
справжні запити Requests, тому тести працюють без інтернету.

Ruff 0.16 позначає назву пакета `Labs` правилом N999 (велика літера). Назва
залишилася з попередніх робіт, тому в `__init__.py` стоїть `# noqa: N999`, як і в `Lab02`.

## Структура

```
Labs/Lab04/
├── __init__.py
├── main.py          # аргументи, виклик функцій, повідомлення
├── api_client.py    # заголовки та один GET-запит
├── analysis.py      # перевірка даних і правило варіанта
├── data/
│   └── nvd_sample.json
├── tests/
│   ├── conftest.py
│   ├── factories.py
│   ├── test_analysis.py
│   ├── test_api_client.py
│   └── test_main.py
└── README.md
```
