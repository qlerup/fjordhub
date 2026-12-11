import fcntl
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from services.install_state import InstallState
from services.update_manager import UpdateManager


class LensUpdateAdmissionTest(unittest.TestCase):
    def test_waits_before_git_or_recreation_then_resumes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gate = root / '.fjordlens-update'
            gate.mkdir()
            manager = UpdateManager(InstallState(root / 'state.json'))
            waiting = threading.Event()
            with (gate / 'work').open('w') as active, patch.object(
                manager, '_git_info', return_value={'ok': True, 'update_available': False}
            ) as git, patch.object(manager, 'fjordlens_memory_needs_activation', return_value=False), patch.object(
                manager, '_append_job_log', side_effect=lambda _, line: waiting.set() if 'i kø' in line else None
            ):
                fcntl.flock(active, fcntl.LOCK_SH)
                thread = threading.Thread(target=manager._run_update, args=({'id': 'fjordlens'}, root))
                thread.start()
                try:
                    self.assertTrue(waiting.wait(3))
                    git.assert_not_called()
                finally:
                    fcntl.flock(active, fcntl.LOCK_UN)
                    thread.join(5)
                self.assertFalse(thread.is_alive())
                git.assert_called_once()
