"""Store certification's "Supported APIs" test, run locally.

The App Certification Kit fails a package whose binaries reach a system
function outside its list of APIs allowed to UWP apps. Running the kit takes
an elevated prompt and minutes; this reads the same list
(SupportedAPIs-x86.xml / -x64.xml in the kit's directory) and the import,
delay-import and export-forwarder tables of every binary in a stage
directory, and prints what the kit would flag, counted per binary and per
system DLL.

Imports from DLLs the package itself carries are the package's own business
and are not checked, as the kit does not check them.

Usage: check-store-apis.py <stage dir> [--list SupportedAPIs.xml] [--detail]
                           [--csv out.csv]
Exit status 1 if anything is flagged.
"""
import argparse
import collections
import csv
import os
import re
import struct
import sys

KIT = r"C:\Program Files (x86)\Windows Kits\10\App Certification Kit"


def load_list(path):
    by_name = collections.defaultdict(set)   # module -> names
    by_ord = collections.defaultdict(set)    # module -> ordinals
    text = open(path, encoding="utf-8").read()
    for m in re.finditer(r'<API Name="([^"]*)" ModuleName="([^"]*)"(?: Ordinal="(\d+)")?', text):
        mod = m.group(2).lower()
        by_name[mod].add(m.group(1))
        if m.group(3):
            by_ord[mod].add(int(m.group(3)))
    return by_name, by_ord


class PE:
    def __init__(self, data):
        self.d = data
        if data[:2] != b"MZ":
            raise ValueError("not a PE")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\0\0":
            raise ValueError("not a PE")
        self.machine = struct.unpack_from("<H", data, pe + 4)[0]
        nsec = struct.unpack_from("<H", data, pe + 6)[0]
        optsz = struct.unpack_from("<H", data, pe + 20)[0]
        opt = pe + 24
        magic = struct.unpack_from("<H", data, opt)[0]
        self.pe32plus = magic == 0x20B
        dd = opt + (112 if self.pe32plus else 96)
        self.dirs = [struct.unpack_from("<II", data, dd + 8 * i) for i in range(16)]
        self.secs = []
        s = opt + optsz
        for i in range(nsec):
            va, vsz, raw, rawsz = (struct.unpack_from("<I", data, s + 12)[0],
                                   struct.unpack_from("<I", data, s + 8)[0],
                                   struct.unpack_from("<I", data, s + 20)[0],
                                   struct.unpack_from("<I", data, s + 16)[0])
            self.secs.append((va, max(vsz, rawsz), raw))
            s += 40

    def off(self, rva):
        for va, sz, raw in self.secs:
            if va <= rva < va + sz:
                return rva - va + raw
        return None

    def cstr(self, rva):
        o = self.off(rva)
        return self.d[o:self.d.index(b"\0", o)].decode("latin-1")

    def _thunks(self, rva):
        o = self.off(rva)
        size = 8 if self.pe32plus else 4
        flag = 1 << (63 if self.pe32plus else 31)
        while o is not None:
            v = struct.unpack_from("<Q" if self.pe32plus else "<I", self.d, o)[0]
            if not v:
                return
            if v & flag:
                yield ("#", v & 0xFFFF)
            else:
                yield ("name", self.cstr((v & 0x7FFFFFFF) + 2))
            o += size

    def imports(self):
        rva, size = self.dirs[1]
        o = self.off(rva) if rva else None
        while o is not None:
            olt, _, _, name, iat = struct.unpack_from("<IIIII", self.d, o)
            if not name:
                break
            yield self.cstr(name), list(self._thunks(olt or iat))
            o += 20

    def delay_imports(self):
        rva, size = self.dirs[13]
        o = self.off(rva) if rva else None
        while o is not None:
            attrs, name, _, _, int_rva = struct.unpack_from("<IIIII", self.d, o)[:5]
            if not name:
                break
            yield self.cstr(name), list(self._thunks(int_rva))
            o += 32

    def forwarders(self):
        rva, size = self.dirs[0]
        if not rva:
            return
        o = self.off(rva)
        nfun, nnames, funcs, names, ords = struct.unpack_from("<IIIII", self.d, o + 20)
        name_of = {}
        for i in range(nnames):
            n = struct.unpack_from("<I", self.d, self.off(names) + 4 * i)[0]
            idx = struct.unpack_from("<H", self.d, self.off(ords) + 2 * i)[0]
            name_of[idx] = self.cstr(n)
        for i in range(nfun):
            f = struct.unpack_from("<I", self.d, self.off(funcs) + 4 * i)[0]
            if rva <= f < rva + size:
                target = self.cstr(f)
                yield name_of.get(i, "#%d" % i), target


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage")
    ap.add_argument("--list", default=os.path.join(KIT, "SupportedAPIs-x86.xml"))
    ap.add_argument("--detail", action="store_true", help="name every flagged function")
    ap.add_argument("--csv")
    a = ap.parse_args()

    by_name, by_ord = load_list(a.list)
    files = []
    for root, _, names in os.walk(a.stage):
        for n in names:
            if n.lower().endswith((".dll", ".exe")):
                files.append(os.path.join(root, n))
    packaged = {os.path.basename(f).lower() for f in files}

    flagged = []   # (binary, kind, module, function)
    for path in sorted(files):
        rel = os.path.relpath(path, a.stage)
        try:
            pe = PE(open(path, "rb").read())
        except (ValueError, struct.error):
            continue

        def check(kind, mod, fn):
            m = mod.lower()
            if m in packaged:
                return
            if fn[0] == "#":
                if fn[1] in by_ord.get(m, ()):
                    return
                fn = "#%d" % fn[1]
            else:
                fn = fn[1]
                if fn in by_name.get(m, ()):
                    return
            flagged.append((rel, kind, m, fn))

        for mod, fns in pe.imports():
            for fn in fns:
                check("import", mod, fn)
        for mod, fns in pe.delay_imports():
            for fn in fns:
                check("delay", mod, fn)
        for name, target in pe.forwarders():
            mod, _, fn = target.rpartition(".")
            mod = mod + ".dll" if not mod.lower().endswith(".dll") else mod
            if fn.startswith("#"):
                check("forward", mod, ("#", int(fn[1:])))
            else:
                check("forward", mod, ("name", fn))

    per_bin = collections.Counter(f[0] for f in flagged)
    per_kind = collections.Counter(f[1] for f in flagged)
    print("%d flagged (%s)" % (len(flagged), ", ".join("%s %d" % kv for kv in sorted(per_kind.items()))))
    for b, n in per_bin.most_common():
        mods = collections.Counter(f[2] for f in flagged if f[0] == b)
        print("  %-40s %4d  %s" % (b, n, ", ".join("%s %d" % kv for kv in mods.most_common())))
        if a.detail:
            for f in flagged:
                if f[0] == b:
                    print("      %-7s %-28s %s" % (f[1], f[2], f[3]))
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["binary", "kind", "module", "function"])
            w.writerows(flagged)
    return 1 if flagged else 0


if __name__ == "__main__":
    sys.exit(main())
