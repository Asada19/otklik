"""Вышедшая раньше версия сама находит нынешнюю по открытому latest.json, ставит её и запускается уже новой, как у людей.

    python .github/update_check.py v1.1.0     # без версии: с предыдущего выпуска

Только для чистой машины GitHub (check.yml): ставит и обновляет приложение. Вместо ядра подставное: оно просит проверить обновление
и поставить его, как это делает кнопка в окне, и записывает, оболочка какой версии его запустила.
"""
import hashlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

RELEASES = "https://github.com/Asada19/otklik/releases"
WAIT = 300
CORE = '''import json, os, sys, time
def note(x):
    with open({log!r}, "a", encoding="utf-8") as f: f.write(x + "\\n")
shell = os.environ["JOBHUNT_SHELL"]
note(f"started {{shell}} {{os.getppid()}}")
print(json.dumps({{"port": 9, "key": "x", "title": "Daymoon", "autostart": False}}), flush=True)
if shell == {old!r}:
    print(json.dumps({{"update": "check"}}), flush=True)
for line in sys.stdin:
    note(line.strip())
    if json.loads(line).get("update", {{}}).get("state") == "ready":
        time.sleep(1)  # человек нажимает не в тот же миг: такую просьбу 1.0.4 и 1.1.0 могли потерять
        print(json.dumps({{"update": "install"}}), flush=True)
note("closed " + shell)
'''


def get(address: str) -> bytes:
    with urllib.request.urlopen(f"{RELEASES}/{address}", timeout=120) as r:
        return r.read()


def fake_core(folder: Path, log: Path, old: str) -> Path:
    body, script = CORE.format(log=str(log), old=old), folder / "core.py"
    if sys.platform == "win32":
        script.write_text(body, encoding="utf-8")
        bat = folder / "core.bat"
        bat.write_text(f'@"{sys.executable}" "{script}"\r\n', encoding="utf-8")
        return bat
    script.write_text(f"#!{sys.executable} -E\n{body}", encoding="utf-8")  # -E: AppImage подменяет PYTHONHOME
    script.chmod(0o755)
    return script


def powershell(command: str) -> str:
    return subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True, text=True, check=False).stdout.strip()


def update(name: str, command: list[str], old: str, new: str, exe: Path | None = None) -> None:
    """Запустить старую и дождаться новой. На Windows новую открывает Проводник, переменные среды до неё не доходят: там смотрим
    на версию установленного файла и на то, что он запущен."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        log = Path(tmp) / "log.txt"
        soft = {"LIBGL_ALWAYS_SOFTWARE": "1", "WEBKIT_DISABLE_COMPOSITING_MODE": "1", "APPIMAGE_EXTRACT_AND_RUN": "1"} if sys.platform == "linux" else {}
        subprocess.Popen(command, env=os.environ | soft | {"JOBHUNT_CORE": str(fake_core(Path(tmp), log, old)), "JOBHUNT_LANG": "en"})
        until, done, lines = time.monotonic() + WAIT, False, []
        while time.monotonic() < until and not done:
            time.sleep(1)
            lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
            if any('"failed"' in x or '"none"' in x for x in lines):
                break
            if exe:
                done = (powershell(f"(Get-Item '{exe}').VersionInfo.ProductVersion") == new
                        and str(exe).lower() in powershell(f"(Get-Process {exe.stem} -ErrorAction SilentlyContinue).Path").lower())
            else:
                done = any(x.startswith(f"started {new} ") for x in lines)
        print(f"--- {name}", *[x for x in lines if '"loading"' not in x], sep="\n", flush=True)
        assert done, f"{name}: новая версия не запустилась"
        assert any(x.startswith(f"started {old} ") for x in lines), f"{name}: первой запустилась не {old}"
        if not exe:  # оболочка сама сказала свой номер процесса: следующая проверка запускает ещё одну
            os.kill(int(lines[max(i for i, x in enumerate(lines) if x.startswith("started "))].split()[2]), signal.SIGTERM)
            time.sleep(3)
        print(f"{name}: {old} → {new}", flush=True)


def previous() -> str:
    out = subprocess.run(["gh", "release", "list", "-R", "Asada19/otklik", "--exclude-drafts", "--json", "tagName", "-L", "2"], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)[1]["tagName"]


def main(tag: str) -> None:
    if not os.getenv("CI"):
        sys.exit("Запускать только на машине GitHub: проверка ставит и обновляет приложение.")
    tag = tag or previous()
    old, new = tag.removeprefix("v"), json.loads(get("latest/download/latest.json"))["version"]
    assert old != new, "прошлая и нынешняя версии одинаковы"
    was = "Otklik" if old.startswith("1.0.") else "Daymoon"  # до 1.1 приложение называлось иначе
    home = Path(tempfile.mkdtemp()).resolve()  # /var на Mac — ссылка, а обновление из-за ссылок отказывается

    def take(name: str) -> Path:
        (home / name).write_bytes(get(f"download/{tag}/{name}"))
        return home / name

    if sys.platform == "darwin":
        app, disk = home / f"{was}.app", home / "disk"
        subprocess.run(["hdiutil", "attach", "-nobrowse", "-quiet", "-mountpoint", disk, take(f"{was}-mac-arm64.dmg")], check=True)
        subprocess.run(["ditto", disk / app.name, app], check=True)
        update("mac", [str(app / "Contents/MacOS/otklik")], old, new)
        subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    elif sys.platform == "win32":
        subprocess.run([take(f"{was}-windows-x64-setup.exe"), "/S"], check=True, timeout=300)
        exe = Path(os.environ["LOCALAPPDATA"]) / was / "otklik.exe"
        update("windows", [str(exe)], old, new, exe)
    else:
        subprocess.run(["sudo", "apt-get", "install", "-y", "-qq", take(f"{was}-linux-amd64.deb")], check=True)
        update("deb", ["otklik"], old, new)
        said = subprocess.run(["dpkg-query", "-W", "-f", "${Package} ${Version} ${db:Status-Status}\n", "otklik", "daymoon"], capture_output=True, text=True, check=False).stdout
        assert f"daymoon {new} installed" in said and " installed" not in said.replace(f"daymoon {new} installed", ""), said
        image = take(f"{was}-linux-x86_64.AppImage")
        image.chmod(0o755)
        update("appimage", [str(image)], old, new)
        sums = get("latest/download/SHA256SUMS.txt").decode()
        assert f"{hashlib.sha256(image.read_bytes()).hexdigest()}  Daymoon-linux-x86_64.AppImage" in sums


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
