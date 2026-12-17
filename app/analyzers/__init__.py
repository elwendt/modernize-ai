"""Deterministic static analyzers.

Analyzers read approved sample source code as *text* (Python ``ast`` parsing and
Bandit). They never import or execute the code they analyze.
"""
