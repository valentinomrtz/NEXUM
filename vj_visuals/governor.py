"""Keeps the frame rate by adapting the render scale."""


class Governor:
    """Chooses engine.quality from measured GPU time.

    Drops quickly when the budget is blown, climbs back slowly, and waits
    longer after every climb that turned out to be too much. Remembers what
    each scene can afford, so a heavy scene starts at the right quality."""
    LEVELS = (1.0, 0.85, 0.72, 0.6, 0.5, 0.42, 0.35)

    def __init__(self, fps=60, enabled=True, ceiling=1.0):
        self.enabled, self.ceiling = enabled, ceiling
        self.budget = 1.0 / fps
        self.levels = {}                # scene -> index
        self.scene = None
        self.cost = 0.0                 # smoothed load, 1 = whole frame
        self._over = self._under = self._cool = 0.0
        self._patience = {}
        self._last_up = {}
        self._clock = 0.0

    @property
    def quality(self):
        return min(self.ceiling, self.LEVELS[self.levels.get(self.scene, 0)] if self.enabled else 1.0)

    def set_scene(self, name):
        if name != self.scene:
            self.scene, self._over, self._under, self._cool = name, 0.0, 0.0, 0.8
            self.cost = 0.0

    def update(self, dt, gpu, interval, busy=False):
        """gpu: seconds of GPU work; interval: seconds since the last frame;
        busy: two scenes are rendering (do not judge)."""
        self._clock += dt
        if not self.enabled or self.scene is None:
            return self.quality
        load = gpu / (self.budget * 0.85)
        if load > 0.55 and interval > self.budget * 1.25:      # late frames, and the GPU is a suspect
            load = max(load, interval / self.budget - 0.1)
        self.cost = load if self.cost == 0 else self.cost + (load - self.cost) * min(1.0, dt * 6)
        self._cool = max(0.0, self._cool - dt)
        if busy or self._cool > 0:
            return self.quality
        i = self.levels.get(self.scene, 0)
        self._over = self._over + dt if self.cost > 1.0 else max(0.0, self._over - 2 * dt)
        up = (self.LEVELS[i - 1] / self.LEVELS[i]) ** 2 if i else 1.0
        self._under = self._under + dt if self.cost * up < 0.8 else 0.0
        if self._over > (0.25 if self.cost > 1.6 else 0.8) and i < len(self.LEVELS) - 1:
            if self._clock - self._last_up.get(self.scene, -1e9) < 10:       # that climb was a mistake
                self._patience[self.scene] = min(240.0, self._patience.get(self.scene, 12.0) * 2.5)
            self.levels[self.scene] = i + (2 if self.cost > 1.9 and i < len(self.LEVELS) - 2 else 1)
            self._reset()
        elif i and self._under > self._patience.get(self.scene, 12.0):
            self.levels[self.scene] = i - 1
            self._last_up[self.scene] = self._clock
            self._reset()
        return self.quality

    def _reset(self):
        self._over = self._under = self.cost = 0.0
        self._cool = 0.7
