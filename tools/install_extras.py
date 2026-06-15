"""
Installer script for optional heavy dependencies required for advanced features.

Usage:
    python tools/install_extras.py --env .venv

This script tries to install packages into the Python environment used to run it.
It is safe to run; errors are reported but do not stop the script.
"""
import subprocess
import sys
import argparse

EXTRAS = [
    "librosa",
    "soundfile",
    "torch",
    "grpcio",
    "open3d",
    "websockets",
]


def run(cmd):
    print("\n$ ", " ".join(cmd))
    try:
        subprocess.check_call(cmd)
        return True
    except subprocess.CalledProcessError as e:
        print("Failed:", e)
        return False


def install(packages, python_exec=None):
    if python_exec is None:
        python_exec = sys.executable
    for pkg in packages:
        print(f"Installing {pkg}...")
        success = run([python_exec, "-m", "pip", "install", pkg])
        if not success:
            if pkg == "open3d":
                print(
                    "Optional dependency 'open3d' is not available for this Python version "
                    "on PyPI. Skipping it and continuing with the remaining extras."
                )
            else:
                print(f"Optional dependency '{pkg}' failed to install. Continuing.")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--python", help="Python executable to use (default: current)")
    args = p.parse_args()
    install(EXTRAS, python_exec=args.python)


if __name__ == "__main__":
    main()
