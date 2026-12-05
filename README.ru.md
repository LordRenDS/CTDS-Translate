[English](README.md) | **Русский**

# Инструментарий перевода Chrono Trigger DS (CTDS)

Комплексный набор утилит для локализации на русский язык и ромхакинга игры **Chrono Trigger DS** (Nintendo DS, европейское издание En/Fr).

## Возможности

- **Работа с ROM**: распаковка и пересборка `.nds`-образов Nintendo DS с сохранением целостности файловой системы NitroFS.
- **Текстовый движок**: извлечение диалогов и системных строк из бинарных файлов `.msg` в структурированный JSON и обратная компиляция в бинарный формат.
- **Движок шрифтов**: экспорт 2bpp-шрифтов `.fnt` в PNG-листы глифов и JSON-метрики, инъекция пиксель-арт кириллицы (66 глифов) и сборка шрифтов обратно в `.fnt`.
- **Валидатор текста и перенос (VWF)**: калиброванный расчёт ширины строк пропорционального шрифта с 29 пресетами окон (плюс попозиционные правила), автоматический перенос строк, расстановка переносов и разбивка на страницы (`{PAGE}`).
- **Графический движок**: полная поддержка форматов 2D-графики Nintendo DS:
  - **NCGR**: тайловая графика (4bpp и 8bpp)
  - **NSCR**: карты тайлов экранов (фоны)
  - **NCLR**: цветовые палитры (конвертация BGR555 / RGB)
  - **NCER**: банки спрайтов (ячейки) и реконструкция OAM-фрагментов
  - **LZ10**: декомпрессия BIOS и выровненное сжатие

## Применение патча перевода

Для запуска русской локализации необходимо применить файл патча `.xdelta` (VCDIFF) к чистому европейскому образу игры. **Сами образы ROM в этом репозитории не хранятся.**

### Требуемый базовый ROM

- **Файл**: `Chrono Trigger (Europe) (En,Fr).nds` (128 МиБ / `134 217 728` байт, Game ID: `YQUP`)
- **Контрольные суммы** (проверьте свой чистый образ перед патчингом):
  - **CRC32**: `82B3787C`
  - **MD5**: `4f3e02394f359aa0b9b4cf680d00e49f`
  - **SHA-256**: `89809681bc0210a5d973d84110104bc138bce60048d394d42d2a1dcb6a404b2e`

### Способ 1 — Delta Patcher (Windows / Linux / macOS, рекомендуется)

1. Скачайте **Delta Patcher** (графическая оболочка для `xdelta3`).
2. В поле **Original file** выберите чистый образ `Chrono Trigger (Europe) (En,Fr).nds`.
3. В поле **XDelta patch** выберите скачанный файл `Chrono Trigger (Russian).xdelta`.
4. Нажмите **Apply patch** — пропатченный `.nds`-файл будет создан рядом с оригиналом или по указанному пути.

### Способ 2 — RomPatcher.js (в браузере, без установки)

1. Откройте [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/) в любом современном браузере.
2. Укажите `Chrono Trigger (Europe) (En,Fr).nds` в поле **ROM file** и `Chrono Trigger (Russian).xdelta` в поле **Patch file**.
3. Нажмите **Apply patch** и сохраните готовый `.nds`-образ.

### Способ 3 — UniPatcher (Android)

1. Установите приложение **UniPatcher** (Google Play / F-Droid).
2. Выберите `.xdelta`-патч, чистый образ `Chrono Trigger (Europe) (En,Fr).nds` и путь сохранения, затем нажмите применить.

### Способ 4 — `xdelta3` CLI или Python API

```bash
xdelta3 -d -s "Chrono Trigger (Europe) (En,Fr).nds" "Chrono Trigger (Russian).xdelta" "Chrono Trigger (Russian).nds"
```

Либо через встроенный модуль репозитория (при установленном `pyxdelta` или `xdelta3`):

```python
from src.rom.patcher import apply_xdelta_patch

apply_xdelta_patch(
    original_nds="rom/Chrono Trigger (Europe) (En,Fr).nds",
    patch_path="rom/patch/Chrono Trigger (Russian).xdelta",
    output_nds="rom/Chrono Trigger (Russian).nds",
)
```

### Возможные проблемы

- **Ошибка контрольной суммы / несовпадение исходника**: убедитесь, что используете именно европейский дамп **Europe (`En,Fr`)** (`YQUP`), а не американскую (`YQPE`) или японскую (`YQUJ`) версии.
- **Эмуляторы и железо**: проверено на **melonDS**, **DeSmuME** и реальных консолях Nintendo DS / 3DS через **TWiLight Menu++**.

## Требования (для разработчиков)

- Python 3.10 или новее
- Зависимости:
  - `ndspy>=4.0.0`
  - `pillow>=9.5.0`
  - `pyxdelta>=0.3.0`
- Зависимости для разработки:
  - `pytest>=7.0.0`
  - `ruff>=0.1.0`
  - `mypy>=1.0.0`

## Установка

Клонируйте репозиторий и настройте виртуальное окружение:

