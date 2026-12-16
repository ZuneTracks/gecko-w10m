"""llvm-lib for the ThinLTO build (GECKO_W10M_LTO), by way of llvm-ar.

With -flto=thin the objects are LLVM bitcode for thumbv7-windows-msvc, and
llvm-lib (LLVM 22) cannot place them: "unknown arch in target triple". llvm-ar
writes the same COFF archive, symbol table included, and lld-link reads it.

Takes what the build gives llvm-lib -- -out:, -llvmlibthin, -nologo, objects
and @response files -- and ignores the other flags.
"""
import os
import subprocess
import sys

LLVM = os.environ.get("GECKO_W10M_LLVM", "C:/Program Files/LLVM/bin")


def main(argv):
    out = None
    thin = False
    inputs = []
    for arg in argv:
        low = arg.lower()
        if low.startswith(("-out:", "/out:")):
            out = arg[5:]
        elif low in ("-llvmlibthin", "/llvmlibthin"):
            thin = True
        elif arg.startswith("@") or not arg.startswith("-") or os.path.exists(arg):
            inputs.append(arg)
    if out is None:
        sys.stderr.write("llvm-lib-lto: no -out:\n")
        return 1
    if os.path.exists(out):
        os.remove(out)
    # A thin COFF archive comes out unreadable; lld-link takes thin GNU ones
    # (which is what llvm-lib -llvmlibthin writes anyway).
    cmd = [os.path.join(LLVM, "llvm-ar.exe"), "rcs"]
    cmd += ["--format=gnu", "--thin"] if thin else ["--format=coff"]
    return subprocess.call(cmd + [out] + inputs)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
