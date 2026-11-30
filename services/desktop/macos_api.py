"""Las librerías de macOS que usa Nova, cargadas con ctypes y con sus tipos declarados.

Sin declarar los tipos, ctypes corta los apuntadores a 32 bits y la app truena.
"""

import ctypes
from ctypes import c_bool, c_int, c_long, c_void_p

FRAMEWORKS = "/System/Library/Frameworks"
# Donde se publican los eventos de teclado, como si los hiciera la persona.
SESSION_EVENT_TAP = 1

core_foundation = ctypes.CDLL(f"{FRAMEWORKS}/CoreFoundation.framework/CoreFoundation")
core_graphics = ctypes.CDLL(f"{FRAMEWORKS}/CoreGraphics.framework/CoreGraphics")
application_services = ctypes.CDLL(
    f"{FRAMEWORKS}/ApplicationServices.framework/ApplicationServices"
)
carbon = ctypes.CDLL(f"{FRAMEWORKS}/Carbon.framework/Carbon")

core_foundation.CFArrayGetCount.argtypes = [c_void_p]
core_foundation.CFArrayGetCount.restype = c_long
core_foundation.CFArrayGetValueAtIndex.argtypes = [c_void_p, c_long]
core_foundation.CFArrayGetValueAtIndex.restype = c_void_p
core_foundation.CFDictionaryGetValue.argtypes = [c_void_p, c_void_p]
core_foundation.CFDictionaryGetValue.restype = c_void_p
core_foundation.CFDictionaryCreate.argtypes = [
    c_void_p,
    c_void_p,
    c_void_p,
    c_long,
    c_void_p,
    c_void_p,
]
core_foundation.CFDictionaryCreate.restype = c_void_p
core_foundation.CFNumberGetValue.argtypes = [c_void_p, c_int, c_void_p]
core_foundation.CFNumberGetValue.restype = c_bool
core_foundation.CFRelease.argtypes = [c_void_p]
core_graphics.CGWindowListCopyWindowInfo.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
core_graphics.CGWindowListCopyWindowInfo.restype = c_void_p
core_graphics.CGPreflightScreenCaptureAccess.restype = c_bool
core_graphics.CGRequestScreenCaptureAccess.restype = c_bool
core_graphics.CGEventSourceSecondsSinceLastEventType.argtypes = [c_int, ctypes.c_uint32]
core_graphics.CGEventSourceSecondsSinceLastEventType.restype = ctypes.c_double
core_graphics.CGEventSourceKeyState.argtypes = [c_int, ctypes.c_uint16]
core_graphics.CGEventSourceKeyState.restype = c_bool
core_graphics.CGEventCreateKeyboardEvent.argtypes = [c_void_p, ctypes.c_uint16, c_bool]
core_graphics.CGEventCreateKeyboardEvent.restype = c_void_p
core_graphics.CGEventSetFlags.argtypes = [c_void_p, ctypes.c_uint64]
core_graphics.CGEventKeyboardSetUnicodeString.argtypes = [c_void_p, c_long, c_void_p]
core_graphics.CGEventPost.argtypes = [c_int, c_void_p]
application_services.AXIsProcessTrustedWithOptions.argtypes = [c_void_p]
application_services.AXIsProcessTrustedWithOptions.restype = c_bool
carbon.IsSecureEventInputEnabled.restype = c_bool
