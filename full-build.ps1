.venv\Scripts\python -m src.cli unpack &&
.venv\Scripts\python -m src.cli inject-cyrillic-font &&
.venv\Scripts\python -m src.cli patch-name-entry &&
.venv\Scripts\python -m src.cli insert-text --json-dir 'ai translated text' &&
.venv\Scripts\python -m src.cli build-graphics --ncer &&
.venv\Scripts\python -m src.cli build-banner &&
.venv\Scripts\python -m src.cli build-rom &&
.venv\Scripts\python -m src.cli create-patch;
