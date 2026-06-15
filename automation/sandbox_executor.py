import subprocess
import sys
import os
import shlex
import platform
import threading

try:
    import resource
except Exception:
    resource = None


def run_sandboxed(command, timeout=300, cwd=None):
    """Run a command in a restricted sandbox where possible.
    - On Unix: apply basic RLIMIT_CPU and RLIMIT_AS limits (best-effort).
    - On Windows: runs with timeout only.
    Returns (returncode, stdout+stderr)
    """
    def _preexec():
        if resource:
            try:
                # 60s CPU time
                resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
                # 300MB address space
                resource.setrlimit(resource.RLIMIT_AS, (300 * 1024 * 1024, 300 * 1024 * 1024))
            except Exception:
                pass
    try:
        if isinstance(command, str):
            cmd = command if platform.system() == 'Windows' else shlex.split(command)
        else:
            cmd = command
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=cwd,
            preexec_fn=_preexec if resource and platform.system() != 'Windows' else None,
            text=True,
            shell=False,
        )
        try:
            out, _ = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, _ = proc.communicate(timeout=5)
            return 124, (out or "") + "\n[timeout]"
        return proc.returncode, out or ""
    except Exception as e:
        return -1, str(e)

if __name__ == '__main__':
    import sys
    cmd = ' '.join(sys.argv[1:])
    rc, out = run_sandboxed(cmd, timeout=60)
    print(out)
    sys.exit(rc)