```bash
git clone https://github.com/LordRenDS/CTDS-Translate.git
cd CTDS-Translate
python -m venv .venv
source .venv/bin/activate  # Для Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Архитектура

Кодовая база разделена на модульные подпакеты внутри `src/`:

- `src/core/`: доменные исключения и базовые типы (`CtdsError`, `RomError`, `GraphicsError`, `FontError`, `ValidationError`).
- `src/rom/`: распаковка/сборка ROM, генерация и верификация VCDIFF-патчей (`.xdelta`), проверка целостности.
- `src/font/`: разбор бинарных шрифтов, растеризация в PNG и инъекция кириллических глифов.
- `src/text/`: извлечение и сборка диалогов, расчёт VWF-метрик, пресеты окон и алгоритмы переноса строк.
- `src/graphics/`: сжатие LZ10, сопоставление палитр NCLR, тайловые карты NCGR/NSCR и движок спрайтов NCER.
- `src/cli.py`: единая точка входа командной строки.

## Рабочие директории переводов

Тексты игры строго разделены на три изолированные директории:
- **`translated text/`**: директория авторского ручного перевода. Инструментам ИИ и пакетным скриптам запрещено перезаписывать или синхронизировать эту папку.
- **`ai translated text/`**: активная рабочая директория ИИ-перевода, вычитки, переноса строк, QA-аудита и тестовых сборок ROM (16 334 записи в 75 файлах).
- **`extracted text/`**: эталонный дамп оригинальных английских и французских строк из европейского ROM. Только для чтения.

## Использование CLI

Запуск команд: `python src/cli.py <подкоманда> [опции]`.

### Операции с ROM

- **Распаковать ROM**:
  ```bash
  python src/cli.py unpack --nds "rom/Chrono Trigger (Europe) (En,Fr).nds" --out "extracted rom"
  ```

- **Собрать пропатченный ROM**:
  ```bash
  python src/cli.py build-rom --extracted "extracted rom" --base "rom/Chrono Trigger (Europe) (En,Fr).nds" --out "rom/Chrono Trigger (Russian).nds"
  ```

- **Создать `.xdelta`-патч**:
  ```bash
  python src/cli.py create-patch --original "rom/Chrono Trigger (Europe) (En,Fr).nds" --modified "rom/Chrono Trigger (Russian).nds" --out-dir "rom/patch" --verify
  ```

### Операции со скриптами и диалогами

- **Извлечь текст в JSON**:
  ```bash
  python src/cli.py dump-text --rom-data "extracted rom/data" --out "extracted text"
  ```

- **Вставить переведённый текст (из рабочей папки ИИ-перевода)**:
  ```bash
  python src/cli.py insert-text --json-dir "ai translated text" --rom-data "extracted rom/data"
  ```

- **Проверить и отформатировать длину строк**:
  ```bash
  python src/cli.py validate-text-length --json-dir "ai translated text" --fix
  ```

- **Провести статический QA-аудит переводов**:
  ```bash
  python src/cli.py audit-scripts --json-dir "ai translated text"
  ```

### Операции со шрифтами

- **Выгрузить шрифты в PNG и JSON**:
  ```bash
  python src/cli.py dump-font --rom-data "extracted rom/data" --out "extracted fonts" --grid both
  ```

- **Собрать шрифты из PNG и JSON**:
  ```bash
  python src/cli.py build-font --font-dir "extracted fonts" --rom-data "extracted rom/data"
  ```

- **Инъекция кириллических глифов**:
  ```bash
  python src/cli.py inject-cyrillic-font --rom-data "extracted rom/data"
  ```

### Операции с графикой

- **Выгрузить экраны и спрайты**:
  ```bash
  python src/cli.py dump-graphics --rom-data "extracted rom/data" --out "extracted image"
  ```

- **Собрать графику**:
  ```bash
  python src/cli.py build-graphics --image-dir "translated image" --meta-dir "extracted image" --rom-data "extracted rom/data"
  ```

### Верификация и Roundtrip

- **Запустить полный roundtrip-тест пайплайна**:
  ```bash
  python src/cli.py roundtrip --nds "rom/Chrono Trigger (Europe) (En,Fr).nds"
  ```

## Запуск тестов

Сначала запускайте тесты только для той области, которую вы изменяли; полный набор (включая E2E-проверки с распаковкой и сборкой 128 МБ ROM) нужен только при возникновении ошибок, межмодульных правках или перед релизом:

| Команда | Область | Примерное время |
| :--- | :--- | :---: |
| `pytest -m translation` | Целостность перевода, глоссарий и статический QA-аудитор | ~2 с |
| `pytest -m text` | Текстовый кодек (`char_map`, `text_engine`) и VWF-валидатор/перенос | ~3.5 с |
| `pytest -m "translation or text"` | Совместная проверка текста и перевода | ~5.5 с |
| `pytest -m font` | Движок 2bpp-шрифтов и инъекция кириллицы | ~2.5 с |
| `pytest -m graphics` | 2D-экраны, спрайты, NCER-банки ячеек и логотип заголовка | ~15 с |
| `pytest -m rom` | Базовые исключения, менеджер ROM, `.xdelta`-патчер и справка CLI | ~0.5 с |
| `pytest -m tools` | Утилиты реверс-инжиниринга (Ghidra/ARM9) | <0.2 с |
| `pytest -m "not slow"` | Все модульные и интеграционные тесты без 128 МБ roundtrip | ~25 с |
| `pytest` (или `pytest -m e2e`) | Полный комплект, включая E2E roundtrip 128 МБ ROM | >2 мин |

Запуск отдельных модулей напрямую:

```bash
pytest tests/test_core_exceptions.py -v
pytest tests/test_char_map.py -v
pytest tests/test_text_validator.py -v
pytest tests/test_script_auditor.py -v
```

## Линтинг и проверка типов

```bash
ruff check .
mypy src
```
