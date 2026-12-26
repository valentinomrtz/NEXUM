"""FX rack placeholder: replaced by the full rack."""


class FxRack:
    def __init__(self, gfx, size):
        self.gfx = gfx

    def resize(self, size):
        pass

    def apply(self, src, audio):
        """src: Target with HDR colour. Returns the Target to use instead."""
        return src
