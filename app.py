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
    # Derived from our own import path (e.g. "apps.thisisfine.app") rather
    # than hardcoded, since the app store installs published apps under a
    # folder named after the GitHub owner/repo, not "thisisfine".
    ASSET_PATH = "/" + __name__.rsplit(".", 1)[0].replace(".", "/") + "/assets/"
else:
    # local simulator / desktop dev
    ASSET_PATH = "assets/"

FRAME_COUNT = 24
# Downsampled from the source gif's 72 frames (every 3rd frame, evenly
# spaced) so the whole loop fits inside the display library's 32-slot
# texture cache (CTX_MAX_TEXTURES). Above that cap, frames get evicted and
# re-decoded from flash every single loop, which is what was making both
# the animation and the LED flicker run persistently slow.
# Held 3x longer than the original per-frame timing (3 source frames were
# collapsed into each kept frame), so the loop plays back at the same
# overall speed as the original 72-frame gif.
FRAME_DURATION_MS = 210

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
        # pressed() is a latched, one-shot read (only fires once per
        # press-release cycle). The previous get()+clear() combo did a raw
        # level read and then wiped the *entire* button dict as a way to
        # debounce it, which is both non-idiomatic and a bit fragile.
        if self.button_states.pressed(BUTTON_TYPES["CANCEL"]):
            # minimise() only backgrounds the app - our led_task would keep
            # flickering forever since it's a separate asyncio task that
            # doesn't get cancelled until run() actually exits. terminate()
            # stops the app outright, which unwinds run()'s finally block
            # below and turns the LEDs off.
            self.terminate()
            return False

        self.elapsed += delta
        advanced = False
        while self.elapsed >= FRAME_DURATION_MS:
            self.elapsed -= FRAME_DURATION_MS
            self.frame = (self.frame + 1) % FRAME_COUNT
            advanced = True
        # Only ask for a redraw when the visible frame actually changed,
        # instead of every scheduler tick - decoding a 240x240 JPEG on every
        # tick starves the LED flicker task of CPU time on the same
        # cooperative event loop, which is why the fire effect visibly slows
        # down while the gif plays and speeds back up once the app stops
        # drawing.
        return advanced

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
