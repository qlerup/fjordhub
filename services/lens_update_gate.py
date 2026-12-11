"""Cross-container admission on a shared bind mount. Kernel locks die with their owner."""
import fcntl
import time
from contextlib import contextmanager


class UpdateBusy(Exception):
    pass


def lock(root, name, mode):
    root.mkdir(parents=True, exist_ok=True)
    stream = (root / name).open("a+b")
    try:
        fcntl.flock(stream, mode | fcntl.LOCK_NB)
    except BlockingIOError:
        stream.close()
        return None
    return stream


def live_transfers(root, cleanup=False):
    for lease in root.glob("transfer-*"):
        try:
            if lease.stat().st_mtime > time.time():
                return True
            if cleanup:
                lease.unlink()
        except FileNotFoundError:
            continue
    return False


@contextmanager
def maintenance(root, waiting):
    owner = lock(root, "updater", fcntl.LOCK_EX)
    if owner is None:
        raise UpdateBusy("En anden FjordLens-opdatering er allerede i kø eller i gang.")
    with owner, (root / "intent").open("a+b") as intent:
        fcntl.flock(intent, fcntl.LOCK_EX)
        announced = False
        while True:
            # Let admitted batches acquire work between chunks while their
            # heartbeat is live. Recheck under the exclusive lock at handoff.
            if not live_transfers(root):
                work = lock(root, "work", fcntl.LOCK_EX)
                if work is not None:
                    with work:
                        if not live_transfers(root, cleanup=True):
                            yield
                            return
            if not announced:
                waiting()
                announced = True
            time.sleep(1)
