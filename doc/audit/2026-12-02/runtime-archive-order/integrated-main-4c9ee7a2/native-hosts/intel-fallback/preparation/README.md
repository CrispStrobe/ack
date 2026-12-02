# Reviewed Intel macOS qualification recipe

These files retain the preparation reviewed before publication. The original
prepared-design.md and comparison.json describe that historical unpublished
state. ../publication.json records the subsequent immutable commits and the
single guarded trigger push.

The archived tree is a workflow overlay for the isolated CI branch only.
It is not a proposed change to main. The running job checks out exact compiler
source 4c9ee7a2, tree e27db8a8af3c55047fb039f924e5cc19737e8903, even though
its workflow definition has a separate commit identity.

All eight original Mac steps and their pinned actions/command blocks are
preserved, with the explicit source ref added to checkout. Two added steps
verify and retain clean source plus actual Intel macOS host identity. Only
the Mac job can start automatically; the other five workflows are manual
only on that branch, and actual main has no downstream workflow triggers.

Independent review reconstructed the complete prepared tree and compared all
original steps. Syntax checks cover the five shell blocks and inline Python.
Preparation and a successful source/host receipt alone are not build results.
Both failed arm64 attempts retain their actual conclusions.
