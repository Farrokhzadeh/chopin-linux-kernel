#!/usr/bin/env python3
"""Prepare a standalone vendor DTB without changing the input file."""
import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile


def nodes(blob):
    magic, size, offset, strings, _, version, _, _, names_len, data_len = struct.unpack_from(">10I", blob)
    if magic != 0xd00dfeed or version != 17 or size != len(blob):
        raise ValueError("expected a single, complete version 17 DTB")
    end = offset + data_len
    if max(end, strings + names_len) > size:
        raise ValueError("invalid block bounds")
    result, stack = {}, []
    while offset < end:
        token, = struct.unpack_from(">I", blob, offset)
        offset += 4
        if token == 1:
            stop = blob.index(b"\0", offset, end)
            stack.append(blob[offset:stop].decode("ascii"))
            offset = (stop + 4) & ~3
            path = "/".join(stack) or "/"
            if path in result:
                raise ValueError("duplicate device path")
            result[path] = {}
        elif token == 2:
            stack.pop()
        elif token == 3:
            length, name = struct.unpack_from(">II", blob, offset)
            offset += 8
            if offset + length > end or name >= names_len:
                raise ValueError("invalid property bounds")
            stop = blob.index(b"\0", strings + name, strings + names_len)
            key = blob[strings + name:stop].decode("ascii")
            result["/".join(stack) or "/"][key] = blob[offset:offset + length]
            offset = (offset + length + 3) & ~3
        elif token == 4:
            continue
        elif token == 9 and not stack:
            return result
        else:
            raise ValueError("invalid DT structure")
    raise ValueError("missing DT end token")


FP = "/spi1@11010000/fingerprint@0"
DSI = "/dsi@1400e000"
OFF = {
    "/touch", "/xiaomi_touch", "/fingerprint", FP, DSI, "/dsi@1410e000",
    "/disp_leds", "/dsi_te", "/i2c6@11F01000/i2c_lcd_bias@11",
    "/i2c9@11CB1000/i2c_lcd_dvdd@50", "/kd_camera_hw1@1a004000",
    "/camera_af_hw_node", "/md1_sim1_hot_plug_eint", "/md1_sim2_hot_plug_eint",
    "/i2c7@11D03000/st21nfc@08", "/i2c7@11D03000/nfc@08", "/nfc", "/irq_nfc",
}


def dedicated_supplies(tree):
    # Only release boot retention on known outputs with a complete set
    # of consumer references. Preserve always-on constraints and other rails.
    for path, props in tree.items():
        name = props.get("regulator-name", b"").rstrip(b"\0")
        if name == b"VFP":
            allowed = {(FP, "vfp-supply")}
        elif name == b"wl2866d-dvdd2" and path.startswith("/i2c9@11CB1000/willsemi,ldo@28/"):
            allowed = {(DSI + "/panel1@0", "dvdd-supply"), (DSI + "/panel2@1", "dvdd-supply")}
        else:
            continue
        handle = props.get("phandle", props.get("linux,phandle", b""))
        if len(handle) != 4 or handle in (bytes(4), b"\xff" * 4):
            continue
        users = {(node, key) for node, data in tree.items() for key, value in data.items()
                 if key.endswith("-supply") and value[:4] == handle}
        if users and users <= allowed and "regulator-always-on" not in props:
            if "regulator-boot-on" in props:
                yield path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    blob = args.source.read_bytes()
    tree = nodes(blob)
    if not {"/pinctrl", DSI, "/touch", "/fingerprint", FP} <= tree.keys() or not any(
            b"k10a_" in tree.get(DSI + panel, {}).get("compatible", b"")
            for panel in ("/panel1@0", "/panel2@1")):
        parser.error("expected a full Chopin K10A vendor device tree")
    with tempfile.TemporaryDirectory(dir=args.output.parent) as staging:
        target = Path(staging) / "vendor.dtb"
        target.write_bytes(blob)
        for path in tree:
            parts = path.split("/")
            camera = len(parts) == 3 and parts[1].startswith("i2c") and parts[2].startswith("camera_")
            if path in OFF or camera:
                subprocess.run(["fdtput", "-t", "s", str(target), path, "status", "disabled"], check=True)
        for path in dedicated_supplies(tree):
            subprocess.run(["fdtput", "-d", str(target), path, "regulator-boot-on"], check=True)
        # Atomic no-replace publication, including when output is a symlink.
        os.link(target, args.output)


if __name__ == "__main__":
    main()
