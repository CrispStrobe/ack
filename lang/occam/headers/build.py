from build.ab import export
from glob import glob
from os.path import basename

export(
    name="all",
    items={f"$(INSDIR)/share/ack/include/occam/{basename(f)}": f
           for f in glob("lang/occam/headers/*.ocm")},
)
