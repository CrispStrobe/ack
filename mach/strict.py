"""Compiler warnings for the back ends that are kept free of them.

A new host compiler can have new warnings. They only stop the build with
ACK_WERROR=1 in the environment, as in CI.
"""

import os


def strict(*more):
    flags = ["-Wall", "-Wextra", *more]
    if os.environ.get("ACK_WERROR") == "1":
        flags.append("-Werror")
    return flags
