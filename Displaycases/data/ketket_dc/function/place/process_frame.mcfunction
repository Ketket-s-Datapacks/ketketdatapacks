data modify storage ketket_dc:frame_placement x set from entity @s block_pos[0]
data modify storage ketket_dc:frame_placement y set from entity @s block_pos[1]
data modify storage ketket_dc:frame_placement z set from entity @s block_pos[2]
return run function ketket_dc:place/at_anchor with storage ketket_dc:frame_placement
