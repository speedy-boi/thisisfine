import app
import asyncio
import random
import sys
import time

from app_components import clear_background
from events.input import Buttons, BUTTON_TYPES
from tildagonos import tildagonos
from system.eventbus import eventbus
from system.patterndisplay.events import PatternDisable, PatternEnable

if sys.implementation.name == "micropython":
    ASSET_PATH = "/apps/thisisfine/assets/"
else:
    # local simulator / desktop dev
    ASSET_PATH = "apps/thisisfine/assets/"

FRAME_COUNT = 72
FRAME_DURATION_MS = 70  # ~14fps, matches the source gif's timing

LED_COUNT = 12
LED_HZ = 60
FIRE_RED = (200, 255)
FIRE_GREEN = (40, 150)
FIRE_BLUE = (0, 15)


class ThisIsFineApp(app.App):
    def __init__(self):
        self.button_states = Buttons(self)
        self.frame = 0
        self.elapsed = 0
        # Take over the LED ring so we can flicker it like fire instead of
        # showing the default pattern animation.
        eventbus.emit(PatternDisable())

    async def run(self, render_update):
        # Overridden (instead of just update()/draw()) so the LED flicker
        # can run on its own fast asyncio loop, independent of however long
        # decoding/drawing each gif frame takes.
        led_task = asyncio.create_task(self._led_loop())
        try:
            last_time = time.ticks_ms()
            while True:
                cur_time = time.ticks_ms()
                delta_ticks = time.ticks_diff(cur_time, last_time)
                if self.update(delta_ticks) is not False:
                    await render_update()
                else:
                    await asyncio.sleep(0.05)
                last_time = cur_time
        finally:
            led_task.cancel()
            eventbus.emit(PatternEnable())

    async def _led_loop(self):
        while True:
            self._flicker_leds()
            await asyncio.sleep(1 / LED_HZ)

    def update(self, delta):
        if self.button_states.get(BUTTON_TYPES["CANCEL"]):
            self.button_states.clear()
            self.minimise()
            return

        self.elapsed += delta
        while self.elapsed >= FRAME_DURATION_MS:
            self.elapsed -= FRAME_DURATION_MS
            self.frame = (self.frame + 1) % FRAME_COUNT

    def _flicker_leds(self):
        for i in range(1, LED_COUNT + 1):
            tildagonos.leds[i] = (
                random.randint(*FIRE_RED),
                random.randint(*FIRE_GREEN),
                random.randint(*FIRE_BLUE),
            )
        tildagonos.leds.write()

    def draw(self, ctx):
        clear_background(ctx)
        ctx.save()
        path = ASSET_PATH + "frame_{:03d}.jpg".format(self.frame + 1)
        # Screen is ~240x240 with the origin at the centre; draw the frame
        # at full size so it fills the round display edge-to-edge.
        ctx.image(path, -120, -120, 240, 240)
        ctx.restore()


__app_export__ = ThisIsFineApp
