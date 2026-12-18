"""Windows Unicode file picker, with no dependency on a Python GUI framework."""
import ctypes as c
import sys
from pathlib import Path

PTR = c.c_void_p
DWORD = c.c_uint32
WORD = c.c_uint16
WCHAR_PTR = c.c_wchar_p

class OPENFILENAMEW(c.Structure):
    _fields_ = [
        ("lStructSize", DWORD), ("hwndOwner", PTR), ("hInstance", PTR),
        ("lpstrFilter", WCHAR_PTR), ("lpstrCustomFilter", PTR),
        ("nMaxCustFilter", DWORD), ("nFilterIndex", DWORD),
        ("lpstrFile", PTR), ("nMaxFile", DWORD),
        ("lpstrFileTitle", PTR), ("nMaxFileTitle", DWORD),
        ("lpstrInitialDir", WCHAR_PTR), ("lpstrTitle", WCHAR_PTR),
        ("Flags", DWORD), ("nFileOffset", WORD), ("nFileExtension", WORD),
        ("lpstrDefExt", WCHAR_PTR), ("lCustData", PTR), ("lpfnHook", PTR),
        ("lpTemplateName", WCHAR_PTR), ("pvReserved", PTR),
        ("dwReserved", DWORD), ("FlagsEx", DWORD),
    ]

def parse_selection(buffer):
    raw = buffer.partition("\0\0")[0]
    if not raw:
        return []
    first, *files = raw.split("\0")
    if not files:
        return [Path(first)]
    return [Path(first) / name for name in files if name]

def native_picker():
    dll = c.WinDLL("comdlg32.dll", winmode=0x800)  # system32
    dll.GetOpenFileNameW.argtypes = [c.POINTER(OPENFILENAMEW)]
    dll.GetOpenFileNameW.restype = c.c_int
    dll.CommDlgExtendedError.argtypes = []
    dll.CommDlgExtendedError.restype = DWORD
    buf = c.create_unicode_buffer(65536)
    filters = c.create_unicode_buffer("Box photos\0*.jpg;*.jpeg;*.png;*.webp\0\0")
    ofn = OPENFILENAMEW()
    ofn.lStructSize = c.sizeof(ofn)
    ofn.lpstrFilter = c.cast(filters, WCHAR_PTR)
    ofn.nFilterIndex = 1
    ofn.lpstrFile = c.addressof(buf)
    ofn.nMaxFile = len(buf)
    ofn.lpstrTitle = "BoxScan - Select photos of ONE item (Ctrl or Shift)"
    # Explorer, multiselect, file must exist, preserve current directory, hide read-only.
    ofn.Flags = 0x80000 | 0x200 | 0x1000 | 0x8 | 0x4
    if dll.GetOpenFileNameW(c.byref(ofn)):
        return parse_selection(buf[:])
    code = dll.CommDlgExtendedError()
    if code:
        raise OSError(f"Windows file dialog: 0x{code:04x}")
    return []

def select_photos(args):
    if args:
        return list(dict.fromkeys(Path(arg) for arg in args))
    if sys.platform == "win32":
        try:
            return native_picker()
        except OSError as exc:
            print(exc)
    print("Paste a photo path, one per line. Press Enter on an empty line to finish.")
    photos = []
    while True:
        line = input("Photo: ").strip().strip('"')
        if not line:
            return photos
        path = Path(line)
        if not path.is_file():
            print("File not found.")
        elif path not in photos:
            photos.append(path)
