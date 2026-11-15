"""Image dimension probing (PNG/GIF/JPEG/WebP) without Pillow."""


def image_size(data: bytes, mime: str) -> tuple[int | None, int | None]:
    """Read PNG/GIF/JPEG/WebP dimensions without an image library."""
    try:
        if mime == 'image/png' and data[:8] == b'\x89PNG\r\n\x1a\n':
            return int.from_bytes(data[16:20], 'big'), int.from_bytes(data[20:24], 'big')
        if mime == 'image/gif' and data[:3] == b'GIF':
            return int.from_bytes(data[6:8], 'little'), int.from_bytes(data[8:10], 'little')
        if mime == 'image/jpeg':
            return _jpeg_size(data)
        if mime == 'image/webp' and data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            return _webp_size(data)
    except (IndexError, ValueError):
        return None, None
    return None, None


def _jpeg_size(data: bytes) -> tuple[int | None, int | None]:
    index = 2
    while index + 9 < len(data):
        if data[index] != 0xFF:
            index += 1
            continue
        marker = data[index + 1]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            return int.from_bytes(data[index + 7:index + 9], 'big'), \
                int.from_bytes(data[index + 5:index + 7], 'big')
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            index += 2
            continue
        length = int.from_bytes(data[index + 2:index + 4], 'big')
        if length < 2:
            break
        index += 2 + length
    return None, None


def _webp_size(data: bytes) -> tuple[int | None, int | None]:
    chunk = data[12:16]
    if chunk == b'VP8X':
        width = int.from_bytes(data[24:27], 'little') + 1
        height = int.from_bytes(data[27:30], 'little') + 1
        return width, height
    if chunk == b'VP8 ':
        width = int.from_bytes(data[26:28], 'little') & 0x3FFF
        height = int.from_bytes(data[28:30], 'little') & 0x3FFF
        return width, height
    if chunk == b'VP8L':
        bits = int.from_bytes(data[21:25], 'little')
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    return None, None


