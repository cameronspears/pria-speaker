"""Load or verify the sealed Pria Mk II crossover on the S3 Plus."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from urllib.request import Request, urlopen

PROFILE = Path(__file__).with_name("profile.json").read_bytes()
DIGEST = "1efe3022b96bf6c09dc92aeb1e0fc47ea38ea7d55786b0dd72b3f51722f7c84f"
TUNE = json.loads(PROFILE)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate():
    require(hashlib.sha256(PROFILE).hexdigest() == DIGEST, "Use the original profile.json")
    require(TUNE["rate"] == 44100 and TUNE["delay_us"] == [68, 0]
            and TUNE["output_db"] == [0, -5], "Wrong Mk II profile")
    require(len(TUNE["channels"]) == 2, "Expected two outputs")
    for chain in TUNE["channels"]:
        require(len(chain) == 15, "Expected 15 stages per output")
        for row in chain:
            require(len(row) == 5 and all(map(math.isfinite, row)), "Bad coefficients")
            a, b = row[3:]
            require(abs(b) < 1 and abs(a) < 1 - b, "Unstable filter")


def connect(host):
    def call(path, data=None):
        payload = None if data is None else json.dumps(data).encode()
        req = Request(f"http://{host}/api/{path}", payload, {"Content-Type": "application/json"})
        with urlopen(req, timeout=12) as response:
            result = json.load(response)
        require(result.get("success", True), f"Board rejected {path}")
        return result
    return call


def preflight(api):
    info = api("system/info")["info"]
    require(info["firmware_version"].startswith("0.3.0-pria11c"), "Flash the Mk II firmware first")
    require(23000 <= api("audio/digital-gain")["supply_mv"] <= 25000, "Check the 24 V supply")
    bq = api("bq")
    amp = bq["amps"][0]
    require(bq["devices"] == 1 and not amp["pbtl"] and not amp["mix_fixed"]
            and amp["rate"] == 44100 and bq["slots"] == 15, "Check board, routing, and sample rate")


def verify(api, muted=False):
    bq = api("bq")
    amp = bq["amps"][0]
    require(api("audio/channel")["mode"] == 3 and amp["mix"] == 1 and not amp["ganged"]
            and not bq.get("software_ab"), "Check mono routing and separate EQ")
    require(bq["delay"]["us"] == TUNE["delay_us"], "Check the woofer delay")
    require(amp["gains"] == TUNE["output_db"], "Check driver levels")
    require(amp["mutes"] == [muted, muted], "Unexpected output mute state")
    for ch, chain in enumerate(TUNE["channels"]):
        actual = amp["channels"][ch]
        require(len(actual) == 15, "Incomplete filter chain")
        # Startup reorders the woofer in RAM. Loading still requires saved order.
        orders = [range(15)]
        if ch == 0 and not muted:
            orders.append((0,9,1,6,2,5,3,4,7,8,10,11,12,13,14))
        def matches(order):
            return all(got["type"] == 10 and not got.get("invert")
                       and len(got["coeff"]) == 5
                       and all(abs(x-y) <= 1e-6 for x, y in zip(got["coeff"], chain[k]))
                       for got, k in zip(actual, order))
        require(any(matches(order) for order in orders), f"Output {'AB'[ch]} filter mismatch")
    if not muted:
        require(api("pria")["profile_ok"], "Controller rejected the profile")


def install(api):
    require(api("status")["state"] != "playing", "Pause playback")
    require(not api("pria")["enabled"], "Pause playback and turn the controller off before loading")
    def mute(state):
        for ch in (0, 1):
            api("bq", dict(dev=0, out=ch, mute=state))
    try:
        mute(True)
        api("audio/channel", dict(mode=3))
        api("audio/digital-gain", dict(analog_auto=True))
        api("audio/digital-gain", dict(db=0))
        api("bq", dict(software_ab=False))
        api("bq", dict(dev=0, ganged=False, mix=1))
        for ch, chain in enumerate(TUNE["channels"]):
            api("bq", dict(dev=0, out=ch, gain=TUNE["output_db"][ch]))
            api("bq", dict(dev=0, ch=ch, filters=[dict(type=10, coeff=row) for row in chain]))
            api("bq", dict(out=ch, delay_us=TUNE["delay_us"][ch]))
        api("bq/commit", {})
        api("bq/revert", {})
        verify(api, muted=True)
        mute(False)
        verify(api)
    except Exception:
        try:
            mute(True)
        except Exception:
            print("Could not confirm mute. Keep both drivers disconnected.")
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["validate", "load", "check", "readback"])
    parser.add_argument("host", nargs="?")
    parser.add_argument("--drivers-disconnected", action="store_true")
    args = parser.parse_args()
    validate()
    if args.action == "validate":
        print("PASS: 30 stable filters, 44.1 kHz, 68 us woofer delay. No board contacted.")
        return
    if not args.host:
        parser.error("Supply the board address")
    if args.action == "load" and not args.drivers_disconnected:
        parser.error("Unplug power, disconnect both drivers, power up, then add --drivers-disconnected")
    api = connect(args.host)
    preflight(api)
    if args.action == "load":
        install(api)
    else:
        verify(api)
    if args.action == "readback":
        rb = api("bq/readback")
        chip = rb["amps"][0]
        require(chip["state"] == "play" and not chip["muted"], "Start a quiet AirPlay stream")
        require(not chip["eq_bypassed"] and rb["mismatches"] == 0, "Chip EQ mismatch")
    print("PASS:", args.action, "on Pria Mk II")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise SystemExit(f"STOP: {exc}. Keep the tweeter disconnected until verification passes.")
