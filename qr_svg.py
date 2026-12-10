# -*- coding: utf-8 -*-
"""
Bộ tạo mã QR chuẩn ISO/IEC 18004 viết bằng Python thuần (không cần thư viện ngoài).
Hỗ trợ Byte mode, mức sửa lỗi M (ECC Level M), phiên bản 1..10.
"""

from PIL import Image, ImageDraw

# (total_codewords, ecc_per_block, num_blocks_g1, data_per_g1, num_blocks_g2, data_per_g2)
# Nguồn: Bảng chuẩn ISO/IEC 18004 cho ECC Level M
VERSION_TABLE_M = {
    1:  (26,  10, 1, 16, 0, 0),
    2:  (44,  16, 1, 28, 0, 0),
    3:  (70,  26, 1, 44, 0, 0),
    4:  (100, 18, 2, 32, 0, 0),
    5:  (134, 24, 2, 43, 0, 0),
    6:  (172, 16, 4, 27, 0, 0),
    7:  (196, 18, 4, 31, 0, 0),
    8:  (242, 22, 2, 38, 2, 39),
    9:  (292, 22, 3, 36, 2, 37),
    10: (346, 26, 4, 43, 1, 44),
}

ALIGNMENT_POSITIONS = {
    1: [],
    2: [6, 18],
    3: [6, 22],
    4: [6, 26],
    5: [6, 30],
    6: [6, 34],
    7: [6, 22, 38],
    8: [6, 24, 42],
    9: [6, 26, 46],
    10: [6, 28, 50],
}

REMAINDER_BITS = {1: 0, 2: 7, 3: 7, 4: 7, 5: 7, 6: 7, 7: 0, 8: 0, 9: 0, 10: 0}

# Chuỗi 15-bit format info đã XOR với 0x5412 cho ECC Level M (00), mask 0..7
FORMAT_INFO_M = [
    0b101010000010010,
    0b101000100100101,
    0b101111001111100,
    0b101101101001011,
    0b100010111111001,
    0b100000011001110,
    0b100111110010111,
    0b100101010100000,
]

VERSION_INFO_BITS = {
    7:  0b000111110010010100,
    8:  0b001000010110111100,
    9:  0b001001101010011001,
    10: 0b001010010011010011,
}

# Bảng GF(256) với đa thức sinh x^8 + x^4 + x^3 + x^2 + 1 (0x11D)
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a, b):
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree):
    poly = [1]
    for i in range(degree):
        nxt = [0] * (len(poly) + 1)
        root = _GF_EXP[i]
        for j, c in enumerate(poly):
            nxt[j] ^= c
            nxt[j + 1] ^= _gf_mul(c, root)
        poly = nxt
    return poly


def _rs_remainder(data, ecc_len):
    gen = _rs_generator(ecc_len)
    res = list(data) + [0] * ecc_len
    for i in range(len(data)):
        coef = res[i]
        if coef != 0:
            for j in range(1, len(gen)):
                res[i + j] ^= _gf_mul(gen[j], coef)
    return res[len(data):]


def _pick_version(byte_len):
    for ver in range(1, 11):
        _, _, g1_b, g1_d, g2_b, g2_d = VERSION_TABLE_M[ver]
        cap_bytes = g1_b * g1_d + g2_b * g2_d
        header_bits = 4 + (8 if ver <= 9 else 16)
        if header_bits + byte_len * 8 <= cap_bytes * 8:
            return ver
    raise ValueError("Chuỗi quá dài (vượt quá phiên bản QR 10 – ECC M)")


