import threading

from .parts import Helper


class Grand:
    def stop(self):
        self.stopped = True

    def tidy(self):
        return None


class Base(Grand):
    def go(self):                       # no annotation, and it hands a value back
        return Helper()

    def stop(self):                     # no annotation, hands nothing back
        self.stopped = True

    def tidy(self):
        return

    def make(self) -> Helper:
        return Helper()

    def stream(self):
        yield Helper()

    async def later(self):
        pass


class Kid(Base):
    def stop(self):
        super().stop()                  # line 36: the parent defines it, and it returns nothing
        super(Kid, self).stop()         # line 37: the same, two-argument form
        super().tidy()                  # line 38
        super(Base, self).stop()        # line 39: looked for above Base: Grand.stop

    def go(self):
        made = super().make()           # line 42: typed by its annotation: a link to Helper through the result
        return made

    def again(self):
        return super().go()             # line 46: the parent returns an untyped value: still listed

    def twice(self):
        return super(Kid, self).go()    # line 49: the same, two-argument form

    def flow(self):
        return super().stream()         # line 52: a generator: still listed

    def soon(self):
        return super().later()          # line 55: async: still listed


class Lost(Base):
    def gone(self):
        super().missing()               # line 60: no parent defines it: listed


class Out(threading.Thread):
    def run(self):
        super().run()                   # the parent is outside the package (the standard library, typed)

    def begin(self):
        super(Out, self).start()
