# SPDX-License-Identifier: GPL-3.0-or-later
"""Build and run Pria's Amp V4 signal path with a simulated board."""
import json
import re
import struct
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIRMWARE = HERE.parent


def make_filters(path):
    profile = json.loads((FIRMWARE.parent / "profile.json").read_text())
    source = (FIRMWARE / "pria_web.h").read_text()
    order = re.search(r"woofer_order\[15\]=\{([\d,]+)\}", source)
    sequence = [int(n) for n in order[1].split(",")]
    if sorted(sequence) != list(range(15)) or profile["rate"] != 44100 or profile["delay_us"] != [68, 0]:
        raise ValueError("Expected the 44.1 kHz Mark II crossover and three-sample delay")
    rows, starts = [], [0]
    for channel, indices in enumerate((sequence, range(15))):
        for index in indices:
            # Round to the controller's float precision before converting to fixed point.
            coeff = profile["channels"][channel][index]
            values = struct.unpack("<5f", struct.pack("<5f", *coeff))
            row = [round(x * (1 << 27)) for x in values]
            if sum(map(abs, row)) >= 8 << 27:
                raise ValueError("Filter exceeds the accumulator limit")
            if row != [1 << 27, 0, 0, 0, 0]:
                rows.append("{" + ",".join(map(str, row)) + "}")
        starts.append(len(rows))
    gains = [10**(12/20) * 10**(db/20) / 2**29 for db in profile["output_db"]]
    path.write_text(
        "#pragma once\nstatic const int32_t filters[][5]={" + ",".join(rows) + "};\n"
        "static const unsigned filter_start[]={" + ",".join(map(str, starts)) + "};\n"
        "static const float output_scale[2]={" + ",".join(f"{k:.12e}f" for k in gains) + "};\n"
    )


def main():
    with tempfile.TemporaryDirectory() as temp:
        build = Path(temp)
        make_filters(build / "engine_filters.h")
        local = build / "pria.c"
        local.write_bytes((FIRMWARE / "pria.c").read_bytes())
        for change in ("compact.patch", "amp_owner.patch"):
            subprocess.run(["patch", "-p0", "-F0", "-i", HERE / change],
                           cwd=build, stdin=subprocess.DEVNULL, check=True)
        subprocess.run([
            "clang", "-std=c11", "-Wall", "-Wextra", "-Werror", "-ffp-contract=off",
            "-fsanitize=undefined", "-fsanitize-trap=undefined", "-O2",
            "-I", FIRMWARE, "-I", build, "engine.c", "amp_v4.c", local,
            "amp_startup.c", "amp_selftest.c", "-lm", "-o", build / "check",
        ], cwd=HERE, check=True)
        subprocess.run([build / "check"], check=True)
    print("PASS  24,576 stereo frames, both outputs, volume, startup, mute and recovery")


if __name__ == "__main__":
    main()
