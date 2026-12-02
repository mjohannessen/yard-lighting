"""
MicroPython entry point — serial listener + effect dispatcher only.
Keep this file lean: WS2815 timing is sensitive to anything slow between
receiving a command and driving the string. All effect logic lives in
effects.py.
"""
import sys
import time

import machine
import ubinascii
import uasyncio as asyncio
import ujson

from ws2811 import Strip
from effects import EffectRunner

DATA_PIN = 0
NUM_LEDS = 10  # fixtures per zone (every zone is planned at 10)
CONTACT_TIMEOUT_MS = 15_000  # no valid command this long -> fail-safe pulse

# Which zone this board is, from its chip ID (= its USB serial number, the same
# serials the garden Pi's /etc/udev/rules.d/99-garden-picos.rules map to /dev/ttyPICO1-4). Only used for
# the onboard LED and the status line; the bridge still decides by serial.
ZONES = {
    "1b5e1666b96c4d88": 1,
    "970b127477b55663": 2,
    "2801d829444a376a": 3,
    "409acf71f7abb42d": 4,
}
BOARD_ID = ubinascii.hexlify(machine.unique_id()).decode()
ZONE = ZONES.get(BOARD_ID, 0)

led = machine.Pin("LED", machine.Pin.OUT)

strip = Strip(DATA_PIN, NUM_LEDS)
runner = EffectRunner(strip)
last_contact_ms = time.ticks_ms()


async def serial_listener():
    global last_contact_ms
    reader = asyncio.StreamReader(sys.stdin)
    while True:
        line = await reader.readline()
        if not line:
            continue
        try:
            cmd = ujson.loads(line)
        except (ValueError, TypeError):
            runner.fail_safe()
            continue
        runner.set_command(cmd)
        last_contact_ms = time.ticks_ms()
        # One status line per command received. The bridge's keepalive
        # makes this a steady heartbeat on the zone's status topic.
        status = runner.status()
        status["zone"] = ZONE
        print(ujson.dumps(status))


async def watchdog():
    lost = False
    while True:
        await asyncio.sleep_ms(1000)
        timed_out = time.ticks_diff(time.ticks_ms(), last_contact_ms) > CONTACT_TIMEOUT_MS
        if timed_out and not lost:
            runner.fail_safe()
            lost = True
        elif not timed_out:
            lost = False


async def status_led():
    """Onboard LED, to see a board is alive with the hub box open:
    - hearing the bridge: its zone number in short blinks, then a 2 s pause
    - no command for 15 s (fail-safe): fast flashing
    - zone unknown (new board, add it to ZONES): one long 1 s blink
    - dark: no power, or the program isn't running"""
    while True:
        if time.ticks_diff(time.ticks_ms(), last_contact_ms) > CONTACT_TIMEOUT_MS:
            for _ in range(10):
                led.on()
                await asyncio.sleep_ms(100)
                led.off()
                await asyncio.sleep_ms(100)
            continue
        if ZONE:
            for _ in range(ZONE):
                led.on()
                await asyncio.sleep_ms(150)
                led.off()
                await asyncio.sleep_ms(300)
        else:
            led.on()
            await asyncio.sleep_ms(1000)
            led.off()
        await asyncio.sleep_ms(2000)


async def animate():
    faulted = False
    while True:
        try:
            runner.step()
            faulted = False
        except Exception:
            if not faulted:
                runner.fail_safe()
                faulted = True
        await asyncio.sleep_ms(10)


async def main():
    await asyncio.gather(serial_listener(), watchdog(), animate(), status_led())


asyncio.run(main())
