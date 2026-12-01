"""Measured layouts used by the genuine historical Algol bootstrap models."""

MODELS = {
    "44": {
        "word_bytes": 4,
        "selectors": "112 13 119",
        "sizes": [4, 8, 28, 1024, 32, 4, 4, 4, 4],
        "heap": "lang/a68s/aem/heap.c",
        "heap_controls": "tests/a68-bootstrap/heap-controls.c",
        "heap_output": b"A68 heap OK\n",
        "heap_displacement": 8,
        "optimizer": "-m10",
    },
    "24": {
        "word_bytes": 2,
        "selectors": "12 113 19",
        "sizes": [4, 8, 18, 1024, 32, 2, 2, 2, 4],
        "heap": "lang/a68s/aem/heap24.c",
        "heap_controls": "tests/a68-bootstrap24/heap-controls.c",
        "heap_output": b"A68 EM24 heap OK\n",
        "heap_displacement": 6,
        "optimizer": "-ml10",
    },
}
