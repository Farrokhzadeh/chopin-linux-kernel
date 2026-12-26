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
    "/disp_leds", "/dsi_te",
    "/i2c9@11CB1000/i2c_lcd_dvdd@50", "/kd_camera_hw1@1a004000",
    "/camera_af_hw_node", "/md1_sim1_hot_plug_eint", "/md1_sim2_hot_plug_eint",
    "/i2c7@11D03000/st21nfc@08", "/i2c7@11D03000/nfc@08", "/nfc", "/irq_nfc",
    "/mt6359regulator/ldo_vaud18",
}


# Require both the endpoint path and compatible. Keep the bias client at
# 0x11 available for the one-shot K10A shutdown. Never disable a parent bus,
# the shared CONNSYS node at the BT address, or a clock or power provider.
ENDPOINTS = {
    "/spi0@1100a000/ts_novatek@0": "novatek,NVT-ts-spi",
    "/disp_pwm0@1100e000": "mediatek,disp_pwm0",
    "/gps@18c00000": "mediatek,mt6885-gps",
    "/bt@18000000": "mediatek,bt",
    "/i2c6@11f01000/nfc@08": "mediatek,nfc",
    "/i2c6@11f01000/cs35l41@40": "cirrus,cs35l41",
    "/i2c6@11f01000/cs35l41@42": "cirrus,cs35l41",
    "/sound": "mediatek,mt6885-mt6359-sound",
    "/mt6359_snd": "mediatek,mt6359-sound",
    "/snd_audio_dsp": "mediatek,snd_audio_dsp",
    "/mtk-btcvsd-snd@18830000": "mediatek,mtk-btcvsd-snd",
    "/mt6885-afe-pcm@11210000": "mediatek,mt6885-sound",
    "/venc@17000000": "mediatek,mt6885-vcodec-enc",
    "/venc@17820000": "mediatek,venc",
    "/vdec@16000000": "mediatek,mt6885-vcodec-dec",
    "/vdec@16020000": "mediatek,vdec",
    "/vcu@16000000": "mediatek-vcu",
    "/seninf_top@1a004000": "mediatek,seninf_top",
    "/ccu@1a101000": "mediatek,ccu",
    "/flashlight_core": "mediatek,flashlight_core",
    "/flashlights_mt6360": "mediatek,flashlights_mt6360",
}
for prefix, start, stride, count in (
        ("seninf", 0x1a004000, 0x1000, 8),
        ("cam", 0x1a030000, 0x20000, 3),
        ("camsv", 0x1a090000, 0x1000, 8)):
    for index in range(count):
        name = f"{prefix}{index + 1}"
        ENDPOINTS[f"/{name}@{start + index * stride:x}"] = f"mediatek,{name}"


def unused_endpoint(path, props):
    if path in OFF:
        return True
    compatible = props.get("compatible", b"").split(b"\0")
    expected = ENDPOINTS.get(path.lower())
    if expected:
        return expected.encode("ascii") in compatible
    parts = path.split("/")
    if len(parts) != 3 or not parts[1].startswith("i2c"):
        return False
    name = parts[2].partition("@")[0]
    if name in {f"camera_eeprom{i}" for i in range(5)}:
        return b"mediatek,camera_eeprom" in compatible
    return name.startswith("camera_") and f"mediatek,{name}".encode("ascii") in compatible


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
        for path, props in tree.items():
            if unused_endpoint(path, props):
                subprocess.run(["fdtput", "-t", "s", str(target), path, "status", "disabled"], check=True)
        for path in dedicated_supplies(tree):
            subprocess.run(["fdtput", "-d", str(target), path, "regulator-boot-on"], check=True)
        # Atomic no-replace publication, including when output is a symlink.
        os.link(target, args.output)


if __name__ == "__main__":
    main()
