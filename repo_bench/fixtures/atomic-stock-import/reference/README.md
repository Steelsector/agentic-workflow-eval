# atomic-stock-import

Persistent inventory importer. import CSV_FILE imports rows in one logical operation. SQLite enforces unique SKU and non-negative quantity.

Python 3.11+, standard library only. Entry point: cli.py. SQLite path is supplied as the first positional argument.
