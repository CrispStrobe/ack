"""Source discovery for ACK archive recipes."""
from glob import glob as filesystem_glob


def sorted_glob(pattern):
    """Keep the order within each source group independent of the filesystem."""
    return sorted(filesystem_glob(pattern))
