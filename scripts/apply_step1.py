#!/usr/bin/env python3
"""
Step 1 patcher for official DrKLO/Telegram:
- Injects TG_API_ID and TG_API_HASH into BuildVars.java (from GitHub Secrets)
- Changes AppName / AppNameBeta to Oceangram in strings.xml
- Changes defaultConfig.applicationId in TMessagesProj_App/build.gradle and package_name in google-services.json
- Finds any image in overlay/icons/ and auto-resizes it into all mipmap-* launcher icons
"""
import json
import os
import re
import sys
from pathlib import Path
from PIL import Image, ImageDraw

APP_NAME = "Oceangram"
APP_ID_STR = "com.oceangram.app"

repo_root = Path(sys.argv[1]).resolve()
overlay_root = Path(sys.argv[2]).resolve()

api_id = os.environ.get("TG_API_ID", "").strip()
api_hash = os.environ.get("TG_API_HASH", "").strip()
if not api_id.isdigit() or not api_hash:
    sys.exit("ERROR: TG_API_ID (integer) and TG_API_HASH must be set via GitHub Secrets.")

# 1. BuildVars.java
build_vars = repo_root / "TMessagesProj/src/main/java/org/telegram/messenger/BuildVars.java"
if not build_vars.exists():
    sys.exit(f"ERROR: Not found: {build_vars}")
src = build_vars.read_text(encoding="utf-8")
new_src, c1 = re.subn(r"(public\s+static\s+int\s+APP_ID\s*=\s*)\d+(\s*;)", rf"\g<1>{api_id}\2", src, count=1)
new_src, c2 = re.subn(r'(public\s+static\s+String\s+APP_HASH\s*=\s*)"[^"]*"(\s*;)', rf'\g<1>"{api_hash}"\2', new_src, count=1)
if c1 != 1 or c2 != 1:
    sys.exit(f"ERROR: Failed to patch APP_ID/APP_HASH in {build_vars} (c1={c1}, c2={c2})")
build_vars.write_text(new_src, encoding="utf-8")
print("OK: Patched BuildVars.java")

# 2. strings.xml
strings_xml = repo_root / "TMessagesProj/src/main/res/values/strings.xml"
if not strings_xml.exists():
    sys.exit(f"ERROR: Not found: {strings_xml}")
sx = strings_xml.read_text(encoding="utf-8")
sx, s1 = re.subn(r'(<string name="AppName">)[^<]*(</string>)', rf"\1{APP_NAME}\2", sx, count=1)
sx, s2 = re.subn(r'(<string name="AppNameBeta">)[^<]*(</string>)', rf"\1{APP_NAME} Beta\2", sx, count=1)
if s1 != 1 or s2 != 1:
    sys.exit(f"ERROR: Failed to patch AppName/AppNameBeta in {strings_xml} (s1={s1}, s2={s2})")
strings_xml.write_text(sx, encoding="utf-8")
print("OK: Patched strings.xml")

# 3. applicationId in TMessagesProj_App/build.gradle
app_gradle = repo_root / "TMessagesProj_App/build.gradle"
if not app_gradle.exists():
    sys.exit(f"ERROR: Not found: {app_gradle}")
gd = app_gradle.read_text(encoding="utf-8")
if "defaultConfig.applicationId = APP_PACKAGE" in gd:
    gd = gd.replace("defaultConfig.applicationId = APP_PACKAGE", f'defaultConfig.applicationId = "{APP_ID_STR}"', 1)
    app_gradle.write_text(gd, encoding="utf-8")
    print(f"OK: Patched defaultConfig.applicationId -> {APP_ID_STR}")
elif 'applicationId "org.telegram.messenger"' in gd:
    gd = gd.replace('applicationId "org.telegram.messenger"', f'applicationId "{APP_ID_STR}"', 1)
    app_gradle.write_text(gd, encoding="utf-8")
    print(f"OK: Patched applicationId -> {APP_ID_STR}")
else:
    sys.exit("ERROR: applicationId pattern not matched in TMessagesProj_App/build.gradle")

# 4. google-services.json
gs_path = repo_root / "TMessagesProj_App/google-services.json"
if gs_path.exists():
    gs = json.loads(gs_path.read_text(encoding="utf-8"))
    for client in gs.get("client", []):
        info = client.get("client_info", {}).get("android_client_info", {})
        if info.get("package_name") == "org.telegram.messenger":
            info["package_name"] = APP_ID_STR
    gs_path.write_text(json.dumps(gs, indent=2), encoding="utf-8")
    print(f"OK: Updated google-services.json package_name -> {APP_ID_STR}")

# 5. Auto-find and resize icon from overlay/icons/
icons_dir = overlay_root / "icons"
candidates = [p for p in icons_dir.glob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}]
if not candidates:
    print("WARN: No image found in overlay/icons/ — keeping default icon.")
    sys.exit(0)

src_icon = Image.open(candidates[0]).convert("RGBA")
print(f"OK: Using source icon {candidates[0].name} ({src_icon.size})")

def make_round(img: Image.Image) -> Image.Image:
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, img.size[0], img.size[1]), fill=255)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out

replaced = 0
for target_res in [
    repo_root / "TMessagesProj/src/main/res",
    repo_root / "TMessagesProj_App/src/main/res",
]:
    if not target_res.exists():
        continue
    for mipmap_dir in sorted(target_res.glob("mipmap-*")):
        if mipmap_dir.name == "mipmap-anydpi-v26":
            continue
        for fname in ["ic_launcher.png", "ic_launcher_round.png", "ic_launcher.webp", "ic_launcher_round.webp", "ic_launcher_foreground.png", "ic_launcher_foreground.webp"]:
            dst = mipmap_dir / fname
            if not dst.exists():
                continue
            with Image.open(dst) as old_im:
                size = old_im.size
            resized = src_icon.resize(size, Image.LANCZOS)
            if "round" in fname:
                resized = make_round(resized)
            fmt = "WEBP" if dst.suffix.lower() == ".webp" else "PNG"
            resized.save(dst, format=fmt)
            replaced += 1

print(f"OK: Replaced {replaced} launcher icon files with Oceangram icon") 
