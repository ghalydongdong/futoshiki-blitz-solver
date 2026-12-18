import os
import sys

# Per-N structure cache: (peers, units, full_mask, lt_masks, gt_masks)
_STRUCT = {}


def structure(n):
    s = _STRUCT.get(n)
    if s is None:
        peers = []
        for r in range(n):
            for c in range(n):
                p = [r * n + cc for cc in range(n) if cc != c]
                p += [rr * n + c for rr in range(n) if rr != r]
                peers.append(tuple(p))
        units = []
        for r in range(n):
            units.append(tuple(r * n + c for c in range(n)))
        for c in range(n):
            units.append(tuple(r * n + c for r in range(n)))
        full = (1 << (n + 1)) - 2  # bits 1..n
        # lt[v] = bits < v ; gt[v] = bits > v
        lt = [0] * (n + 2)
        gt = [0] * (n + 2)
        for v in range(n + 2):
            lt[v] = (1 << v) - 2 if v >= 1 else 0
            gt[v] = full & ~((1 << (v + 1)) - 2)
        row_of = [i // n for i in range(n * n)]
        col_of = [n + i % n for i in range(n * n)]
        s = (peers, units, full, lt, gt, row_of, col_of)
        _STRUCT[n] = s
    return s


def solve_one(n, givens, ineqs):
    """givens: list of n*n ints; ineqs: list of (a, b) meaning a < b (cell idx).
    Returns list of n*n solution values."""
    peers, units, full, lt, gt, row_of, col_of = structure(n)
    nn = n * n
    masks = [full] * nn
    for i, g in enumerate(givens):
        if g:
            masks[i] = 1 << g
    # inequality adjacency: adj[i] = list of (other, i_is_smaller)
    adj = [[] for _ in range(nn)]
    for a, b in ineqs:
        adj[a].append((b, True))
        adj[b].append((a, False))
    adj = [tuple(x) for x in adj]

    sys.setrecursionlimit(10000)

    def propagate(masks, queue, dirty=None):
        if dirty is None:
            dirty = bytearray(b'\x01' * (2 * n))
        inq = bytearray(nn)
        for i in queue:
            inq[i] = 1
        while True:
            while queue:
                i = queue.pop()
                inq[i] = 0
                m = masks[i]
                if m == 0:
                    return False
                if m & (m - 1) == 0:
                    # singleton: remove from row/col peers
                    for p in peers[i]:
                        pm = masks[p]
                        if pm & m:
                            nm = pm ^ m
                            if nm == 0:
                                return False
                            masks[p] = nm
                            dirty[row_of[p]] = 1
                            dirty[col_of[p]] = 1
                            if not inq[p]:
                                inq[p] = 1
                                queue.append(p)
                # inequality arc consistency (bounds are exact for <)
                ai = adj[i]
                if ai:
                    mn = (m & -m).bit_length() - 1
                    mx = m.bit_length() - 1
                    for other, is_smaller in ai:
                        om = masks[other]
                        if is_smaller:
                            # other > mn
                            nm = om & gt[mn]
                        else:
                            # other < mx
                            nm = om & lt[mx]
                        if nm != om:
                            if nm == 0:
                                return False
                            masks[other] = nm
                            dirty[row_of[other]] = 1
                            dirty[col_of[other]] = 1
                            if not inq[other]:
                                inq[other] = 1
                                queue.append(other)
            # hidden singles in rows/columns
            changed = False
            for ui, unit in enumerate(units):
                if not dirty[ui]:
                    continue
                dirty[ui] = 0
                once = 0
                twice = 0
                for i in unit:
                    m = masks[i]
                    twice |= once & m
                    once |= m
                if once != full:
                    return False
                hidden = once & ~twice
                if hidden:
                    for i in unit:
                        m = masks[i]
                        h = m & hidden
                        if h and h != m:
                            # h must be a single bit (two hidden values in
                            # one cell would leave another cell valueless,
                            # caught as once != full or later); guard anyway
                            if h & (h - 1):
                                return False
                            masks[i] = h
                            dirty[row_of[i]] = 1
                            dirty[col_of[i]] = 1
                            changed = True
                            if not inq[i]:
                                inq[i] = 1
                                queue.append(i)
            if not changed:
                return True

    def search(masks):
        # MRV branch
        best = -1
        best_cnt = 99
        best_mask = 0
        for i, m in enumerate(masks):
            c = m.bit_count()
            if 1 < c < best_cnt:
                best_cnt = c
                best = i
                best_mask = m
                if c == 2:
                    break
        if best < 0:
            return masks
        m = best_mask
        while m:
            bit = m & -m
            m ^= bit
            child = masks[:]
            child[best] = bit
            dirty = bytearray(2 * n)
            dirty[row_of[best]] = 1
            dirty[col_of[best]] = 1
            if propagate(child, [best], dirty):
                r = search(child)
                if r is not None:
                    return r
        return None

    init = [i for i, g in enumerate(givens) if g]
    seen = set(init)
    for a, b in ineqs:
        for x in (a, b):
            if x not in seen:
                seen.add(x)
                init.append(x)
    if not propagate(masks, init):
        return None
    sol = search(masks)
    return [m.bit_length() - 1 for m in sol]


def main():
    in_dir = os.environ.get("INPUT_DIR", "/input")
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    name = None
    for fn in os.listdir(in_dir):
        if fn.endswith(".in"):
            name = fn
            break
    if name is None:
        name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as f:
        data = list(map(int, f.read().split()))
    pos = 0
    t = data[pos]
    pos += 1
    out = []
    for _ in range(t):
        n = data[pos]
        k = data[pos + 1]
        pos += 2
        nn = n * n
        givens = data[pos:pos + nn]
        pos += nn
        ineqs = []
        for _ in range(k):
            r1, c1, r2, c2 = data[pos], data[pos + 1], data[pos + 2], data[pos + 3]
            pos += 4
            ineqs.append((r1 * n + c1, r2 * n + c2))
        sol = solve_one(n, givens, ineqs)
        for r in range(n):
            out.append(" ".join(map(str, sol[r * n:(r + 1) * n])))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name[:-3] + ".out"), "w") as f:
        f.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
