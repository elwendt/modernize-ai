# ruff: noqa
"""LABELED TEST FIXTURE - deliberately insecure code. NEVER import or execute.

This file exists only so the Bandit integration tests have known security findings
to normalize. It is parsed by Bandit as text. The values below are fictional
placeholders, not real credentials.
"""

import hashlib
import subprocess


DATABASE_PASSWORD = "fictional-placeholder-password"  # B105: hardcoded password string


def run_report(report_name):
    # B602: subprocess call with shell=True
    return subprocess.call("generate_report " + report_name, shell=True)


def find_product(cursor, product_name):
    # B608: SQL built with string formatting
    query = "SELECT * FROM Products WHERE ProductName = '%s'" % product_name
    return cursor.execute(query)


def legacy_checksum(data):
    # B324: weak hash algorithm
    return hashlib.md5(data).hexdigest()


def evaluate(expression):
    # B307: use of eval
    return eval(expression)
