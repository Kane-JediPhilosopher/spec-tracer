"""Run 22: one name, two bindings on two branches. Which one holds is decided when the program runs."""
try:
    from .parts import Engine
except ImportError:
    Engine = None


class ReadsFallback:
    def run(self):
        return Engine()
