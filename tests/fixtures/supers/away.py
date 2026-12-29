from elsewhere import Remote           # not in the package and not installed: an unknown parent


class Far(Remote):
    def go(self):
        super().go()                    # line 6: the parent is outside the package: listed
        super(Far, self).halt()         # line 7: the same, two-argument form