def _encode_codewords(payload_bytes, ver):
    _, ecc_len, g1_b, g1_d, g2_b, g2_d = VERSION_TABLE_M[ver]
    total_data = g1_b * g1_d + g2_b * g2_d

    bits = []
    def push_bits(val, width):
        for shift in range(width - 1, -1, -1):
            bits.append((val >> shift) & 1)

    # Byte mode indicator = 0100
    push_bits(0b0100, 4)
    push_bits(len(payload_bytes), 8 if ver <= 9 else 16)
    for b in payload_bytes:
        push_bits(b, 8)

    max_bits = total_data * 8
    term = min(4, max_bits - len(bits))
    bits.extend([0] * term)
    while len(bits) % 8 != 0:
        bits.append(0)

    data_cw = []
    for i in range(0, len(bits), 8):
        byte_val = 0
        for b in bits[i:i + 8]:
            byte_val = (byte_val << 1) | b
        data_cw.append(byte_val)

    pad_cycle = [0xEC, 0x11]
    idx = 0
    while len(data_cw) < total_data:
        data_cw.append(pad_cycle[idx % 2])
        idx += 1

    # Chia block & tính ECC
    blocks = []
    ecc_blocks = []
    pos = 0
    for _ in range(g1_b):
        blk = data_cw[pos:pos + g1_d]
        pos += g1_d
        blocks.append(blk)
        ecc_blocks.append(_rs_remainder(blk, ecc_len))
    for _ in range(g2_b):
        blk = data_cw[pos:pos + g2_d]
        pos += g2_d
        blocks.append(blk)
        ecc_blocks.append(_rs_remainder(blk, ecc_len))

    # Trộn xen kẽ (interleave)
    interleaved = []
    max_d = max(g1_d, g2_d)
    for i in range(max_d):
        for blk in blocks:
            if i < len(blk):
                interleaved.append(blk[i])
    for i in range(ecc_len):
        for eblk in ecc_blocks:
            interleaved.append(eblk[i])

    out_bits = []
    for cw in interleaved:
        for shift in range(7, -1, -1):
            out_bits.append((cw >> shift) & 1)
    out_bits.extend([0] * REMAINDER_BITS[ver])
    return out_bits


def _build_base_matrix(ver):
    n = 17 + 4 * ver
    grid = [[None] * n for _ in range(n)]
    is_func = [[False] * n for _ in range(n)]

    def set_func(r, c, val):
        grid[r][c] = bool(val)
        is_func[r][c] = True

    def place_finder(r0, c0):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if not (0 <= r < n and 0 <= c < n):
                    continue
                if 0 <= dr <= 6 and 0 <= dc <= 6:
                    dark = (
                        dr in (0, 6) or dc in (0, 6)
                        or (2 <= dr <= 4 and 2 <= dc <= 4)
                    )
                    set_func(r, c, dark)
                else:
                    set_func(r, c, False)

    place_finder(0, 0)
    place_finder(0, n - 7)
    place_finder(n - 7, 0)

    # Alignment patterns
    pos_list = ALIGNMENT_POSITIONS[ver]
    for ar in pos_list:
        for ac in pos_list:
            if is_func[ar][ac]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dark = max(abs(dr), abs(dc)) != 1
                    set_func(ar + dr, ac + dc, dark)

    # Timing patterns
    for i in range(8, n - 8):
        if not is_func[6][i]:
            set_func(6, i, i % 2 == 0)
        if not is_func[i][6]:
            set_func(i, 6, i % 2 == 0)

    # Dark module
    set_func(n - 8, 8, True)

    # Reserve format info cells
    for i in range(9):
        if not is_func[8][i]:
            set_func(8, i, False)
        if not is_func[i][8]:
            set_func(i, 8, False)
    for i in range(8):
        set_func(8, n - 1 - i, False)
        if i < 7:
            set_func(n - 1 - i, 8, False)

    # Version info (v >= 7)
    if ver >= 7:
        vbits = VERSION_INFO_BITS[ver]
        for i in range(18):
            bit = bool((vbits >> i) & 1)
            a = n - 11 + (i % 3)
            b = i // 3
            set_func(a, b, bit)
            set_func(b, a, bit)

    return grid, is_func


def _apply_format_bits(grid, mask_id):
    n = len(grid)
    fmt = FORMAT_INFO_M[mask_id]
    # Bit 14 (MSB) -> (8, 0) & (n-1, 8); Bit 0 (LSB) -> (0, 8) & (8, n-1)
    for i in range(15):
        bit = bool((fmt >> i) & 1)
        # Copy 1 (top-left)
        if i < 6:
            grid[i][8] = bit
        elif i == 6:
            grid[7][8] = bit
        elif i == 7:
            grid[8][8] = bit
        elif i == 8:
            grid[8][7] = bit
        else:
            grid[8][14 - i] = bit
        # Copy 2 (top-right & bottom-left)
        if i < 8:
            grid[8][n - 1 - i] = bit
        else:
            grid[n - 15 + i][8] = bit


