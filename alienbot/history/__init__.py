"""Game history: records the games the app watches, analyses them with Stockfish, and feeds the History tab.

Everything in here is additive: it only *listens* to the worker's state messages and never feeds anything back.
"""
