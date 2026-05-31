
import argparse
import requests
import zipfile
import os
import shutil
from pathlib import Path
import subprocess

GODOT_REPO_URL: str = "https://github.com/godotengine/godot.git"
GODOTSTEAM_REPO_URL: str = "https://codeberg.org/godotsteam/godotsteam.git"
STEAMWORKS_SDK_URL: str = "https://partner.steamgames.com/downloads/" #example: https://partner.steamgames.com/downloads/steamworks_sdk_164.zip

parser = argparse.ArgumentParser()

parser.add_argument("--godotversion", type=str, help="The version of Godot to use", default="4.6.3-stable")
parser.add_argument("--godotsteamversion", type=str, help="Branch, tag, or commit for GodotSteam from Codeberg", default="v4.18.1")
parser.add_argument("--steamsdkversion", type=str, help="Steamworks SDK version", default="164")
args = parser.parse_args()

subprocess.run(
    ["git", "clone", "-b", args.godotversion, GODOT_REPO_URL, 'godot'],
    check=True
)

print(f"Cloned Godot Repository version {args.godotversion}")

subprocess.run(
    ["git", "clone", "-b", args.godotsteamversion, GODOTSTEAM_REPO_URL, 'godot/modules/godotsteam'],
    check=True
)

print(f"Cloned GodotSteam Repository version {args.godotsteamversion}")

#copy the sdk folders into GodotSteam so the Steam SDK is integrated
steam_sdk_public_folder: str = 'steamworks/public'
steam_sdk_redistributable_bin_folder: str = 'steamworks/redistributable_bin'

shutil.copytree(steam_sdk_public_folder, 'godot/modules/godotsteam/sdk/public')
shutil.copytree(steam_sdk_redistributable_bin_folder, 'godot/modules/godotsteam/sdk/redistributable_bin')
print('Copied sdk into GodotSteam folder')

#check if environment variable exists. If not it will be created but might require to restart the computer
#In case this is not set it might be that the later created C# nuget packages might not be found
env_variable:str = os.environ.get('GODOT_VERSION_STATUS')

if env_variable is None:
    print(f"Missing GODOT_VERSION_STATUS environment variable. Needs to be created and computer restarted before running the script again.")
    pass

#As the python file to build Godot is not existing when running the script this needs to be done via cmd line


subprocess.run(
    ["python", "install_d3d12_sdk_windows.py"],
    cwd="godot/misc/scripts"
)

subprocess.run(
    ["scons", "platform=windows", "module_mono_enabled=yes", "production=yes", "d3d12=yes", "use_mingw=yes", "use_llvm=yes"],
    cwd="godot"
)

#Generating C# glue
godot_bin_folder:str = 'godot/bin'
shutil.copyfile('godot/modules/godotsteam/sdk/redistributable_bin/win64/steam_api64.dll', f"{godot_bin_folder}/steam_api64.dll")

godot_binary_name:str = "godot.windows.editor.x86_64.mono.exe"
subprocess.run(
    [f"{godot_binary_name}", "--headless", "--generate-mono-glue", "../modules/mono/glue"],
    cwd="godot/bin",
    shell=True
)

#Adding Nuget Source
#Only needed a single time. 
local_nuget_source_folder:str = "Godot"
SOURCE_NAME = "Godot Nugets"

result = subprocess.run(
    ["dotnet", "nuget", "list", "source"],
    capture_output=True,
    text=True,
    check=True
)

lines = result.stdout.splitlines()
source_path = None

# Pfad der Source auslesen
for i, line in enumerate(lines):
    if SOURCE_NAME.lower() in line.lower():
        if i + 1 < len(lines):
            source_path = lines[i + 1].strip()
            break

source_exists = SOURCE_NAME.lower() in result.stdout.lower()

# Falls nicht vorhanden -> hinzufügen
if not source_exists:
    subprocess.run(
        ["dotnet", "nuget", "add", "source", str(local_nuget_source_folder), "--name", SOURCE_NAME],
        check=True
    )

    source_dir = Path(source_path)
    source_dir.mkdir(parents=True, exist_ok=True)


#Build Assemblies / Nugets
subprocess.run(
    ["python", "build_assemblies.py", "--godot-output-dir", "../../../bin", "--push-nupkgs-local", source_path],
    cwd="godot/modules/mono/build_scripts",
    check=True
)
