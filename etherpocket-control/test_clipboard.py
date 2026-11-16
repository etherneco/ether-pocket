import ctypes
import io
import unittest
from unittest.mock import Mock, patch

from PIL import Image
from windows_clipboard import copy_image


class ClipboardTests(unittest.TestCase):
    def setUp(self):
        self.memory = ctypes.create_string_buffer(4096)
        self.kernel = Mock()
        self.user = Mock()
        self.kernel.GlobalAlloc.return_value = 123
        self.kernel.GlobalLock.return_value = ctypes.addressof(self.memory)
        self.user.OpenClipboard.return_value = 1
        self.user.EmptyClipboard.return_value = 1
        self.user.SetClipboardData.return_value = 123
        self.loader = patch('windows_clipboard.ctypes.WinDLL', side_effect=[self.kernel, self.user])
        self.loader.start()
        self.addCleanup(self.loader.stop)
        self.image = Image.new('RGB', (3, 2), '#123456')

    def test_copies_bitmap_pixels_and_transfers_memory_ownership(self):
        copy_image(self.image, 456)
        size = self.kernel.GlobalAlloc.call_args.args[1]
        dib = self.memory.raw[:size]
        header = b'BM' + (size + 14).to_bytes(4, 'little') + b'\0' * 4 + (54).to_bytes(4, 'little')
        restored = Image.open(io.BytesIO(header + dib))
        self.assertEqual(restored.size, self.image.size)
        self.assertEqual(restored.tobytes(), self.image.tobytes())
        self.user.OpenClipboard.assert_called_once_with(456)
        self.user.SetClipboardData.assert_called_once_with(8, 123)
        self.user.CloseClipboard.assert_called_once()
        self.kernel.GlobalFree.assert_not_called()

    def test_busy_clipboard_frees_memory_without_emptying_clipboard(self):
        self.user.OpenClipboard.return_value = 0
        with self.assertRaises(OSError):
            copy_image(self.image, 456)
        self.kernel.GlobalFree.assert_called_once_with(123)
        self.user.EmptyClipboard.assert_not_called()
        self.user.CloseClipboard.assert_not_called()

    def test_failed_copy_closes_clipboard_and_frees_memory(self):
        self.user.SetClipboardData.return_value = 0
        with self.assertRaises(OSError):
            copy_image(self.image, 456)
        self.user.CloseClipboard.assert_called_once()
        self.kernel.GlobalFree.assert_called_once_with(123)

    def test_failed_lock_frees_memory_without_opening_clipboard(self):
        self.kernel.GlobalLock.return_value = None
        with self.assertRaises(OSError):
            copy_image(self.image, 456)
        self.kernel.GlobalFree.assert_called_once_with(123)
        self.user.OpenClipboard.assert_not_called()


if __name__ == '__main__':
    unittest.main()
