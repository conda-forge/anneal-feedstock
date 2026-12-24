"""Make the bundled nauty 2.9.3 sources compile with the Windows MSVC toolchain.

nauty-Traces-sys 0.11.0 vendors a Unix configure of nauty. That header includes
unistd.h and calls POSIX helpers the conda-forge win-64 compiler does not
provide. The same header's MSVC bit-scan block passes the index pointer by the
wrong level, so it cannot compile either. This edits the extracted crate before
the build. It does not change the published crate or the linux and macOS builds.
"""

import sys
from pathlib import Path


def replace_once(text, old, new, label):
    count = text.count(old)
    if count == 0 and text.count(new) == 1:
        return text
    if count != 1:
        raise SystemExit(f"{label}: expected 1 occurrence, found {count}")
    return text.replace(old, new, 1)


def patch_tree(root):
    root = Path(root)
    nauty_h = root / "src" / "nauty2_9_3" / "nauty.h"
    gtools_h = root / "src" / "nauty2_9_3" / "gtools.h"
    naututil_h = root / "src" / "nauty2_9_3" / "naututil.h"
    for path in (nauty_h, gtools_h, naututil_h):
        if not path.is_file():
            raise SystemExit(f"missing {path}")

    text = nauty_h.read_text(encoding="utf-8")
    text = replace_once(
        text,
        "#define HAVE_UNISTD_H  1    /* <unistd.h> */",
        "#define HAVE_UNISTD_H  0    /* <unistd.h> */",
        "HAVE_UNISTD_H",
    )
    text = replace_once(
        text,
        "#define HAVE_FLOCKFILE 1  /* Whether flockfile() is available */",
        "#define HAVE_FLOCKFILE 0  /* Whether flockfile() is available */",
        "HAVE_FLOCKFILE",
    )
    text = replace_once(
        text,
        "#define HAS_STDIO_UNLOCK 1  /* Whether there are getc_unlocked, */",
        "#define HAS_STDIO_UNLOCK 0  /* Whether there are getc_unlocked, */",
        "HAS_STDIO_UNLOCK",
    )
    text = replace_once(
        text,
        """#ifdef USE_TLS
#if !TLS_SUPPORTED
 #error "TLS is requested but not available"
#else
#define TLS_ATTR _Thread_local
#define HAVE_TLS 1
#endif
#else
#define TLS_ATTR
#define HAVE_TLS 0
#endif
""",
        """#ifdef USE_TLS
#if !TLS_SUPPORTED
 #error "TLS is requested but not available"
#elif defined(_MSC_VER)
#define TLS_ATTR __declspec(thread)
#define HAVE_TLS 1
#else
#define TLS_ATTR _Thread_local
#define HAVE_TLS 1
#endif
#else
#define TLS_ATTR
#define HAVE_TLS 0
#endif
""",
        "TLS_ATTR",
    )
    text = replace_once(
        text,
        """#ifndef __cplusplus
#define NORET_ATTR C_NORET_ATTR
#elif __cplusplus >= 201103L
""",
        """#ifndef __cplusplus
#if defined(_MSC_VER)
#define NORET_ATTR __declspec(noreturn)
#else
#define NORET_ATTR C_NORET_ATTR
#endif
#elif __cplusplus >= 201103L
""",
        "NORET_ATTR",
    )
    # The vendored MSVC helpers do not compile: _BitScanReverse64 is called
    # with an unsigned long** and the popcount pragma is misspelled. Skip
    # both blocks. The portable FIRSTBITNZMAC and POPCOUNTMAC fallbacks remain.
    old_intrin = """#elif defined(_MSC_VER)
#if _MSC_VER >= 1800
#include <intrin.h>
"""
    new_intrin = """#elif 0 /* bundled MSVC intrinsics do not compile; use the macros */
#if _MSC_VER >= 1800
#include <intrin.h>
"""
    count = text.count(old_intrin)
    if count == 0 and text.count(new_intrin) == 2:
        pass
    elif count != 2:
        raise SystemExit(f"MSVC intrinsic blocks: expected 2, found {count}")
    else:
        text = text.replace(old_intrin, new_intrin)
    nauty_h.write_text(text, encoding="utf-8", newline="\n")

    text = gtools_h.read_text(encoding="utf-8")
    for old, new, label in (
        (
            "#define HAVE_WAIT_H  1     /* <sys/wait.h> exists */",
            "#define HAVE_WAIT_H  0     /* <sys/wait.h> exists */",
            "HAVE_WAIT_H",
        ),
        (
            "#define HAVE_POPEN  1          /* popen() and pclose() exist */",
            "#define HAVE_POPEN  0          /* popen() and pclose() exist */",
            "HAVE_POPEN",
        ),
        (
            "#define HAVE_FSEEKO 1  /* fseeko() and ftello() exist */",
            "#define HAVE_FSEEKO 0  /* fseeko() and ftello() exist */",
            "HAVE_FSEEKO",
        ),
    ):
        text = replace_once(text, old, new, label)
    gtools_h.write_text(text, encoding="utf-8", newline="\n")

    text = naututil_h.read_text(encoding="utf-8")
    for old, new, label in (
        (
            "#define HAVE_ISATTY  1     /* if isatty() is available */",
            "#define HAVE_ISATTY  0     /* if isatty() is available */",
            "HAVE_ISATTY",
        ),
        (
            "#define HAVE_TIMES  1      /* if times() is available */",
            "#define HAVE_TIMES  0      /* if times() is available */",
            "HAVE_TIMES",
        ),
        (
            "#define HAVE_GETRUSAGE 1  /* if getrusage() is available */",
            "#define HAVE_GETRUSAGE 0  /* if getrusage() is available */",
            "HAVE_GETRUSAGE",
        ),
        (
            "#define HAVE_GETTIMEOFDAY  1  /* if gettimeofday() */",
            "#define HAVE_GETTIMEOFDAY  0  /* if gettimeofday() */",
            "HAVE_GETTIMEOFDAY",
        ),
        (
            "#define HAVE_CLOCK_GETTIME  1  /* if clock_gettime() */",
            "#define HAVE_CLOCK_GETTIME  0  /* if clock_gettime() */",
            "HAVE_CLOCK_GETTIME",
        ),
    ):
        text = replace_once(text, old, new, label)
    naututil_h.write_text(text, encoding="utf-8", newline="\n")
    print(f"patched {root}")


def cargo_copies():
    import os

    # Patch only the cargo home this build fetched into.
    roots = []
    if os.environ.get("CARGO_HOME"):
        roots.append(Path(os.environ["CARGO_HOME"]))
    elif os.environ.get("BUILD_PREFIX"):
        roots.append(Path(os.environ["BUILD_PREFIX"]) / ".cargo")
    else:
        roots.append(Path.home() / ".cargo")
    found = []
    seen = set()
    for root in roots:
        registry = root / "registry" / "src"
        if not registry.is_dir():
            continue
        for path in registry.glob("*/nauty-Traces-sys-0.11.0"):
            resolved = path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            found.append(path)
    return found


def main(argv):
    if len(argv) > 1:
        for arg in argv[1:]:
            patch_tree(arg)
        return
    found = cargo_copies()
    if not found:
        raise SystemExit("nauty-Traces-sys 0.11.0 is not in the cargo registry")
    for path in found:
        patch_tree(path)


if __name__ == "__main__":
    main(sys.argv)
