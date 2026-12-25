#!/usr/bin/env python3
"""
Step 1 patcher for official DrKLO/Telegram:
- Injects TG_API_ID and TG_API_HASH into BuildVars.java (from GitHub Secrets)
- Changes AppName / AppNameBeta to Oceangram in strings.xml
- Changes defaultConfig.applicationId in TMessagesProj_App/build.gradle and matching package_name in google-services.json
- Replaces ic_launcher.png / ic_launcher_round.png with Oceangram icons
Fails loudly if expected official strings are not found.
"""
import json
import os
import re
import shutil
import sys
from pathlib import Path

APP_NAME = "Oceangram"
APP_ID_STR = "com.oceangram.app"

repo_root = Path(sys.argv[1]).resolve()
overlay_root = Path(sys.argv[2]).resolve()

api_id = os.environ.get("TG_API_ID", "").strip()
api_hash = os.environ.get("TG_API_HASH", "").strip()
if not api_id.isdigit() or not api_hash:
    sys.exit("ERROR: TG_API_ID (integer) and TG_API_HASH must be set via GitHub Secrets.")

# 1. BuildVars.java (verified path in DrKLO/Telegram)
build_vars = repo_root / "TMessagesProj/src/main/java/org/telegram/messenger/BuildVars.java"
if not build_vars.exists():
    sys.exit(f"ERROR: Not found: {build_vars}")
src = build_vars.read_text(encoding="utf-8")

new_src, c1 = re.subn(
    r"(public\s+static\s+int\s+APP_ID\s*=\s*)\d+(\s*;)",
    rf"\g<1>{api_id}\2",
    src,
    count=1,
)
new_src, c2 = re.subn(
    r'(public\s+static\s+String\s+APP_HASH\s*=\s*)"[^"]*"(\s*;)',
    rf'\g<1>"{api_hash}"\2',
    new_src,
    count=1,
)
if c1 != 1 or c2 != 1:
    sys.exit(f"ERROR: Failed to patch APP_ID/APP_HASH in {build_vars} (c1={c1}, c2={c2})")
build_vars.write_text(new_src, encoding="utf-8")
print("OK: Patched BuildVars.java")

# 2. strings.xml (verified path in DrKLO/Telegram)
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

# 3. applicationId in TMessagesProj_App/build.gradle (real DrKLO/Telegram uses defaultConfig.applicationId = APP_PACKAGE)
app_gradle = repo_root / "TMessagesProj_App/build.gradle"
if not app_gradle.exists():
    sys.exit(f"ERROR: Not found: {app_gradle}")
gd = app_gradle.read_text(encoding="utf-8")
if "defaultConfig.applicationId = APP_PACKAGE" in gd:
    gd = gd.replace(
        "defaultConfig.applicationId = APP_PACKAGE",
        f'defaultConfig.applicationId = "{APP_ID_STR}"',
        1,
    )
    app_gradle.write_text(gd, encoding="utf-8")
    print(f"OK: Patched defaultConfig.applicationId -> {APP_ID_STR} in TMessagesProj_App/build.gradle")
elif 'applicationId "org.telegram.messenger"' in gd:
    gd = gd.replace('applicationId "org.telegram.messenger"', f'applicationId "{APP_ID_STR}"', 1)
    app_gradle.write_text(gd, encoding="utf-8")
    print(f"OK: Patched applicationId -> {APP_ID_STR} in TMessagesProj_App/build.gradle")
elif "applicationId 'org.telegram.messenger'" in gd:
    gd = gd.replace("applicationId 'org.telegram.messenger'", f"applicationId '{APP_ID_STR}'", 1)
    app_gradle.write_text(gd, encoding="utf-8")
    print(f"OK: Patched applicationId -> {APP_ID_STR} in TMessagesProj_App/build.gradle")
else:
    print("WARN: Exact applicationId string not matched — inspect TMessagesProj_App/build.gradle manually.")
    for i, line in enumerate(gd.splitlines(), 1):
        if "applicationId" in line:
            print(f"  L{i}: {line}")
    sys.exit(1)

# 4. Keep Firebase google-services.json valid for the new package_name (if present)
gs_path = repo_root / "TMessagesProj_App/google-services.json"
if gs_path.exists():
    gs = json.loads(gs_path.read_text(encoding="utf-8"))
    for client in gs.get("client", []):
        info = client.get("client_info", {}).get("android_client_info", {})
        if info.get("package_name") == "org.telegram.messenger":
            info["package_name"] = APP_ID_STR
    gs_path.write_text(json.dumps(gs, indent=2), encoding="utf-8")
    print(f"OK: Updated google-services.json package_name -> {APP_ID_STR}")

# 5. Replace launcher icons inside TMessagesProj/src/main/res and TMessagesProj_App/src/main/res (wherever mipmap exists)
icons_dir = overlay_root / "icons"
copied = 0
for target_res in [
    repo_root / "TMessagesProj/src/main/res",
    repo_root / "TMessagesProj_App/src/main/res",
]:
    if not target_res.exists():
        continue
    for density_dir in sorted(icons_dir.glob("mipmap-*")):
        dst_dir = target_res / density_dir.name
        if dst_dir.exists():
            for png in density_dir.glob("*.png"):
                shutil.copy2(png, dst_dir / png.name)
                copied += 1
print(f"OK: Replaced {copied} launcher icon files") 
