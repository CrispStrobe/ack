# Check the static linux386 probe's /proc/self/maps on a real Linux kernel.
# The ASLR-selected stack address and the executable's pathname can vary.
{ sub(/\r$/, "") }
$2 ~ /wx/ { bad = 1 }
$1 ~ /^0*8048000-/ && $2 == "r-xp" && $3 == "00000000" && $5 != 0 {
    split($1, bounds, "-")
    text_end = bounds[2]
    device = $4
    inode = $5
}
$2 == "rw-p" && $4 == device && $5 == inode && text_end != "" {
    split($1, bounds, "-")
    if (bounds[1] == text_end)
        data_end = bounds[2]
}
$2 == "rw-p" && $5 == 0 && data_end != "" {
    split($1, bounds, "-")
    if (bounds[1] == data_end)
        bss = 1
}
$NF == "[stack]" && $2 == "rw-p" { stack = 1 }
END {
    if (bad || !bss || !stack) {
        print "Expected adjacent RX text, RW data and RW BSS, an RW stack and no WX mapping"
        exit 1
    }
    print "linux386 mappings passed"
}
