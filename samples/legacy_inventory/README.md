# Legacy inventory sample (APP-001)

A small desktop inventory application written in Python with Tkinter and SQLite. It
is the bundled analysis target for application `APP-001`, "Inventory Management
System".

- **Provenance:** supplied by the project owner. It is personally owned
  demonstration code and has been sanitized. It contains no employer code, data or
  credentials, and no database file is included.
- **Purpose:** input for ModernizeAI's static analysis (Python AST and Bandit). It
  represents typical legacy code and is kept **unmodified** on purpose. Do not fix,
  reformat or lint it: Ruff excludes `samples/`.
- **Safety:** analyzers parse this code as text. It is never imported or executed by
  ModernizeAI, its tests or CI.

Analysis is limited to approved sample directories registered in the application.
Arbitrary paths and uploads are not accepted.
