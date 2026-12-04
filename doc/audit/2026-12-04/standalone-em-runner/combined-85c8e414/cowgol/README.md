# Cowgol EM44 with the corrected ACK driver

The replay used the combined commit `85c8e4140dec6c7f978236703427a6a7e2772f50`, Git tree `7ab8fa12609b7a543b09feeb5f03530b86a28397`. Its first parent is `52a30d27886396be39b7cadf12fde22974cfb444` (#168). Its second is `175292eb74e96315c3a1f4ee286c06c382ccd584` (#169). The Cowgol compiler ZIP, source fixture, include, expected output and 5,060 bytes of readable EM exactly match the standalone #169 replay.

| ACK source | Observed stages for optimize 0 | Linked bytes | Image SHA-256 |
| --- | --- | ---: | --- |
| Standalone #169 | em_encode, em_opt, em_ass | 1,863 | `0baf1645ee737516ac911fae878731068ebbfa9b0458ac9fc96788e982411b5f` |
| #168 plus #169 | em_encode, em_ass | 1,955 | `820d133d5c57880ca29a788d7feebf9b1e04cc5ca5981b60d0835f6dc6e67754` |

Linux x86_64, Node, Chromium, Firefox and WebKit each ran the 1,955-byte image. Every engine exited zero, printed the same eleven lines, produced empty stderr and left no guest output files. The native interpreter's internal diagnostic file is excluded from guest files on both runs.

To replay, copy the standalone #169 Cowgol smoke harness and fixture into a new directory. In that copy of `replay.py`, set the `ACK` constant to the combined revision above. Run its documented command with the same Cowgol archive and the three ACK archives identified in this directory's `qualification.json`. This companion directory keeps the changed linked image and result. The check compiles and links in Node and executes that image on all five hosts.
