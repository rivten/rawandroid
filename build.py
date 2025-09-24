import subprocess
import time
import pathlib
import os
import logging
from dotenv import load_dotenv

logging.basicConfig(filename="build.log",
                    level=logging.INFO,
                    format='%(asctime)s - %(levelname)s: %(message)s'
)

load_dotenv('config.env')

APP_NAME = os.getenv("APP_NAME")
JAVA_8_PATH = os.getenv("JAVA_8_PATH")
ANDROID_SDK_PATH = os.getenv("ANDROID_SDK_PATH")

build_tools: str = os.getenv("BUILD_TOOLS")
platform: str = os.getenv("PLATFORM")

ANDROID_BUILD_TOOL_PATH = ANDROID_SDK_PATH + "/build-tools/" + build_tools
ANDROID_PLATFORM_PATH = ANDROID_SDK_PATH + "/platforms/android-" + platform

env = os.environ.copy()
env['JAVA_HOME'] = JAVA_8_PATH
env['PATH'] = env['PATH'] + '/bin;' + env['PATH']

def do_command(c, message=''):
    if message:
        print(message)
        logging.info(message)

    start_time = time.time()
    print(f">> Executing command {c}")
    logging.info(f">> Executing command {c}")

    resultado = subprocess.run(c, env=env, capture_output=True, text=True)
    end_time = time.time()

    print(f"Took {end_time - start_time} secs")
    logging.info(f"Took {end_time - start_time} secs")
    print("Output:", resultado.stdout)
    logging.info(f"Output: {resultado.stdout}",)

    print("")


def list_all_files_extension(path, extension):
    files = []
    ext = '.' + extension

    def walk_dir_recursively(dir):
        for file in os.listdir(dir):
            path = os.path.join(dir, file)
            if os.path.isdir(path):
                walk_dir_recursively(path)
            elif file.endswith(ext):
                files.append(path)
    
    walk_dir_recursively(path)
    return files


def locate_file_path(dir, file):
    for f in os.listdir(dir):
        path = os.path.join(dir, f)
        if f == file:
            return path
        elif os.path.isdir(path):
            return locate_file_path(path, file)


if not pathlib.Path("build").exists():
    pathlib.Path("build").mkdir()

if not pathlib.Path("build/java").exists():
    pathlib.Path("build/java").mkdir()


# generate resource file R.java
do_command([
    ANDROID_BUILD_TOOL_PATH + "/aapt",
    "package", "-f", "-m",
    "-S", "resources",
    "-J", "build/java",
    "-M", "src/AndroidManifest.xml",
    "-I", ANDROID_PLATFORM_PATH + "/android.jar",
], message="Generate resource file R.java")

# compile java classes
do_command([
    "javac",
    "--release", "8",
    "-d", "build/obj",
    "-classpath", ANDROID_PLATFORM_PATH + "/android.jar"]
     + list_all_files_extension('src', 'java') +
    [locate_file_path('build/java', 'R.java')],
    message="Compile Java classes"
)

# 
do_command([
    ANDROID_BUILD_TOOL_PATH + "/d8.bat",
    "--output", "build/",
    "--classpath", ANDROID_PLATFORM_PATH + "/android.jar",
    ] + list_all_files_extension('build', 'class'),
    message="Dexing Java bytecode")

if pathlib.Path(f"build/{APP_NAME}.unsigned.apk").exists():
    pathlib.Path(f"build/{APP_NAME}.unsigned.apk").unlink()

# generating apk
do_command([
    ANDROID_BUILD_TOOL_PATH + "/aapt",
    "package", "-f",
    "-M", "src/AndroidManifest.xml",
    "-S", "resources",
    "-I", ANDROID_PLATFORM_PATH + "/android.jar",
    "-F", f"build/{APP_NAME}.unsigned.apk",
    "build"],
    message="Generating APK")

if pathlib.Path(f"build/{APP_NAME}.apk").exists():
    pathlib.Path(f"build/{APP_NAME}.apk").unlink()

# align the apk
do_command([
    ANDROID_BUILD_TOOL_PATH + "/zipalign",
    "-v", "4",
    f"build/{APP_NAME}.unsigned.apk",
    f"build/{APP_NAME}.apk"],
    message="Align the APK")

if not pathlib.Path("build/key.keystore").exists():
    do_command([
        "keytool", "-genkeypair",
        "-validity", "1000",
        "-dname", "CN=rivten,O=Android,C=ES",
        "-keystore", "build/key.keystore",
        "-storepass", "password",
        "-keypass", "password",
        "-alias", "rawandroidKey",
        "-keyalg", "RSA",
    ])

# sign the apk
do_command([
    ANDROID_BUILD_TOOL_PATH + "/apksigner.bat",
    "sign",
    "--key-pass", "pass:password",
    "--ks-pass", "pass:password",
    "--ks", "build/key.keystore",
    f"build/{APP_NAME}.apk"],
    message="Sign the APK")
