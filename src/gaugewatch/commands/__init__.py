"""The ``gaugewatch`` sub-commands, one module each.

Each module has ``register(subparsers)``, which adds its parser and sets
``handler`` to a function taking the parsed arguments and a :class:`Context`.
"""
