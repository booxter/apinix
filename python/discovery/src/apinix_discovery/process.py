import os
import signal
import subprocess
from collections.abc import Generator
from contextlib import contextmanager, suppress
from pathlib import Path
from select import select
from tempfile import TemporaryDirectory
from time import monotonic


@contextmanager
def running(
    command: list[str], *, env: dict[str, str] | None = None
) -> Generator[subprocess.Popen[bytes]]:
    # Swagger starts the host in a child process. Its startup logs may
    # contain credentials generated for the temporary instance.
    # The discovery adapter supplies a packaged executable and separate arguments.
    with subprocess.Popen(  # noqa: S603
        command,
        env=env,
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    ) as process:
        try:
            yield process
        finally:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)


def read_output(command: list[str], *arguments: str, timeout: float = 90) -> bytes:
    """Read the file a command writes, even when the host keeps running."""
    with TemporaryDirectory() as directory:
        path = Path(directory) / "output"
        os.mkfifo(path)
        with (
            os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK), "rb") as pipe,
            running([*command, str(path), *arguments]) as process,
        ):
            return drain(process, pipe.fileno(), timeout)


def drain(process: subprocess.Popen[bytes], fd: int, timeout: float) -> bytes:
    # The writer closing the pipe marks the end of the document, including
    # for version lists where a partial result would also be valid.
    deadline = monotonic() + timeout
    result = bytearray()
    while (remaining := deadline - monotonic()) > 0:
        ready, _, _ = select([fd], [], [], min(remaining, 0.2))
        if ready:
            chunk = os.read(fd, 65536)
            if not chunk:
                return bytes(result)
            result.extend(chunk)
        elif process.poll() is not None:
            raise RuntimeError(
                f"Discovery exited before writing output (status {process.returncode})"
            )
    raise TimeoutError("Timed out waiting for discovery output")