def _mask_cond(mask_id, r, c):
    if mask_id == 0:
        return (r + c) % 2 == 0
    if mask_id == 1:
        return r % 2 == 0
    if mask_id == 2:
        return c % 3 == 0
    if mask_id == 3:
        return (r + c) % 3 == 0
    if mask_id == 4:
        return ((r // 2) + (c // 3)) % 2 == 0
    if mask_id == 5:
        return ((r * c) % 2 + (r * c) % 3) == 0
    if mask_id == 6:
        return (((r * c) % 2 + (r * c) % 3) % 2) == 0
    return (((r + c) % 2 + (r * c) % 3) % 2) == 0


def _penalty_score(grid):
    n = len(grid)
    score = 0
    # Rule 1 & Rule 3 helper
    for is_row in (True, False):
        for i in range(n):
            run_color = None
            run_len = 0
            line = [grid[i][j] if is_row else grid[j][i] for j in range(n)]
            for cell in line:
                if cell == run_color:
                    run_len += 1
                else:
                    if run_len >= 5:
                        score += 3 + (run_len - 5)
                    run_color = cell
                    run_len = 1
            if run_len >= 5:
                score += 3 + (run_len - 5)
            # Rule 3: 1:1:3:1:1 with 4 light either side
            p1 = [False, False, False, False, True, False, True, True, True, False, True]
            p2 = [True, False, True, True, True, False, True, False, False, False, False]
            for j in range(n - 10):
                seg = line[j:j + 11]
                if seg == p1 or seg == p2:
                    score += 40
    # Rule 2: 2x2 blocks
    for r in range(n - 1):
        for c in range(n - 1):
            v = grid[r][c]
            if v == grid[r][c + 1] == grid[r + 1][c] == grid[r + 1][c + 1]:
                score += 3
    # Rule 4: dark ratio
    dark = sum(1 for row in grid for v in row if v)
    total = n * n
    pct = (dark * 100) / total
    k = int(abs(pct - 50) // 5)
    score += k * 10
    return score


def make_qr_matrix(text):
    payload = text.encode("utf-8")
    ver = _pick_version(len(payload))
    bits = _encode_codewords(payload, ver)
    base, is_func = _build_base_matrix(ver)
    n = len(base)

    # Đặt bit dữ liệu theo đường zic-zac
    bit_idx = 0
    col = n - 1
    up = True
    while col > 0:
        if col == 6:
            col -= 1
        row_range = range(n - 1, -1, -1) if up else range(n)
        for r in row_range:
            for dc in (0, -1):
                c = col + dc
                if not is_func[r][c]:
                    b = bool(bits[bit_idx]) if bit_idx < len(bits) else False
                    base[r][c] = b
                    bit_idx += 1
        up = not up
        col -= 2

    best_grid = None
    best_score = 10**9
    for mask_id in range(8):
        cand = [row[:] for row in base]
        for r in range(n):
            for c in range(n):
                if not is_func[r][c] and _mask_cond(mask_id, r, c):
                    cand[r][c] = not cand[r][c]
        _apply_format_bits(cand, mask_id)
        sc = _penalty_score(cand)
        if sc < best_score:
            best_score = sc
            best_grid = cand
    return best_grid


def make_qr_svg(text, box_size=8, border=4):
    mat = make_qr_matrix(text)
    n = len(mat)
    size = (n + 2 * border) * box_size
    paths = []
    for r in range(n):
        for c in range(n):
            if mat[r][c]:
                x = (c + border) * box_size
                y = (r + border) * box_size
                paths.append(f"M{x},{y}h{box_size}v{box_size}h-{box_size}z")
    d_attr = "".join(paths)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
        f'width="{size}" height="{size}" shape-rendering="crispEdges">'
        f'<rect width="100%" height="100%" fill="#ffffff"/>'
        f'<path d="{d_attr}" fill="#0F294A"/>'
        f'</svg>'
    )


def make_qr_png(text, out_path, box_size=8, border=4):
    mat = make_qr_matrix(text)
    n = len(mat)
    size = (n + 2 * border) * box_size
    img = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(img)
    for r in range(n):
        for c in range(n):
            if mat[r][c]:
                x0 = (c + border) * box_size
                y0 = (r + border) * box_size
                draw.rectangle([x0, y0, x0 + box_size - 1, y0 + box_size - 1], fill="#000000")
    img.save(out_path)
    return out_path
